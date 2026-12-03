extends Node3D
## Подземелье «Сад Забвения» — первая комната забега (art_source/dungeon/build_dungeon.py, Blender).
## Острова над облаками: героиня появляется у каменных врат внизу карты, поднимается по мосту,
## на главном острове её запирает зелёный барьер и нападают две волны врагов.
## Когда все побеждены, загораются золотые врата выхода — через них героиня возвращается домой.
## Невидимые стены по краю островов и моста (DungeonBounds, слой 2) не дают упасть в облака.
##
## Узел поворачивается на 51° (как камера): ось Y Blender («вверх по карте») смотрит вверх по экрану.

signal exit_reached
signal message(text: String)

const LEVEL := preload("res://assets/dungeon/dungeon.glb")
const TOON_MATERIAL := preload("res://shaders/toon_material.tres")
const ENEMY := preload("res://scripts/enemy.gd")
const SHADE_MODEL := preload("res://assets/enemies/Shade.glb")
const KEEPER_MODEL := preload("res://assets/enemies/Keeper.glb")
const GLOW_MAX := 1.3
## Волны врагов: shade — Тень (ближний бой), keeper — Хранитель чаши (стреляет).
const WAVES := [
	["shade", "shade", "keeper"],
	["shade", "keeper", "shade", "shade"],
]
const EXIT_RADIUS := 1.6

enum Phase { WAITING, FIGHT, CLEARED, DONE }

var player: CharacterBody3D
var camera: Camera3D
var sun_dir := Vector3(-0.5, -0.7, -0.5)

var _level: Node3D
var _spawn: Node3D
var _exit: Node3D
var _enemy_spawns: Array[Node3D] = []
var _membrane_mat: StandardMaterial3D
var _phase := Phase.WAITING
## Бой начинается, когда героиня прошла маркер WaveTrigger (координата «вверх по карте»).
var _fight_y := 0.0
var _wave := -1
var _spawning := false
var _enemies_root: Node3D
var _barrier: StaticBody3D
var _barrier_mesh: MeshInstance3D
var _t := 0.0


func _ready() -> void:
	_level = LEVEL.instantiate()
	_level.name = "Level"
	add_child(_level)
	_apply_materials(_level)
	_spawn = _level.find_child("PlayerSpawn", true, false) as Node3D
	_exit = _level.find_child("ExitGate_Trigger", true, false) as Node3D
	_fight_y = _map_y((_level.find_child("WaveTrigger", true, false) as Node3D).global_position)
	var shafts: Array = []
	for n in _level.find_children("*", "Node3D", true, false):
		if n.name.begins_with("EnemySpawn_"):
			_enemy_spawns.append(n)
		elif n.name.begins_with("LightShaft_"):
			shafts.append((n as Node3D).global_position)
	for n in _level.find_children("*DungeonBounds*", "StaticBody3D", true, false):
		var b := n as StaticBody3D
		b.collision_layer = 2   # невидимые стены: держат героиню и врагов, огненные шары пролетают
		b.collision_mask = 0
	_setup_gates()
	LevelBatcher.batch(_level, func(mi: MeshInstance3D, s: int) -> Material: return mi.get_surface_override_material(s))
	# Атмосфера строится в мировых координатах, а узел подземелья сдвинут и повёрнут —
	# поэтому кладём её в узел с top_level (его координаты = мировые).
	var atmo := Node3D.new()
	atmo.name = "AtmosphereRoot"
	atmo.top_level = true
	add_child(atmo)
	atmo.global_transform = Transform3D.IDENTITY
	Atmosphere.build(atmo, _level_aabb(), sun_dir, camera, shafts)
	_enemies_root = Node3D.new()
	_enemies_root.name = "Enemies"
	add_child(_enemies_root)
	_make_barrier()


## Где и куда лицом встаёт героиня при входе.
func spawn_transform() -> Transform3D:
	var up_map := (_level.global_basis * Vector3(0, 0, -1)).normalized()  # «вверх по карте»
	var yaw := atan2(up_map.x, up_map.z)
	return Transform3D(Basis(Vector3.UP, yaw), _spawn.global_position + Vector3.UP * 0.3)


## Вход: всё сначала (враги убраны, барьер опущен, врата закрыты).
func enter() -> void:
	reset()
	_prewarm()


func reset() -> void:
	for e in _enemies_root.get_children():
		e.queue_free()
	_phase = Phase.WAITING
	_wave = -1
	_spawning = false
	_set_barrier(false)
	_set_exit_open(false)


func _physics_process(delta: float) -> void:
	_t += delta
	if not visible or player == null:
		return
	if _membrane_mat and _phase == Phase.CLEARED:
		var k := 0.5 + 0.5 * sin(_t * 3.0)
		_membrane_mat.albedo_color = Color(0.55, 0.92, 1.0).lerp(Color(0.85, 1.0, 1.0), k)
	match _phase:
		Phase.WAITING:
			if _map_y(player.global_position) > _fight_y:
				_start_fight()
		Phase.FIGHT:
			if not _spawning and _alive() == 0:
				if _wave + 1 < WAVES.size():
					_spawn_wave(_wave + 1)
				else:
					_phase = Phase.CLEARED
					_set_barrier(false)
					_set_exit_open(true)
					message.emit("Путь открыт — войди в золотые врата")
		Phase.CLEARED:
			var d := player.global_position - _exit.global_position
			d.y = 0.0
			if d.length() < EXIT_RADIUS:
				_phase = Phase.DONE
				exit_reached.emit()


