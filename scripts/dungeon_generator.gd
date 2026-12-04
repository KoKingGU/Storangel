extends RefCounted
## Процедурный этаж подземелья: при каждом входе — новый план комнат и коридоров.
##
## 1. План: от входной комнаты по одной выращиваются новые комнаты — через прямой коридор с севера,
##    юга, запада или востока от уже готовой. Новая комната и коридор не должны подходить к остальным
##    ближе запаса (стены не тоньше 2–3 м, а над северной стеной комнаты — 5 м пустой скалы, иначе
##    стена станет низкой ступенью). Потом добавляются 1–2 «кольца» — проходы между уже соседними
##    комнатами, чтобы этаж не был просто деревом.
## 2. Роли: дальняя комната (12×12 и больше, без прохода в северной стене) — выход с колодцем спуска,
##    тупики — сокровищницы и кладовая, самая большая боевая — зал с колоннами, остальные — бой.
## 3. Сетка 1×1 м → меш пола и скал (как в Blender: плиты, мох, кладка рядами, к югу от пола скала
##    опускается ступенями 0,7 / 1,6 / 2,5 м, чтобы не закрывать героиню), коллизии коробками.
## 4. Декор из модульного набора Blender (assets/dungeon/DungeonKit.glb, art_source/dungeon/build_dungeon_kit.py)
##    и маркеры для scripts/dungeon.gd: Room_/Door_/Chest_/Break_/Light_/PlayerSpawn/Ascent/Descent —
##    те же, что были у ручного этажа, поэтому бои, двери, сундуки и спуск работают как раньше.
##
## Координаты плана — как в Blender: x вправо по экрану, y вверх по экрану, z вверх.
## В узле Godot точка (x, y, z) — это Vector3(x, z, −y).

const WALL_H := 3.5
const MARGIN := 7          # скала вокруг плана, м
const CHUNK := 16          # меш пола и скал режется на квадраты (отсечение камерой)
const CORR_W := 4          # ширина коридора
const MAX_W := 96          # предельный размер плана, м
const MAX_H := 110
## Запас вокруг комнаты: запад, восток, юг, север.
const ROOM_GAP := [3, 3, 3, 5]
const CORR_GAP := [2, 2, 2, 2]

## Цвета камня (sRGB, как в Blender-палитре). Этаж может заменить любые ключи (dungeon_floors.gd → palette).
const DEFAULT_PALETTE := {
	"floor_0": "#2b2d3a", "floor_1": "#34364a", "floor_2": "#3d3f55", "floor_3": "#24252f",
	"corr_0": "#3a3430", "corr_1": "#443c36", "corr_2": "#2f2a27",
	"wall_0": "#3a3d55", "wall_1": "#444a66", "wall_2": "#2f3247", "wall_dark": "#1f2030", "wall_cap": "#4d5270",
	"top_0": "#121218", "top_1": "#18181f", "top_rim": "#2a2a38", "moss": "#2d3f2c",
}

var rng := RandomNumberGenerator.new()
var info: Dictionary
var kit: Dictionary = {}       # имя модуля → Mesh
var pal: Dictionary = {}       # роль → линейный цвет (как вершинный цвет из Blender)
var noise := FastNoiseLite.new()

# ---- план
var rooms: Array = []          # {id, rect: Rect2i, kind, waves, links: [id], hall}
var corridors: Array = []      # {rect: Rect2i, a: id, b: id}
var doors: Array = []          # {x, y, w, along_x, room: id, side}
var desc := Vector2i(0, 0)
var has_desc := false
var ascent_pos := Vector2.ZERO

# ---- сетка
var gx0 := 0
var gy0 := 0
var gw := 0
var gh := 0
var cell := PackedByteArray()  # 0 — скала, 1 — комната, 2 — коридор, 3 — колодец (тоже «пол» для стен)
var height := PackedFloat32Array()
var near4 := PackedByteArray()  # пол ближе 4 клеток (квадрат 9×9)
var near1 := PackedByteArray()  # пол рядом (квадрат 3×3)

# ---- сцена
var level: Node3D
var geo: Node3D
var decor: Node3D
var markers: Node3D
var props_body: StaticBody3D
var placeholder: StandardMaterial3D
var occ := {}                  # клетка 4×4 м → [[x, y, r], ...] — занятые места (круги)
var counts := {}
var lights: Array = []         # [x, y, z, kind]
var break_n := 0
var stats := {}


## Строит этаж. info — запись из dungeon_floors.gd, kit_root — узел DungeonKit.glb (не в дереве сцены).
func build(floor_info: Dictionary, seed_value: int, kit_root: Node) -> Node3D:
	info = floor_info
	for mi in kit_root.find_children("*", "MeshInstance3D", true, false):
		kit[String(mi.name)] = (mi as MeshInstance3D).mesh
	var p: Dictionary = DEFAULT_PALETTE.duplicate()
	p.merge(info.get("palette", {}), true)
	for k in p:
		pal[k] = Color(p[k]).srgb_to_linear()
	var t0 := Time.get_ticks_usec()
	# план иногда не складывается (комнаты упёрлись друг в друга) — тогда следующий сид
	var s := seed_value
	for _attempt in 40:
		rng.seed = s
		if _plan():
			break
		s = hash(s + 7919)
	stats.seed = s
	rng.seed = s
	noise.seed = s
	noise.noise_type = FastNoiseLite.TYPE_PERLIN
	noise.frequency = 1.0
	noise.fractal_type = FastNoiseLite.FRACTAL_NONE
	var t1 := Time.get_ticks_usec()
	_grid()
	level = Node3D.new()
	level.name = "Level"
	geo = _group("Geometry")
	decor = _group("Decor")
	markers = _group("Markers")
	placeholder = StandardMaterial3D.new()
	placeholder.resource_name = "M_Stylized"
	placeholder.vertex_color_use_as_albedo = true
	_mesh_floor_and_rock()
	var t2 := Time.get_ticks_usec()
	_collisions()
	_decorate()
	stats.plan_ms = (t1 - t0) / 1000.0
	stats.mesh_ms = (t2 - t1) / 1000.0
	stats.decor_ms = (Time.get_ticks_usec() - t2) / 1000.0
	stats.rooms = rooms.size()
	stats.corridors = corridors.size()
	stats.size = Vector2i(gw, gh)
	return level


