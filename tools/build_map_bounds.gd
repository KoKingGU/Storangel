extends SceneTree
## Строит невидимые границы карты: scenes/map_bounds.tscn (стены-коллизии по краю, чтобы игрок не падал в бездну).
##
## Запуск из папки проекта (после правок острова, моста, дорожки или арены):
##   godot --headless -s res://tools/build_map_bounds.gd
##
## Как работает:
## 1. Загружает scenes/main.tscn (старые границы MapBounds убираются), сверху вниз пускает лучи
##    по сетке с шагом STEP и получает высоту пола в каждой клетке.
## 2. От точки появления игрока заливкой ищет всё, куда можно дойти пешком: соседние клетки,
##    где перепад высоты не больше MAX_STEP (это пологий склон, а не обрыв).
## 3. Внутренние «дыры» (деревья, камни, колонны) заливаются, остаётся одна область —
##    остров + мостик + дорожка + лестница + арена. Её внешний контур упрощается до отрезков.
## 4. На каждый отрезок ставится тонкая высокая стена-коллизия (BoxShape3D). Её не видно,
##    картинка игры не меняется.
## Внешний вид карты этот скрипт не трогает, он только пересоздаёт scenes/map_bounds.tscn.

const OUT_PATH := "res://scenes/map_bounds.tscn"
const STEP := 0.25          ## шаг сетки лучей, м
const MAX_STEP := 0.25      ## наибольший перепад высоты между соседними клетками (шаг 0.25 м = склон 45°), м
const BLUR := 3             ## сглаживание области перед контуром, клеток: убирает зубцы края короче ~1.5 м
const SIMPLIFY := 0.4       ## насколько контур может отходить от края при упрощении, м
const THICKNESS := 0.4      ## толщина стены, м
const OUTSET := 0.2         ## на сколько стена сдвинута наружу от края (внутренняя грань — по краю), м
const BELOW := 4.0          ## стена уходит ниже самого низкого пола на столько, м
const ABOVE := 6.0          ## и поднимается выше самого высокого пола на столько, м

var _frames := 0
var _scene: Node
var _world: Node3D


func _init() -> void:
	_scene = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	root.add_child(_scene)
	_world = _scene.get_node("Game/Viewport/World")
	# Старые границы не должны попасть в лучи, иначе контур с каждым запуском сжимался бы.
	var old := _world.get_node_or_null("MapBounds")
	if old:
		_world.remove_child(old)
		old.free()


func _physics_process(_delta: float) -> bool:
	_frames += 1
	if _frames == 5:
		_build()
		quit()
	return false


func _build() -> void:
	var player := _world.get_node("Player") as CharacterBody3D
	player.process_mode = Node.PROCESS_MODE_DISABLED

	# --- 1. Карта высот
	var bounds := _collision_bounds(player)
	var x0 := floorf(bounds.position.x) - 2.0
	var z0 := floorf(bounds.position.z) - 2.0
	var nx := int(ceilf((bounds.end.x + 2.0 - x0) / STEP)) + 1
	var nz := int(ceilf((bounds.end.z + 2.0 - z0) / STEP)) + 1
	var top := bounds.end.y + 5.0
	var bottom := bounds.position.y - 5.0
	var space := _world.get_world_3d().direct_space_state
	var h := PackedFloat32Array()
	h.resize(nx * nz)
	for iz in nz:
		for ix in nx:
			var x := x0 + ix * STEP
			var z := z0 + iz * STEP
			var q := PhysicsRayQueryParameters3D.create(Vector3(x, top, z), Vector3(x, bottom, z))
			q.exclude = [player.get_rid()]
			var hit := space.intersect_ray(q)
			h[iz * nx + ix] = (hit.position as Vector3).y if hit else NAN

	# --- 2. Куда можно дойти пешком от точки появления
	var spawn_node := _world.find_child("PlayerSpawn", true, false) as Node3D
	var spawn := spawn_node.global_position if spawn_node else player.global_position
	var start := _nearest_cell(h, nx, nz, x0, z0, spawn)
	var reach := PackedByteArray()
	reach.resize(nx * nz)
	var queue := PackedInt32Array([start])
	reach[start] = 1
	var head := 0
	while head < queue.size():
		var c := queue[head]
		head += 1
		var cx := c % nx
		var cz := c / nx
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var ax: int = cx + d.x
			var az: int = cz + d.y
			if ax < 0 or az < 0 or ax >= nx or az >= nz:
				continue
			var n := az * nx + ax
			if reach[n] or is_nan(h[n]) or absf(h[n] - h[c]) > MAX_STEP:
				continue
			reach[n] = 1
			queue.append(n)

	# --- 3. Заливаем дыры: снаружи — всё, куда можно попасть от края сетки, не заходя в область
	var outside := PackedByteArray()
	outside.resize(nx * nz)
	queue = PackedInt32Array()
	for ix in nx:
		for iz in [0, nz - 1]:
			var c: int = iz * nx + ix
			if not reach[c] and not outside[c]:
				outside[c] = 1
				queue.append(c)
	for iz in nz:
		for ix in [0, nx - 1]:
			var c: int = iz * nx + ix
			if not reach[c] and not outside[c]:
				outside[c] = 1
				queue.append(c)
	head = 0
	while head < queue.size():
		var c := queue[head]
		head += 1
		var cx := c % nx
		var cz := c / nx
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var ax: int = cx + d.x
			var az: int = cz + d.y
			if ax < 0 or az < 0 or ax >= nx or az >= nz:
				continue
			var n := az * nx + ax
			if reach[n] or outside[n]:
				continue
			outside[n] = 1
			queue.append(n)
	var region := PackedByteArray()
	region.resize(nx * nz)
	var h_min := INF
	var h_max := -INF
	for c in nx * nz:
		region[c] = 0 if outside[c] else 1
		if reach[c]:
			h_min = minf(h_min, h[c])
			h_max = maxf(h_max, h[c])
	region = _smooth(region, nx, nz, BLUR)
	_fix_diagonals(region, nx, nz)

	# --- 4. Контур и стены
	var loop := _outer_contour(region, nx, nz)
	var pts := PackedVector2Array()
	for v in loop:
		pts.append(Vector2(x0 + (v.x - 0.5) * STEP, z0 + (v.y - 0.5) * STEP))
	var simple := _simplify_closed(pts, SIMPLIFY)
	_save(simple, h_min - BELOW, h_max + ABOVE)
	print("MapBounds: grid %dx%d, contour %d -> %d walls, floor y %.2f..%.2f, saved %s" % [
		nx, nz, pts.size(), simple.size(), h_min, h_max, OUT_PATH])


