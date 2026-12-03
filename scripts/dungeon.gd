extends Node3D
## Подземелье: этажи — список в scripts/dungeon_floors.gd. Каждый вход и спуск строит новый этаж
## процедурно (scripts/dungeon_generator.gd: план комнат и коридоров, пол, скалы, коллизии, декор
## из модульного набора Blender art_source/dungeon/build_dungeon_kit.py). Этаж может быть и готовой
## моделью (ключ "scene" в записи этажа). Код ниже читает только маркеры этажа:
##   PlayerSpawn, Ascent (круг возврата наверх), Descent (спуск на следующий этаж),
##   Room_<nn>_<вид>[_<волны>] — комната (масштаб маркера = половина размера), вид: start, fight, treasure, storage, exit;
##   Door_<nn> — проход между коридором и комнатой (масштаб X = половина ширины);
##   Chest_<n> — сундук, Break_<pot|urn|crate|barrel>_<nnn> — ломаемый предмет, Light_<nnn>_<вид> — пятно света.
## В боевой комнате (fight, exit) двери запечатываются, пока не побеждены все волны врагов.
## Узел повёрнут на 51° (как камера): «вверх по карте» (ось Y в Blender) смотрит вверх по экрану.

signal ascend_requested(cleared: bool)
signal message(text: String)

const FLOORS := preload("res://scripts/dungeon_floors.gd")
const PROPS := preload("res://assets/dungeon/Props.glb")
const KIT := preload("res://assets/dungeon/DungeonKit.glb")
const GENERATOR := preload("res://scripts/dungeon_generator.gd")
const TOON_MATERIAL := preload("res://shaders/toon_material.tres")
const LIGHT_POOL := preload("res://shaders/light_pool.gdshader")
const ENEMY := preload("res://scripts/enemy.gd")
const BREAKABLE := preload("res://scripts/breakable.gd")
const CHEST := preload("res://scripts/chest.gd")
const SHADE_MODEL := preload("res://assets/enemies/Shade.glb")
const KEEPER_MODEL := preload("res://assets/enemies/Keeper.glb")
const GLOW_MAX := 1.3
## Радиус пятна света (м) по виду огня.
const POOL_RADIUS := {"torch": 3.4, "brazier": 4.2, "crystal": 2.6, "candle": 2.4}
const POOL_COLOR := {"crystal": Color(0.62, 0.42, 1.0), "candle": Color(1.0, 0.75, 0.45)}
const INTERACT_RADIUS := 1.9

var player: CharacterBody3D
var camera: Camera3D
var sun_dir := Vector3(-0.5, -0.7, -0.5)
var floor_index := 0
## Сид плана для проверки и отладки (−1 — новый случайный план при каждом входе).
var debug_seed := -1
var last_seed := 0

var _level: Node3D
var _props: Node3D
var _kit: Node3D
var _rooms: Array = []        # {name, kind, waves, center: Vector2, half: Vector2, doors: [], state, wave}
var _doors: Array = []        # {marker, barrier}
var _chests: Array = []
var _ascent: Node3D
var _descent: Node3D
var _spawn: Node3D
var _active: Dictionary = {}
var _spawning := false
var _hint := ""
var _hint_action := Callable()
var _enemies_root: Node3D
var _stone: ShaderMaterial


func _ready() -> void:
	_props = PROPS.instantiate()   # образцы предметов (не в дереве сцены, только для копирования)
	_kit = KIT.instantiate()       # модули декора для генератора (тоже вне дерева)
	_stone = (TOON_MATERIAL as ShaderMaterial).duplicate() as ShaderMaterial


func _exit_tree() -> void:
	if _props:
		_props.free()
		_props = null
	if _kit:
		_kit.free()
		_kit = null


## Вход в подземелье с поверхности: первый этаж заново, с новым планом (враги, предметы, сундуки — всё на месте).
func enter() -> void:
	load_floor(0)
	_prewarm()


func reset() -> void:
	if _enemies_root and is_instance_valid(_enemies_root):
		for e in _enemies_root.get_children():
			e.queue_free()
	_active = {}
	_spawning = false