func _group(n: String) -> Node3D:
	var g := Node3D.new()
	g.name = n
	level.add_child(g)
	return g


# ================================================================ ПЛАН

func _plan() -> bool:
	rooms.clear()
	corridors.clear()
	doors.clear()
	_add_room(Rect2i(-6, -6, 12, 12))
	var target: int = int(info.get("rooms", 12)) + rng.randi_range(-1, 1)
	var tries := 0
	while rooms.size() < target and tries < 1500:
		tries += 1
		_try_grow()
	if rooms.size() < target:
		return false
	_add_loops(int(info.get("loops", 2)))
	for c in corridors:
		for id in [c.a, c.b]:
			doors.append(_door(c.rect, rooms[id]))
	return _assign_kinds()


func _add_room(r: Rect2i) -> Dictionary:
	var room := {"id": rooms.size(), "rect": r, "kind": "", "waves": 0, "links": [], "hall": false}
	rooms.append(room)
	return room


func _link(a: Dictionary, b: Dictionary, corr: Rect2i) -> void:
	corridors.append({"rect": corr, "a": a.id, "b": b.id})
	a.links.append(b.id)
	b.links.append(a.id)


func _try_grow() -> void:
	# родитель: чаще тот, у кого мало проходов (этаж ветвится, а не тянется одной кишкой)
	var pool: Array = []
	for r in rooms:
		for k in 4 - mini(r.links.size(), 3):
			pool.append(r)
	var p: Dictionary = pool[rng.randi() % pool.size()]
	var side: String = ["N", "N", "N", "E", "E", "W", "W", "S"][rng.randi() % 8]
	var w := 2 * rng.randi_range(5, 10)
	var h := 2 * rng.randi_range(5, 8)
	var pr: Rect2i = p.rect
	var corr: Rect2i
	var nr: Rect2i
	if side == "N" or side == "S":
		var l := rng.randi_range(5, 8)
		var cx := rng.randi_range(pr.position.x + 2, pr.end.x - 2 - CORR_W)
		var rx := rng.randi_range(cx + CORR_W + 2 - w, cx - 2)
		if side == "N":
			corr = Rect2i(cx, pr.end.y, CORR_W, l)
			nr = Rect2i(rx, pr.end.y + l, w, h)
		else:
			corr = Rect2i(cx, pr.position.y - l, CORR_W, l)
			nr = Rect2i(rx, pr.position.y - l - h, w, h)
	else:
		var l := rng.randi_range(3, 7)
		var cy := rng.randi_range(pr.position.y + 2, pr.end.y - 2 - CORR_W)
		var ry := rng.randi_range(cy + CORR_W + 2 - h, cy - 2)
		if side == "E":
			corr = Rect2i(pr.end.x, cy, l, CORR_W)
			nr = Rect2i(pr.end.x + l, ry, w, h)
		else:
			corr = Rect2i(pr.position.x - l, cy, l, CORR_W)
			nr = Rect2i(pr.position.x - l - w, ry, w, h)
	if not _room_fits(nr) or not _corr_fits(corr, [p.id]):
		return
	var bb := _bounds().merge(nr)
	if bb.size.x > MAX_W or bb.size.y > MAX_H:
		return
	_link(p, _add_room(nr), corr)


## Кольца: прямой проход между двумя уже соседними комнатами, если он ни во что не упирается.
func _add_loops(n: int) -> void:
	var cands: Array = []
	for a in rooms:
		for b in rooms:
			if a.id == b.id or b.id in a.links:
				continue
			var ra: Rect2i = a.rect
			var rb: Rect2i = b.rect
			var gap_y := rb.position.y - ra.end.y      # b выше a
			var ox0 := maxi(ra.position.x, rb.position.x) + 2
			var ox1 := mini(ra.end.x, rb.end.x) - 2 - CORR_W
			if gap_y >= 5 and gap_y <= 10 and ox1 >= ox0:
				cands.append([a, b, Rect2i(rng.randi_range(ox0, ox1), ra.end.y, CORR_W, gap_y)])
			var gap_x := rb.position.x - ra.end.x      # b восточнее a
			var oy0 := maxi(ra.position.y, rb.position.y) + 2
			var oy1 := mini(ra.end.y, rb.end.y) - 2 - CORR_W
			if gap_x >= 3 and gap_x <= 10 and oy1 >= oy0:
				cands.append([a, b, Rect2i(ra.end.x, rng.randi_range(oy0, oy1), gap_x, CORR_W)])
	_shuffle(cands)
	var added := 0
	for c in cands:
		if added >= n:
			break
		if c[1].id in c[0].links:
			continue
		if _corr_fits(c[2], [c[0].id, c[1].id]):
			_link(c[0], c[1], c[2])
			added += 1