## Общие границы всех коллизий уровня (без игрока).
func _collision_bounds(player: CollisionObject3D) -> AABB:
	var box := AABB()
	var first := true
	for node in _world.find_children("*", "CollisionShape3D", true, false):
		var cs := node as CollisionShape3D
		if cs.shape == null or player.is_ancestor_of(cs):
			continue
		var b := cs.global_transform * cs.shape.get_debug_mesh().get_aabb()
		box = b if first else box.merge(b)
		first = false
	return box


func _nearest_cell(h: PackedFloat32Array, nx: int, nz: int, x0: float, z0: float, p: Vector3) -> int:
	var cx := clampi(roundi((p.x - x0) / STEP), 0, nx - 1)
	var cz := clampi(roundi((p.z - z0) / STEP), 0, nz - 1)
	for r in 40:
		for dz in range(-r, r + 1):
			for dx in range(-r, r + 1):
				var ax := cx + dx
				var az := cz + dz
				if ax >= 0 and az >= 0 and ax < nx and az < nz and not is_nan(h[az * nx + ax]):
					return az * nx + ax
	return cz * nx + cx


## Сглаживание области: усредняем окном (2*r+1)^2 и оставляем клетки, где больше половины занято.
## Зубцы короче окна исчезают, контур становится плавным и стены не цепляют персонажа.
func _smooth(region: PackedByteArray, nx: int, nz: int, r: int) -> PackedByteArray:
	var tmp := PackedFloat32Array()
	tmp.resize(nx * nz)
	var win := float(2 * r + 1)
	for iz in nz:
		for ix in nx:
			var sum := 0.0
			for k in range(-r, r + 1):
				var ax := ix + k
				if ax >= 0 and ax < nx:
					sum += region[iz * nx + ax]
			tmp[iz * nx + ix] = sum / win
	var out := PackedByteArray()
	out.resize(nx * nz)
	for iz in nz:
		for ix in nx:
			var sum := 0.0
			for k in range(-r, r + 1):
				var az := iz + k
				if az >= 0 and az < nz:
					sum += tmp[az * nx + ix]
			out[iz * nx + ix] = 1 if sum / win > 0.5 else 0
	return out


## Клетки области, касающиеся друг друга только углом, соединяем (иначе контур «перекручивается»).
func _fix_diagonals(region: PackedByteArray, nx: int, nz: int) -> void:
	var changed := true
	while changed:
		changed = false
		for iz in nz - 1:
			for ix in nx - 1:
				var a := region[iz * nx + ix]
				var b := region[iz * nx + ix + 1]
				var c := region[(iz + 1) * nx + ix]
				var d := region[(iz + 1) * nx + ix + 1]
				if a and d and not b and not c:
					region[iz * nx + ix + 1] = 1
					changed = true
				elif b and c and not a and not d:
					region[iz * nx + ix] = 1
					changed = true