## Строит этаж с номером index (0 — первый).
func load_floor(index: int) -> void:
	reset()
	floor_index = clampi(index, 0, FLOORS.count() - 1)
	for c in get_children():
		remove_child(c)
		c.queue_free()
	_rooms.clear()
	_doors.clear()
	_chests.clear()
	_ascent = null
	_descent = null
	var info: Dictionary = FLOORS.get_floor(floor_index)
	_stone.set_shader_parameter("brightness", float(info.get("brightness", 1.0)))
	_stone.set_shader_parameter("tint", info.get("tint", Color.WHITE))
	if info.has("scene"):
		_level = (load(info.scene) as PackedScene).instantiate()
	else:
		var gen = GENERATOR.new()
		var s: int = int(info.get("seed", debug_seed if debug_seed >= 0 else randi() % 1000000))
		_level = gen.build(info, s, _kit)
		last_seed = gen.stats.seed
		print("Подземелье: %s — сид %d, комнат %d, %.0f мс" % [info.name, last_seed, gen.stats.rooms,
			gen.stats.plan_ms + gen.stats.mesh_ms + gen.stats.decor_ms])
	_level.name = "Level"
	add_child(_level)
	_apply_materials(_level)
	_enemies_root = Node3D.new()
	_enemies_root.name = "Enemies"
	add_child(_enemies_root)
	_read_markers()
	LevelBatcher.batch(_level, func(mi: MeshInstance3D, s: int) -> Material: return mi.get_surface_override_material(s))


## Где и куда лицом встаёт героиня при входе на этаж.
func spawn_transform() -> Transform3D:
	var up_map := (_level.global_basis * Vector3(0, 0, -1)).normalized()
	return Transform3D(Basis(Vector3.UP, atan2(up_map.x, up_map.z)), _spawn.global_position + Vector3.UP * 0.3)


func floor_name() -> String:
	return str(FLOORS.get_floor(floor_index).name)


## Подсказка у предмета, с которым можно взаимодействовать ("" — нет).
func hint_text() -> String:
	return _hint


func is_cleared() -> bool:
	for r in _rooms:
		if r.waves > 0 and r.state != "cleared":
			return false
	return true


# ---------------------------------------------------------------- игра

func _physics_process(_delta: float) -> void:
	if not visible or player == null or _level == null:
		return
	var p := _map(player.global_position)
	# бой: вошли в боевую комнату — двери запечатываются, волны врагов
	if _active.is_empty():
		for r in _rooms:
			if r.waves > 0 and r.state == "idle" and _inside(p, r, 1.4):
				_start_fight(r)
				break
	elif not _spawning and _alive() == 0:
		var r: Dictionary = _active
		if r.wave + 1 < r.waves:
			_spawn_wave(r, r.wave + 1)
		else:
			r.state = "cleared"
			_active = {}
			_set_doors(r, false)
			message.emit("Этаж зачищен!" if is_cleared() else "Комната зачищена")
	_update_interaction(p)


func _update_interaction(p: Vector2) -> void:
	_hint = ""
	_hint_action = Callable()
	if player.dead or not player.controls_enabled:
		return
	for c in _chests:
		if not c.opened and _map(c.global_position).distance_to(p) < INTERACT_RADIUS:
			_hint = "E — открыть сундук"
			_hint_action = c.open
	if _ascent and _map(_ascent.global_position).distance_to(p) < 1.6:
		_hint = "E — вернуться на поверхность"
		_hint_action = func() -> void: ascend_requested.emit(is_cleared())
	if _descent and _map(_descent.global_position).distance_to(p + Vector2(0, 2.8)) < 2.2:
		if floor_index + 1 < FLOORS.count():
			_hint = "E — спуститься на следующий этаж"
			_hint_action = _descend
		else:
			_hint = "Спуск запечатан — новые этажи скоро"
	if _hint_action.is_valid() and _active.is_empty() and Input.is_action_just_pressed("interact"):
		_hint_action.call()


func _descend() -> void:
	load_floor(floor_index + 1)
	player.teleport(spawn_transform())
	message.emit(floor_name())


func _start_fight(r: Dictionary) -> void:
	_active = r
	r.state = "fight"
	_set_doors(r, true)
	_spawn_wave(r, 0)


func _spawn_wave(r: Dictionary, i: int) -> void:
	r.wave = i
	_spawning = true
	if i > 0:
		message.emit("Волна %d из %d" % [i + 1, r.waves])
	await get_tree().create_timer(0.6 if i == 0 else 1.0).timeout
	if _active != r:
		_spawning = false
		return
	var area: float = r.half.x * r.half.y * 4.0
	var n := clampi(int(area / 55.0) + i, 3, 6)
	for k in n:
		if _active != r:
			break
		var e: CharacterBody3D = ENEMY.new()
		e.setup("keeper" if k % 3 == 2 else "shade", player)
		_enemies_root.add_child(e)
		e.global_position = _spawn_point(r)
		await get_tree().create_timer(0.2).timeout
	_spawning = false