func _grow(r: Rect2i, g: Array) -> Rect2i:
	return Rect2i(r.position.x - g[0], r.position.y - g[2], r.size.x + g[0] + g[1], r.size.y + g[2] + g[3])


func _room_fits(nr: Rect2i) -> bool:
	for r in rooms:
		if _grow(r.rect, ROOM_GAP).intersects(nr) or _grow(nr, ROOM_GAP).intersects(r.rect):
			return false
	for c in corridors:
		if _grow(c.rect, CORR_GAP).intersects(nr) or _grow(nr, ROOM_GAP).intersects(c.rect):
			return false
	return true


func _corr_fits(cr: Rect2i, own: Array) -> bool:
	for r in rooms:
		if r.id in own:
			continue
		if _grow(r.rect, ROOM_GAP).intersects(cr):
			return false
	for c in corridors:
		if _grow(c.rect, CORR_GAP).intersects(cr):
			return false
	return true


func _bounds() -> Rect2i:
	var bb: Rect2i = rooms[0].rect
	for r in rooms:
		bb = bb.merge(r.rect)
	for c in corridors:
		bb = bb.merge(c.rect)
	return bb


## Проход в стене комнаты room там, где к ней примыкает коридор.
func _door(cr: Rect2i, room: Dictionary) -> Dictionary:
	var r: Rect2i = room.rect
	if cr.position.y == r.end.y:
		return {"x": cr.position.x + cr.size.x / 2.0, "y": r.end.y, "w": cr.size.x, "along_x": true, "room": room.id, "side": "N"}
	if cr.end.y == r.position.y:
		return {"x": cr.position.x + cr.size.x / 2.0, "y": r.position.y, "w": cr.size.x, "along_x": true, "room": room.id, "side": "S"}
	if cr.position.x == r.end.x:
		return {"x": r.end.x, "y": cr.position.y + cr.size.y / 2.0, "w": cr.size.y, "along_x": false, "room": room.id, "side": "E"}
	return {"x": r.position.x, "y": cr.position.y + cr.size.y / 2.0, "w": cr.size.y, "along_x": false, "room": room.id, "side": "W"}


func _has_door(room: Dictionary, side: String) -> bool:
	for d in doors:
		if d.room == room.id and d.side == side:
			return true
	return false


func _assign_kinds() -> bool:
	# расстояние от входа (в переходах)
	var dist := {0: 0}
	var queue: Array = [0]
	while not queue.is_empty():
		var id: int = queue.pop_front()
		for nb in rooms[id].links:
			if not dist.has(nb):
				dist[nb] = dist[id] + 1
				queue.append(nb)
	if dist.size() != rooms.size():
		return false
	rooms[0].kind = "start"
	# выход — подальше от входа, лучше тупик; колодцу нужна северная стена без проходов
	var best: Dictionary = {}
	var best_score := -1.0
	for r in rooms:
		if r.id == 0 or r.rect.size.x < 12 or r.rect.size.y < 12 or _has_door(r, "N"):
			continue
		var score: float = dist[r.id] * 10.0 + (4.0 if r.links.size() == 1 else 0.0) + rng.randf()
		if score > best_score:
			best_score = score
			best = r
	if best.is_empty() or dist[best.id] < 3:
		return false
	best.kind = "exit"
	best.waves = int(info.get("waves_exit", 2))
	# тупики подальше от входа — сокровищницы и кладовая
	var free_rooms: Array = rooms.filter(func(r: Dictionary) -> bool: return r.kind == "")
	free_rooms.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		var la := 1 if a.links.size() == 1 else 0
		var lb := 1 if b.links.size() == 1 else 0
		return la > lb if la != lb else dist[a.id] > dist[b.id])
	var n_treasure: int = int(info.get("treasure", 2))
	for r in free_rooms:
		if n_treasure > 0 and r.links.size() == 1:
			r.kind = "treasure"
			n_treasure -= 1
	for r in free_rooms:
		if r.kind == "" and n_treasure > 0:
			r.kind = "treasure"
			n_treasure -= 1
	for r in free_rooms:
		if r.kind == "" and r.links.size() == 1 and r.rect.size.x * r.rect.size.y <= 200:
			r.kind = "storage"
			break
	var waves: Array = info.get("waves", [1, 2])
	var hall: Dictionary = {}
	for r in rooms:
		if r.kind == "":
			r.kind = "fight"
			r.waves = int(waves[0] if dist[r.id] <= 1 else waves[1])
			if r.rect.size.x >= 16 and r.rect.size.y >= 12 and (hall.is_empty() or r.rect.get_area() > hall.rect.get_area()):
				hall = r
	if not hall.is_empty():
		hall.hall = true
	# колодец спуска — у северной стены выхода
	var er: Rect2i = best.rect
	desc = Vector2i(floori((er.position.x + er.end.x) / 2.0), er.end.y - 4)
	has_desc = true
	# круг возврата — в углу входной комнаты, подальше от проходов
	var sr: Rect2i = rooms[0].rect
	var corners := [Vector2(sr.position.x + 2.5, sr.position.y + 2.5), Vector2(sr.end.x - 2.5, sr.position.y + 2.5),
		Vector2(sr.position.x + 2.5, sr.end.y - 2.5), Vector2(sr.end.x - 2.5, sr.end.y - 2.5)]
	var best_c: Vector2 = corners[0]
	var best_d := -1.0
	for c in corners:
		var dmin := 99.0
		for d in doors:
			if d.room == 0:
				dmin = minf(dmin, c.distance_to(Vector2(d.x, d.y)))
		if dmin > best_d:
			best_d = dmin
			best_c = c
	ascent_pos = best_c
	return true