## Внешний контур области по рёбрам клеток. Вершина (i, j) — левый верхний угол клетки (i, j).
## Рёбра направлены так, что область всегда слева — контур идёт против часовой стрелки (в осях x, z).
func _outer_contour(region: PackedByteArray, nx: int, nz: int) -> Array[Vector2i]:
	var nxt := {}
	var inside := func(x: int, z: int) -> bool:
		return x >= 0 and z >= 0 and x < nx and z < nz and region[z * nx + x] == 1
	for iz in nz:
		for ix in nx:
			if not inside.call(ix, iz):
				continue
			if not inside.call(ix, iz - 1):
				nxt[Vector2i(ix + 1, iz)] = Vector2i(ix, iz)          # верхнее ребро: справа налево
			if not inside.call(ix, iz + 1):
				nxt[Vector2i(ix, iz + 1)] = Vector2i(ix + 1, iz + 1)  # нижнее: слева направо
			if not inside.call(ix - 1, iz):
				nxt[Vector2i(ix, iz)] = Vector2i(ix, iz + 1)          # левое: сверху вниз
			if not inside.call(ix + 1, iz):
				nxt[Vector2i(ix + 1, iz + 1)] = Vector2i(ix + 1, iz)  # правое: снизу вверх
	# Самый длинный замкнутый контур — внешний.
	var best: Array[Vector2i] = []
	var seen := {}
	for s in nxt:
		if seen.has(s):
			continue
		var loop: Array[Vector2i] = []
		var v: Vector2i = s
		while not seen.has(v):
			seen[v] = true
			loop.append(v)
			v = nxt[v]
		if loop.size() > best.size():
			best = loop
	return best


## Упрощение замкнутой ломаной (Дуглас — Пекер).
func _simplify_closed(pts: PackedVector2Array, eps: float) -> PackedVector2Array:
	var n := pts.size()
	# Разрезаем по двум самым далёким друг от друга точкам.
	var a := 0
	var b := 0
	var far := -1.0
	for i in n:
		var d := pts[0].distance_squared_to(pts[i])
		if d > far:
			far = d
			b = i
	far = -1.0
	for i in n:
		var d := pts[b].distance_squared_to(pts[i])
		if d > far:
			far = d
			a = i
	if a > b:
		var t := a
		a = b
		b = t
	var first := PackedVector2Array(pts.slice(a, b + 1))
	var second := PackedVector2Array(pts.slice(b))
	second.append_array(pts.slice(0, a + 1))
	var out := _dp(first, eps)
	out.remove_at(out.size() - 1)
	var tail := _dp(second, eps)
	tail.remove_at(tail.size() - 1)
	out.append_array(tail)
	return out


func _dp(pts: PackedVector2Array, eps: float) -> PackedVector2Array:
	if pts.size() < 3:
		return pts
	var a := pts[0]
	var b := pts[pts.size() - 1]
	var idx := 0
	var far := -1.0
	for i in range(1, pts.size() - 1):
		var d := Geometry2D.get_closest_point_to_segment(pts[i], a, b).distance_to(pts[i])
		if d > far:
			far = d
			idx = i
	if far <= eps:
		return PackedVector2Array([a, b])
	var left := _dp(PackedVector2Array(pts.slice(0, idx + 1)), eps)
	var right := _dp(PackedVector2Array(pts.slice(idx)), eps)
	left.remove_at(left.size() - 1)
	left.append_array(right)
	return left


func _save(poly: PackedVector2Array, y_bottom: float, y_top: float) -> void:
	var body := StaticBody3D.new()
	body.name = "MapBounds"
	var height := y_top - y_bottom
	var n := poly.size()
	for i in n:
		var a := poly[i]
		var b := poly[(i + 1) % n]
		var dir := b - a
		var length := dir.length()
		if length < 0.01:
			continue
		dir /= length
		# Область слева от направления обхода, значит наружу — направо.
		var outward := Vector2(-dir.y, dir.x)
		var mid := (a + b) * 0.5 + outward * OUTSET
		var shape := BoxShape3D.new()
		# Удлиняем на толщину, чтобы соседние стены перекрывались на углах и не было щелей.
		shape.size = Vector3(length + THICKNESS * 2.0, height, THICKNESS).snappedf(0.001)
		var cs := CollisionShape3D.new()
		cs.name = "Wall%03d" % i
		cs.shape = shape
		cs.transform = Transform3D(
			Basis(Vector3.UP, -atan2(dir.y, dir.x)),
			Vector3(mid.x, (y_bottom + y_top) * 0.5, mid.y)).orthonormalized()
		body.add_child(cs)
		cs.owner = body
	var packed := PackedScene.new()
	packed.pack(body)
	var err := ResourceSaver.save(packed, OUT_PATH)
	if err != OK:
		push_error("MapBounds: не удалось сохранить %s (%d)" % [OUT_PATH, err])
	body.free()