## Случайная свободная точка в комнате, подальше от героини.
func _spawn_point(r: Dictionary) -> Vector3:
	var space := get_world_3d().direct_space_state
	var q := PhysicsShapeQueryParameters3D.new()
	var sph := SphereShape3D.new()
	sph.radius = 0.7
	q.shape = sph
	q.collision_mask = 1
	var best := _world(r.center)
	for _t in 40:
		var mp: Vector2 = r.center + Vector2(randf_range(-1, 1) * (r.half.x - 2.0), randf_range(-1, 1) * (r.half.y - 2.0))
		var wp := _world(mp)
		q.transform = Transform3D(Basis(), wp + Vector3.UP * 0.9)
		if not space.intersect_shape(q, 1).is_empty():
			continue
		best = wp
		if wp.distance_to(player.global_position) > 5.0:
			break
	return best + Vector3.UP * 0.2


func _alive() -> int:
	var n := 0
	for e in _enemies_root.get_children():
		if e.has_method("is_dead") and not e.is_dead():
			n += 1
	return n


func _set_doors(r: Dictionary, closed: bool) -> void:
	for d in r.doors:
		var b: StaticBody3D = d.barrier
		b.visible = closed
		(b.get_child(0) as CollisionShape3D).disabled = not closed
		if closed:
			b.scale = Vector3(1, 0.05, 1)
			b.create_tween().tween_property(b, "scale", Vector3.ONE, 0.25)


# ---------------------------------------------------------------- построение этажа

func _read_markers() -> void:
	var pools: Array = []
	var room_nodes: Array = []
	var door_nodes: Array = []
	for n in _level.find_children("*", "Node3D", true, false):
		if n is VisualInstance3D or n is CollisionObject3D or n is CollisionShape3D:
			continue
		var nm := String(n.name)
		if nm == "PlayerSpawn":
			_spawn = n
		elif nm == "Ascent":
			_ascent = n
		elif nm == "Descent":
			_descent = n
		elif nm.begins_with("Room_"):
			room_nodes.append(n)
		elif nm.begins_with("Door_"):
			door_nodes.append(n)
		elif nm.begins_with("Chest_"):
			_make_chest(n)
		elif nm.begins_with("Break_"):
			_make_breakable(n, nm.split("_")[1])
		elif nm.begins_with("Light_"):
			pools.append([n.global_position, nm.split("_")[-1]])
	for n in room_nodes:
		var parts := String(n.name).split("_")
		_rooms.append({
			"name": n.name, "kind": parts[2], "waves": int(parts[3]) if parts.size() > 3 else 0,
			"center": _map(n.global_position), "half": Vector2(n.scale.x, n.scale.z),
			"doors": [], "state": "idle", "wave": -1,
		})
	for n in door_nodes:
		var d := {"marker": n, "barrier": _make_barrier(n)}
		var dp := _map(n.global_position)
		for r in _rooms:
			if _inside(dp, r, -0.6):
				r.doors.append(d)
		_doors.append(d)
	_make_pools(pools)


## Красная руническая печать в проходе (слой 2: держит героиню и врагов).
func _make_barrier(marker: Node3D) -> StaticBody3D:
	var w := marker.scale.x * 2.0
	var b := StaticBody3D.new()
	b.collision_layer = 2
	b.collision_mask = 0
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(w + 0.4, 4.0, 0.5)
	cs.shape = bs
	cs.position.y = 2.0
	cs.disabled = true
	b.add_child(cs)
	var mi := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(w, 2.6)
	mi.mesh = quad
	mi.position.y = 1.3
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	var g := Gradient.new()
	g.set_color(0, Color(1.0, 0.25, 0.4, 0.65))
	g.set_color(1, Color(1.0, 0.25, 0.4, 0.0))
	var tex := GradientTexture2D.new()
	tex.gradient = g
	tex.fill_from = Vector2(0, 1)
	tex.fill_to = Vector2(0, 0)
	m.albedo_texture = tex
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	b.add_child(mi)
	add_child(b)
	b.global_transform = Transform3D(marker.global_basis.orthonormalized(), marker.global_position)
	b.visible = false
	return b


func _make_breakable(marker: Node3D, kind: String) -> void:
	var src := _props.find_child(kind.capitalize(), false, false) as MeshInstance3D
	if src == null:
		return
	var b: StaticBody3D = BREAKABLE.new()
	b.kind = kind
	b.mesh = src.mesh
	b.material = _surface_material(src)
	b.coin_mesh = (_props.find_child("Coin", false, false) as MeshInstance3D).mesh
	b.coin_material = TOON_MATERIAL
	b.player = player
	add_child(b)
	b.global_transform = Transform3D(Basis(Vector3.UP, randf() * TAU), marker.global_position)