func _shuffle(a: Array) -> void:
	for i in range(a.size() - 1, 0, -1):
		var j := rng.randi_range(0, i)
		var t = a[i]
		a[i] = a[j]
		a[j] = t


# ================================================================ СЕТКА

func _grid() -> void:
	var bb := _bounds()
	gx0 = bb.position.x - MARGIN
	gy0 = bb.position.y - MARGIN
	gw = bb.size.x + 2 * MARGIN + 1
	gh = bb.size.y + 2 * MARGIN + 1
	cell = PackedByteArray()
	cell.resize(gw * gh)
	cell.fill(0)
	for r in rooms:
		_fill(r.rect, 1)
	for c in corridors:
		_fill(c.rect, 2)
	if has_desc:
		_fill(Rect2i(desc.x - 2, desc.y - 2, 4, 4), 3)
	# пол поблизости: сначала по строкам, потом по столбцам (квадратное окно)
	near1 = _dilate(1)
	near4 = _dilate(4)
	height = PackedFloat32Array()
	height.resize(gw * gh)
	for j in gh:
		for i in gw:
			height[j * gw + i] = _rock_h(i + gx0, j + gy0)


func _fill(r: Rect2i, v: int) -> void:
	for j in range(r.position.y, r.end.y):
		for i in range(r.position.x, r.end.x):
			var k := (j - gy0) * gw + (i - gx0)
			if v == 3 or cell[k] == 0:
				cell[k] = v


func _dilate(rad: int) -> PackedByteArray:
	var tmp := PackedByteArray()
	tmp.resize(gw * gh)
	for j in gh:
		for i in gw:
			var on := 0
			for di in range(-rad, rad + 1):
				var ii := i + di
				if ii >= 0 and ii < gw and cell[j * gw + ii] > 0:
					on = 1
					break
			tmp[j * gw + i] = on
	var out := PackedByteArray()
	out.resize(gw * gh)
	for j in gh:
		for i in gw:
			var on := 0
			for dj in range(-rad, rad + 1):
				var jj := j + dj
				if jj >= 0 and jj < gh and tmp[jj * gw + i] > 0:
					on = 1
					break
			out[j * gw + i] = on
	return out


func is_floor(i: int, j: int) -> bool:
	var ii := i - gx0
	var jj := j - gy0
	return ii >= 0 and jj >= 0 and ii < gw and jj < gh and cell[jj * gw + ii] > 0


func _kind(i: int, j: int) -> int:
	return cell[(j - gy0) * gw + (i - gx0)]


func _near(mask: PackedByteArray, i: int, j: int) -> bool:
	var ii := i - gx0
	var jj := j - gy0
	return ii >= 0 and jj >= 0 and ii < gw and jj < gh and mask[jj * gw + ii] > 0


## Высота скалы: обычная стена 3,5 м; к югу от пола (внизу экрана) — ступени 0,7 / 1,6 / 2,5 м.
func _rock_h(i: int, j: int) -> float:
	if is_floor(i, j):
		return 0.0
	for k in range(1, 5):
		if is_floor(i, j + k):
			return minf(WALL_H, 0.7 + 0.9 * (k - 1))
	return WALL_H


func hgt(i: int, j: int) -> float:
	var ii := i - gx0
	var jj := j - gy0
	if ii < 0 or jj < 0 or ii >= gw or jj >= gh:
		return WALL_H
	return height[jj * gw + ii]


# ================================================================ МЕШ ПОЛА И СКАЛ

class Chunk:
	var v := PackedVector3Array()
	var n := PackedVector3Array()
	var c := PackedColorArray()
	var idx := PackedInt32Array()

	## Четырёхугольник в координатах плана (против часовой, если смотреть с лицевой стороны).
	func quad(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, col: Color) -> void:
		var nn := (p1 - p0).cross(p3 - p0).normalized()
		var gn := Vector3(nn.x, nn.z, -nn.y)
		var b := v.size()
		v.append(Vector3(p0.x, p0.z, -p0.y))
		v.append(Vector3(p1.x, p1.z, -p1.y))
		v.append(Vector3(p2.x, p2.z, -p2.y))
		v.append(Vector3(p3.x, p3.z, -p3.y))
		for k in 4:
			n.append(gn)
			c.append(col)
		# в Godot лицевая сторона — по часовой стрелке
		idx.append_array(PackedInt32Array([b, b + 2, b + 1, b, b + 3, b + 2]))

	func mesh(mat: Material) -> ArrayMesh:
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = v
		arr[Mesh.ARRAY_NORMAL] = n
		arr[Mesh.ARRAY_COLOR] = c
		arr[Mesh.ARRAY_INDEX] = idx
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		m.surface_set_material(0, mat)
		return m


func _jit(c: Color, amt: float) -> Color:
	var k := 1.0 + rng.randf_range(-amt, amt)
	return Color(c.r * k, c.g * k, c.b * k)