func _start_fight() -> void:
	_phase = Phase.FIGHT
	_set_barrier(true)
	message.emit("Тени пробуждаются!")
	_spawn_wave(0)


func _spawn_wave(i: int) -> void:
	_wave = i
	_spawning = true
	var points := _enemy_spawns.duplicate()
	points.shuffle()
	# сначала точки подальше от героини
	points.sort_custom(func(a: Node3D, b: Node3D) -> bool:
		return a.global_position.distance_to(player.global_position) > b.global_position.distance_to(player.global_position))
	if i > 0:
		message.emit("Волна %d из %d" % [i + 1, WAVES.size()])
	await get_tree().create_timer(0.8 if i == 0 else 1.2).timeout
	var kinds: Array = WAVES[i]
	for k in kinds.size():
		if _phase != Phase.FIGHT:
			break
		var e: CharacterBody3D = ENEMY.new()
		e.setup(kinds[k], player)
		_enemies_root.add_child(e)
		var p: Node3D = points[k % points.size()]
		e.global_position = p.global_position + Vector3.UP * 0.2
		await get_tree().create_timer(0.25).timeout
	_spawning = false


func _alive() -> int:
	var n := 0
	for e in _enemies_root.get_children():
		if e.has_method("is_dead") and not e.is_dead():
			n += 1
	return n


## Координата «вверх по карте» в метрах Blender (−z узла уровня).
func _map_y(p: Vector3) -> float:
	return -_level.to_local(p).z


func _level_aabb() -> AABB:
	var aabb := AABB()
	var first := true
	for node in _level.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi.mesh == null:
			continue
		var box := mi.global_transform * mi.get_aabb()
		aabb = box if first else aabb.merge(box)
		first = false
	# обрывы уходят глубоко вниз — для облаков важна верхняя часть
	aabb.position.y = maxf(aabb.position.y, global_position.y - 2.0)
	return aabb


## Материалы как у стартовой локации: M_Stylized → общий toon-шейдер, свечение — без пересвета.
func _apply_materials(root: Node) -> void:
	var cache := {}
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi.mesh == null:
			continue
		for i in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(i)
			if mat == null:
				continue
			if mat.resource_name == "M_Stylized":
				mi.set_surface_override_material(i, TOON_MATERIAL)
			elif mat is BaseMaterial3D and (mat as BaseMaterial3D).emission_enabled:
				if not cache.has(mat):
					var glow := (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
					glow.emission_energy_multiplier = minf(glow.emission_energy_multiplier, GLOW_MAX)
					cache[mat] = glow
				mi.set_surface_override_material(i, cache[mat])


## Плёнки врат: своя полупрозрачная светящаяся пленка (у выхода гаснет и загорается кодом).
func _setup_gates() -> void:
	var exit_m := _level.find_child("ExitGate_Membrane", true, false) as MeshInstance3D
	if exit_m:
		_membrane_mat = StandardMaterial3D.new()
		_membrane_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_membrane_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_membrane_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		exit_m.material_override = _membrane_mat
	var entry_m := _level.find_child("EntryGate_Membrane", true, false) as MeshInstance3D
	if entry_m:
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.albedo_color = Color(0.6, 1.0, 0.85, 0.55)
		entry_m.material_override = m
	_set_exit_open(false)


func _set_exit_open(open: bool) -> void:
	if _membrane_mat:
		_membrane_mat.albedo_color = Color(0.7, 1.0, 1.0, 0.95) if open else Color(0.25, 0.3, 0.55, 0.6)


## Зелёный барьер на верхнем краю моста: на время боя назад не уйти.
func _make_barrier() -> void:
	_barrier = StaticBody3D.new()
	_barrier.name = "Barrier"
	_barrier.collision_layer = 2
	_barrier.collision_mask = 0
	var shape := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(4.2, 5.0, 0.5)
	shape.shape = bs
	shape.position.y = 2.5
	_barrier.add_child(shape)
	_barrier_mesh = MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(3.6, 2.6)
	_barrier_mesh.mesh = quad
	_barrier_mesh.position.y = 1.3
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	var g := Gradient.new()
	g.set_color(0, Color(0.3, 1.0, 0.6, 0.0))
	g.set_color(1, Color(0.3, 1.0, 0.6, 0.6))
	var tex := GradientTexture2D.new()
	tex.gradient = g
	tex.fill_from = Vector2(0, 0)
	tex.fill_to = Vector2(0, 1)
	m.albedo_texture = tex
	_barrier_mesh.material_override = m
	_barrier_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_barrier.add_child(_barrier_mesh)
	_level.add_child(_barrier)
	# маркер BridgeTop стоит сразу за стенками моста — барьер перекрывает проход целиком
	var top := _level.find_child("BridgeTop", true, false) as Node3D
	_barrier.global_position = top.global_position
	_set_barrier(false)


func _set_barrier(on: bool) -> void:
	if _barrier == null:
		return
	_barrier.visible = on
	_barrier.process_mode = Node.PROCESS_MODE_INHERIT if on else Node.PROCESS_MODE_DISABLED
	(_barrier.get_child(0) as CollisionShape3D).disabled = not on


## В вебе шейдер компилируется при первом показе: на секунду ставим модели врагов перед камерой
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
		e.set_physics_process(false)
		holder.add_child(e)
		e.remove_from_group("targetable")
		e.remove_from_group("enemies")
		e.collision_layer = 0
	for _f in 4:
		await get_tree().process_frame
	holder.queue_free()