func _make_chest(marker: Node3D) -> void:
	var src := _props.find_child("Chest", false, false) as Node3D
	var c: StaticBody3D = CHEST.new()
	c.model = src.duplicate()
	_apply_materials(c.model)
	c.coin_mesh = (_props.find_child("Coin", false, false) as MeshInstance3D).mesh
	c.coin_material = TOON_MATERIAL
	c.player = player
	add_child(c)
	c.global_transform = Transform3D(_level.global_basis.orthonormalized(), marker.global_position)
	_chests.append(c)


## Материал предмета из Props: M_Stylized → тот же камень этажа (toon-шейдер).
func _surface_material(mi: MeshInstance3D) -> Material:
	var m := mi.mesh.surface_get_material(0)
	if m and m.resource_name == "M_Stylized":
		return _stone
	return null


## Пятна света от факелов, жаровен и кристаллов — один MultiMesh на весь этаж.
func _make_pools(pools: Array) -> void:
	if pools.is_empty():
		return
	var base_col: Color = FLOORS.get_floor(floor_index).get("light_color", Color(1, 0.6, 0.3))
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	var pm := PlaneMesh.new()
	pm.size = Vector2(2, 2)
	mm.mesh = pm
	mm.instance_count = pools.size()
	var floor_y := global_position.y + 0.03
	for i in pools.size():
		var pos: Vector3 = pools[i][0]
		var kind: String = pools[i][1]
		var r: float = POOL_RADIUS.get(kind, 3.0)
		mm.set_instance_transform(i, Transform3D(Basis().scaled(Vector3(r, 1, r)), Vector3(pos.x, floor_y, pos.z)))
		var c: Color = POOL_COLOR.get(kind, base_col)
		mm.set_instance_custom_data(i, Color(c.r, c.g, c.b, randf()))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "LightPools"
	mmi.multimesh = mm
	var mat := ShaderMaterial.new()
	mat.shader = LIGHT_POOL
	mmi.material_override = mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.top_level = true
	add_child(mmi)
	mmi.global_transform = Transform3D.IDENTITY


## Материалы как у остальных локаций: M_Stylized → toon-шейдер этажа (темнее), свечение — без пересвета.
func _apply_materials(root: Node) -> void:
	var cache := {}
	var nodes := root.find_children("*", "MeshInstance3D", true, false)
	if root is MeshInstance3D:
		nodes.append(root)   # корень копии (сундук) — тоже меш
	for node in nodes:
		var mi := node as MeshInstance3D
		if mi.mesh == null:
			continue
		for i in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(i)
			if mat == null:
				continue
			if mat.resource_name == "M_Stylized":
				mi.set_surface_override_material(i, _stone)
			elif mat is BaseMaterial3D and (mat as BaseMaterial3D).emission_enabled:
				if not cache.has(mat):
					var glow := (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
					glow.emission_energy_multiplier = minf(glow.emission_energy_multiplier, GLOW_MAX)
					cache[mat] = glow
				mi.set_surface_override_material(i, cache[mat])
		# скала и пол — огромные плоскости: тень от них не нужна (стены и так тёмные)
		if String(mi.name).begins_with("Dungeon_") or mi.name == "Cap":
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


# ---------------------------------------------------------------- координаты карты

## Мировая точка → координаты карты из Blender (x вправо, y вверх по экрану).
func _map(p: Vector3) -> Vector2:
	var l := _level.to_local(p)
	return Vector2(l.x, -l.z)


func _world(m: Vector2) -> Vector3:
	return _level.to_global(Vector3(m.x, 0.0, -m.y))


func _inside(p: Vector2, r: Dictionary, inset: float) -> bool:
	var d: Vector2 = (p - r.center).abs()
	return d.x < r.half.x - inset and d.y < r.half.y - inset


## В вебе шейдер компилируется при первом показе: на мгновение ставим модели врагов перед камерой
## (экран в этот момент затемнён переходом), чтобы при появлении первой волны не было рывка.
func _prewarm() -> void:
	if camera == null:
		return
	var holder := Node3D.new()
	camera.add_child(holder)
	holder.position = Vector3(0, 0, -8)
	for scene in [SHADE_MODEL, KEEPER_MODEL]:
		var e: CharacterBody3D = ENEMY.new()
		e.setup("keeper" if scene == KEEPER_MODEL else "shade", null)
		holder.add_child(e)
		e.remove_from_group("targetable")
		e.remove_from_group("enemies")
		e.collision_layer = 0
		e.set_physics_process(false)
	for _f in 4:
		await get_tree().process_frame
	holder.queue_free()