func _mesh_floor_and_rock() -> void:
	var chunks := {}
	var fl: Array = [pal.floor_0, pal.floor_1, pal.floor_2, pal.floor_3]
	var cr: Array = [pal.corr_0, pal.corr_1, pal.corr_2]
	var wall: Array = [pal.wall_0, pal.wall_1, pal.wall_2]
	var moss_cut: float = info.get("moss", 0.33)
	var cap := Chunk.new()
	for j in range(gy0, gy0 + gh):
		# подряд идущие «далёкие» клетки скалы → одна полоса крышки
		# (координаты бывают отрицательными, поэтому начало полосы — отдельный флаг, а не −1)
		var run := 0
		var in_run := false
		for i in range(gx0, gx0 + gw + 1):
			var far := i < gx0 + gw and not _near(near4, i, j)
			if far and not in_run:
				run = i
				in_run = true
			if not far and in_run:
				cap.quad(Vector3(run, j, WALL_H), Vector3(i, j, WALL_H), Vector3(i, j + 1, WALL_H), Vector3(run, j + 1, WALL_H), pal.top_0)
				in_run = false
			if i >= gx0 + gw or far:
				continue
			var key := Vector2i(floori(float(i) / CHUNK), floori(float(j) / CHUNK))
			if not chunks.has(key):
				chunks[key] = Chunk.new()
			var ch: Chunk = chunks[key]
			if is_floor(i, j):
				var kind := _kind(i, j)
				if kind == 3:
					continue   # колодец: свой меш со ступенями
				var c: Color
				if kind == 2:
					c = cr[posmod(floori(i / 2.0) + floori(j / 3.0), 3)]
				else:
					c = fl[posmod(floori(i / 2.0) * 7 + floori(j / 2.0) * 13, 4)]
				if posmod(i + j, 2) == 0:
					c = c * 0.94
				if noise.get_noise_2d(i * 0.21, j * 0.21) > moss_cut:
					c = c.lerp(pal.moss, 0.45)          # сырость и мох
				if not (is_floor(i + 1, j) and is_floor(i - 1, j) and is_floor(i, j + 1) and is_floor(i, j - 1)):
					c = c * 0.8                          # грязь у стен
				c.a = 1.0
				ch.quad(Vector3(i, j, 0), Vector3(i + 1, j, 0), Vector3(i + 1, j + 1, 0), Vector3(i, j + 1, 0), _jit(c, 0.05))
				continue
			var h := hgt(i, j)
			var rim := hgt(i + 1, j) < h - 0.01 or hgt(i - 1, j) < h - 0.01 or hgt(i, j + 1) < h - 0.01 or hgt(i, j - 1) < h - 0.01
			var tc: Color = pal.top_rim if rim else (pal.top_0 as Color).lerp(pal.top_1, 0.5 + 0.5 * noise.get_noise_2d(i * 0.3 + 50.0, j * 0.3 + 50.0))
			ch.quad(Vector3(i, j, h), Vector3(i + 1, j, h), Vector3(i + 1, j + 1, h), Vector3(i, j + 1, h), _jit(tc, 0.05))
			# боковые грани к более низким соседям: кладка рядами по 0,6 м, по 2 камня на клетку со сдвигом
			for s in [[0, -1, Vector2(i, j), Vector2(i + 1, j)], [1, 0, Vector2(i + 1, j), Vector2(i + 1, j + 1)],
					[0, 1, Vector2(i + 1, j + 1), Vector2(i, j + 1)], [-1, 0, Vector2(i, j + 1), Vector2(i, j)]]:
				var hn := hgt(i + s[0], j + s[1])
				if hn >= h - 0.01:
					continue
				var a: Vector2 = s[2]
				var b: Vector2 = s[3]
				var z := hn
				var row := 0
				while z < h - 0.01:
					var z2 := minf(h, z + 0.6)
					var off := 0.25 if row % 2 == 1 else 0.0
					var cuts: Array = [0.0, off, off + 0.5, 1.0] if off > 0.0 else [0.0, 0.5, 1.0]
					for k in cuts.size() - 1:
						var t0: float = cuts[k]
						var t1: float = cuts[k + 1]
						var q0 := a.lerp(b, t0)
						var q1 := a.lerp(b, t1)
						var col: Color
						if z < 0.3:
							col = pal.wall_dark
						elif z2 >= h - 0.01 and h >= WALL_H - 0.01:
							col = pal.wall_cap
						else:
							col = wall[posmod(i * 5 + j * 3 + row + int(t0 * 2), 3)]
						ch.quad(Vector3(q0.x, q0.y, z), Vector3(q1.x, q1.y, z), Vector3(q1.x, q1.y, z2), Vector3(q0.x, q0.y, z2), _jit(col, 0.06))
					z = z2
					row += 1
	# крышка до края кадра: 4 широкие полосы вокруг сетки
	var x0 := gx0
	var x1 := gx0 + gw
	var y0 := gy0
	var y1 := gy0 + gh
	var big := 120
	for r in [[x0 - big, y0 - big, x1 + big, y0], [x0 - big, y1, x1 + big, y1 + big], [x0 - big, y0, x0, y1], [x1, y0, x1 + big, y1]]:
		cap.quad(Vector3(r[0], r[1], WALL_H), Vector3(r[2], r[1], WALL_H), Vector3(r[2], r[3], WALL_H), Vector3(r[0], r[3], WALL_H), pal.top_0)
	for key in chunks:
		var ch: Chunk = chunks[key]
		if ch.v.is_empty():
			continue
		var mi := MeshInstance3D.new()
		mi.name = "Dungeon_%d_%d" % [key.x, key.y]
		mi.mesh = ch.mesh(placeholder)
		geo.add_child(mi)
	var cmi := MeshInstance3D.new()
	cmi.name = "Cap"
	cmi.mesh = cap.mesh(placeholder)
	geo.add_child(cmi)


# ================================================================ КОЛЛИЗИИ

func _collisions() -> void:
	var walls := StaticBody3D.new()
	walls.name = "WallsCol"
	level.add_child(walls)
	# пол — одна плита под всей сеткой
	_box(walls, Vector3(gw, 0.5, gh), Vector3(gx0 + gw / 2.0, -0.25, -(gy0 + gh / 2.0)), 0.0)
	# стены — клетки скалы рядом с полом, слитые в полосы по строкам
	for j in range(gy0, gy0 + gh):
		var run := 0
		var in_run := false
		for i in range(gx0, gx0 + gw + 1):
			var edge := i < gx0 + gw and not is_floor(i, j) and _near(near1, i, j)
			if edge and not in_run:
				run = i
				in_run = true
			if not edge and in_run:
				_box(walls, Vector3(i - run, 4.0, 1.0), Vector3((run + i) / 2.0, 2.0, -(j + 0.5)), 0.0)
				in_run = false
	props_body = StaticBody3D.new()
	props_body.name = "PropsCol"
	level.add_child(props_body)


func _box(body: StaticBody3D, size: Vector3, center: Vector3, rot_y: float) -> void:
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = size
	cs.shape = bs
	cs.transform = Transform3D(Basis(Vector3.UP, rot_y), center)
	body.add_child(cs)


# ================================================================ ДЕКОР И МАРКЕРЫ (правила — как у ручного этажа)

func _free(x: float, y: float, r: float) -> bool:
	for key in _occ_keys(x, y, r):
		for o in occ.get(key, []):
			if Vector2(x - o[0], y - o[1]).length() <= r + o[2]:
				return false
	return true


## Занять круг: он записывается во все клетки 4×4 м, которых касается (проверка — только по соседям).
func _occupy(x: float, y: float, r: float) -> void:
	for key in _occ_keys(x, y, r):
		if not occ.has(key):
			occ[key] = []
		occ[key].append([x, y, r])


func _occ_keys(x: float, y: float, r: float) -> Array:
	var keys: Array = []
	for gx in range(floori((x - r) / 4.0), floori((x + r) / 4.0) + 1):
		for gy in range(floori((y - r) / 4.0), floori((y + r) / 4.0) + 1):
			keys.append(Vector2i(gx, gy))
	return keys


func _module_mesh(mod: String) -> Mesh:
	if kit.has(mod):
		return kit[mod]
	var vars: Array = []
	var k := 1
	while kit.has("%s_%d" % [mod, k]):
		vars.append(kit["%s_%d" % [mod, k]])
		k += 1
	return vars[rng.randi() % vars.size()] if not vars.is_empty() else null


## Модуль из набора в точке плана (x, y, z), поворот вокруг вертикали rot; col — коробка коллизии (x, y, z) в м.
func place(mod: String, x: float, y: float, z := 0.0, rot := 0.0, scale := 1.0, r := 0.8, col := Vector3.ZERO) -> void:
	counts[mod] = int(counts.get(mod, 0)) + 1
	_occupy(x, y, r * scale)
	var mesh := _module_mesh(mod)
	if mesh == null:
		push_warning("DungeonKit: нет модуля " + mod)
		return
	var mi := MeshInstance3D.new()
	mi.name = "%s_%03d" % [mod, counts[mod]]
	mi.mesh = mesh
	mi.transform = Transform3D(Basis(Vector3.UP, rot).scaled(Vector3.ONE * scale), Vector3(x, z, -y))
	decor.add_child(mi)
	if col != Vector3.ZERO:
		_box(props_body, Vector3(col.x, col.z, col.y) * scale, Vector3(x, z + col.z * scale / 2.0, -y), rot)


func marker(n: String, x: float, y: float, z := 0.0, sc := Vector3.ONE, rot := 0.0) -> void:
	var m := Node3D.new()
	m.name = n
	m.position = Vector3(x, z, -y)
	m.rotation.y = rot
	m.scale = Vector3(sc.x, sc.z, sc.y)
	markers.add_child(m)


func light(x: float, y: float, z: float, kind := "torch") -> void:
	lights.append([x, y, z, kind])


func _door_spans(rid: int, side: String) -> Array:
	return doors.filter(func(d: Dictionary) -> bool: return d.room == rid and d.side == side)


func _blocked_by_door(rid: int, side: String, t: float) -> bool:
	for d in _door_spans(rid, side):
		var c: float = d.x if side == "N" or side == "S" else d.y
		if absf(t - c) < d.w / 2.0 + 0.9:
			return true
	return false


## Точка ближе dist к проходу этой комнаты (колонны и статуи не ставим перед дверью).
func _near_door(rid: int, x: float, y: float, dist: float) -> bool:
	for d in doors:
		if d.room == rid and Vector2(x - d.x, y - d.y).length() < dist:
			return true
	return false


func _breakable(kind: String, x: float, y: float) -> void:
	break_n += 1
	marker("Break_%s_%03d" % [kind, break_n], x, y, 0.0, Vector3.ONE, rng.randf_range(0.0, TAU))
	_occupy(x, y, 0.45)


func _cluster(x: float, y: float, n: int, kinds: Array) -> void:
	for k in n:
		for _t in 20:
			var px := x + rng.randf_range(-1.0, 1.0)
			var py := y + rng.randf_range(-1.0, 1.0)
			if _free(px, py, 0.4):
				_breakable(kinds[rng.randi() % kinds.size()], px, py)
				break


func _wall_spots(room: Dictionary, inset: float, step: float) -> Array:
	var r: Rect2i = room.rect
	var pts: Array = []
	var t := r.position.x + 1.5
	while t < r.end.x - 1.4:
		if not _blocked_by_door(room.id, "N", t):
			pts.append(Vector2(t, r.end.y - inset))
		if not _blocked_by_door(room.id, "S", t):
			pts.append(Vector2(t, r.position.y + inset))
		t += step
	t = r.position.y + 1.5
	while t < r.end.y - 1.4:
		if not _blocked_by_door(room.id, "W", t):
			pts.append(Vector2(r.position.x + inset, t))
		if not _blocked_by_door(room.id, "E", t):
			pts.append(Vector2(r.end.x - inset, t))
		t += step
	return pts


func _decorate() -> void:
	# проходы: рамы в высоких стенах, низкие столбики в южных
	for k in doors.size():
		var d: Dictionary = doors[k]
		marker("Door_%02d" % k, d.x, d.y, 0.0, Vector3(d.w / 2.0, 0.2, 1.0), 0.0 if d.along_x else PI / 2)
		_occupy(d.x, d.y, 2.6)
		if d.side == "N":
			place("doorframe", d.x, d.y, 0.0, 0.0, 1.0, 0.1)
		elif d.side == "S":
			place("doorposts", d.x, d.y, 0.0, 0.0, 1.0, 0.1)
		else:
			place("doorframe", d.x, d.y, 0.0, PI / 2, 1.0, 0.1)
	_occupy(ascent_pos.x, ascent_pos.y, 2.0)
	if has_desc:
		_occupy(desc.x, desc.y, 3.4)
	for room in rooms:
		_decorate_room(room)
	# ломаемые предметы и в коридорах — по одному у стен
	for c in corridors:
		if rng.randf() < 0.7:
			var r: Rect2i = c.rect
			var px: float
			var py: float
			if r.size.y > r.size.x:
				px = r.position.x + 0.6 if rng.randf() < 0.5 else r.end.x - 0.6
				py = rng.randf_range(r.position.y + 1.5, r.end.y - 1.5)
			else:
				px = rng.randf_range(r.position.x + 1.5, r.end.x - 1.5)
				py = r.position.y + 0.6 if rng.randf() < 0.5 else r.end.y - 0.6
			if _free(px, py, 0.4):
				_breakable(["pot", "urn", "barrel"][rng.randi() % 3], px, py)
	# спуск: колодец, печать на входе, перила, жаровни у входа
	if has_desc:
		var dx := float(desc.x)
		var dy := float(desc.y)
		place("descent_well", dx, dy, 0.0, 0.0, 1.0, 0.0)
		place("descent_seal", dx, dy, 0.0, 0.0, 1.0, 0.0)
		_box(props_body, Vector3(0.45, 1.0, 4.6), Vector3(dx - 2.2, 0.5, -(dy + 0.2)), 0.0)
		_box(props_body, Vector3(0.45, 1.0, 4.6), Vector3(dx + 2.2, 0.5, -(dy + 0.2)), 0.0)
		_box(props_body, Vector3(4.8, 1.0, 0.45), Vector3(dx, 0.5, -(dy + 2.2)), 0.0)
		_box(props_body, Vector3(4.4, 3.0, 0.4), Vector3(dx, 1.5, -(dy - 2.0)), 0.0)
		marker("Descent", dx, dy)
		for sx in [-1.0, 1.0]:
			light(dx + sx * 2.17, dy - 2.2, 1.9, "brazier")
	place("ascent_circle", ascent_pos.x, ascent_pos.y, 0.01, 0.0, 1.0, 0.0)
	marker("Ascent", ascent_pos.x, ascent_pos.y)
	for k in lights.size():
		var l: Array = lights[k]
		marker("Light_%03d_%s" % [k, l[3]], l[0], l[1], l[2])
	stats.breakables = break_n
	stats.lights = lights.size()
	stats.doors = doors.size()


func _decorate_room(room: Dictionary) -> void:
	var r: Rect2i = room.rect
	var kind: String = room.kind
	var x0 := float(r.position.x)
	var y0 := float(r.position.y)
	var x1 := float(r.end.x)
	var y1 := float(r.end.y)
	var cx := (x0 + x1) / 2.0
	var cy := (y0 + y1) / 2.0
	var hx := (x1 - x0) / 2.0
	var hy := (y1 - y0) / 2.0
	var rid: int = room.id
	marker("Room_%02d_%s" % [rid, kind] + ("_%d" % room.waves if room.waves > 0 else ""), cx, cy, 0.0, Vector3(hx, hy, 1.0))
	# факелы: северная стена (видна лицом), боковые стены
	var t := x0 + 2.0
	while t < x1 - 1.5:
		if not _blocked_by_door(rid, "N", t):
			place("torch_wall", t, y1, 2.1, 0.0, 1.0, 0.3)
			light(t, y1 - 0.5, 2.3)
		t += 4.5
	for s in [["W", x0, PI / 2], ["E", x1, -PI / 2]]:
		t = y0 + 2.5
		while t < y1 - 2.0:
			if not _blocked_by_door(rid, s[0], t):
				place("torch_wall", s[1], t, 2.1, s[2], 1.0, 0.3)
				light(s[1] + (0.5 if s[0] == "W" else -0.5), t, 2.3)
			t += 5.0
	# цепи и знамёна на северной стене между факелами
	t = x0 + 4.25
	var k := 0
	while t < x1 - 2.0:
		if not _blocked_by_door(rid, "N", t):
			place("banner_torn" if k % 2 == 0 else "chains", t, y1, 0.0, 0.0, 1.0, 0.4)
		t += 4.5
		k += 1
	# углы: жаровни (бой, выход, вход) или кристаллы
	for p in [Vector2(x0 + 1.6, y0 + 1.6), Vector2(x1 - 1.6, y0 + 1.6), Vector2(x0 + 1.6, y1 - 1.6), Vector2(x1 - 1.6, y1 - 1.6)]:
		if kind in ["fight", "exit", "start"] and _free(p.x, p.y, 0.8):
			place("brazier", p.x, p.y, 0.0, rng.randf_range(0, 6), 1.0, 0.6, Vector3(0.7, 0.7, 1.2))
			light(p.x, p.y, 1.6, "brazier")
		elif _free(p.x, p.y, 0.8):
			place("crystals", p.x, p.y, 0.0, rng.randf_range(0, 6), rng.randf_range(0.8, 1.2), 0.6)
			light(p.x, p.y, 0.8, "crystal")
	# мелочь на полу (без коллизий)
	for _n in int(hx * hy / 9.0):
		var px := rng.randf_range(x0 + 1.2, x1 - 1.2)
		var py := rng.randf_range(y0 + 1.2, y1 - 1.2)
		if _free(px, py, 0.6) and Vector2(px - cx, py - cy).length() > 2.5:
			place(["bones", "rubble", "puddle", "rubble"][rng.randi() % 4], px, py, 0.01, rng.randf_range(0, 6), rng.randf_range(0.8, 1.3), 0.5)
	if kind == "start":
		marker("PlayerSpawn", cx, cy - 1.0)
		_occupy(cx, cy - 1.0, 1.5)
	if kind == "fight" and room.hall:
		# колонны рядами у боковых стен большого зала и статуи у северной стены
		for side in [-1.0, 1.0]:
			for n in 4:
				var py := y0 + 3.0 + n * (y1 - y0 - 6.0) / 3.0
				if not _near_door(rid, cx + side * (hx - 3.0), py, 4.0):
					place("pillar", cx + side * (hx - 3.0), py, 0.0, 0.0, 1.0, 0.9, Vector3(0.9, 0.9, WALL_H))
		for sx in [-4.0, 4.0]:
			if not _near_door(rid, cx + sx, y1 - 1.2, 4.0):
				place("statue_knight", cx + sx, y1 - 1.2, 0.0, 0.0, 1.0, 0.9, Vector3(1.1, 1.1, 2.6))
	elif kind == "fight":
		for _n in 2:
			for _t in 30:
				var px := rng.randf_range(x0 + 3, x1 - 3)
				var py := rng.randf_range(y0 + 3, y1 - 3)
				if _free(px, py, 1.2) and Vector2(px - cx, py - cy).length() > 2.5:
					place("pillar_broken", px, py, 0.0, rng.randf_range(0, 1.6), 1.0, 1.0, Vector3(0.9, 0.9, 1.8))
					break
	if kind == "treasure":
		var chy := cy if _blocked_by_door(rid, "N", cx) else y1 - 2.2
		marker("Chest_%d" % rid, cx, chy)
		_occupy(cx, chy, 1.6)
		for sx in [-2.6, 2.6]:
			if not _near_door(rid, cx + sx, y1 - 1.2, 4.0):
				place("statue_knight", cx + sx, y1 - 1.2, 0.0, 0.0, 0.9, 0.9, Vector3(1.0, 1.0, 2.4))
		if _free(x0 + 2.2, cy, 1.3) and not _blocked_by_door(rid, "W", cy):
			place("sarcophagus", x0 + 2.2, cy, 0.0, 0.0, 1.0, 1.3, Vector3(1.2, 2.3, 1.0))
		if _free(x1 - 2.2, cy, 1.2) and not _blocked_by_door(rid, "E", cy):
			place("altar_candles", x1 - 2.2, cy, 0.0, PI / 2, 1.0, 1.2, Vector3(0.9, 1.7, 1.0))
			light(x1 - 2.2, cy, 1.3, "candle")
	if kind == "exit":
		for sx in [-4.5, 4.5]:
			if not _near_door(rid, cx + sx, y1 - 1.2, 4.0):
				place("statue_knight", cx + sx, y1 - 1.2, 0.0, 0.0, 1.0, 0.9, Vector3(1.1, 1.1, 2.6))
	# ломаемые предметы: кучки у стен
	var kinds: Array = {"storage": ["crate", "barrel", "crate", "barrel", "pot"], "treasure": ["urn", "pot", "urn"]}.get(kind, ["pot", "urn", "pot", "crate", "barrel"])
	var spots := _wall_spots(room, 1.1, 2.6)
	_shuffle(spots)
	var n_clusters: int = {"storage": 9, "start": 2, "treasure": 3}.get(kind, 3 + int(hx * hy / 50.0))
	for p in spots.slice(0, n_clusters):
		_cluster(p.x, p.y, rng.randi_range(3, 5) if kind == "storage" else rng.randi_range(2, 4), kinds)
