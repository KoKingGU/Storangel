extends Node3D
## Корневой скрипт стартовой локации (мир внутри SubViewport):
## - ставит игрока в маркер PlayerSpawn из start_zone.glb;
## - заменяет материал M_Stylized на toon-шейдер (цвет из вершин);
## - собирает одинаковые модули в MultiMesh (LevelBatcher) — главная оптимизация для веба;
## - деревья и колонны рисуются 3D-моделями (рисованные спрайты PaintedProps выключены по решению Art);
## - показывает подсказку у портала (маркер RunPortal_Trigger), а войдя в арку портала,
##   героиня переносится в подземелье (scripts/dungeon.gd) и возвращается обратно;
## - здоровье героини: полоска в углу, красная вспышка при ударе, при гибели — домой.

const TOON_MATERIAL := preload("res://shaders/toon_material.tres")
const PORTAL_RADIUS := 4.0
## Предельная яркость свечения (огонь, портал): ярче — уходит в белое пятно.
const GLOW_MAX := 1.3
## Во сколько раз деревья выше, чем в модулях start_zone (только по высоте).
const TREE_HEIGHT := 1.12

## Подсказка у портала (лежит в UI вне мира, назначается из сцены).
@export var hint: Label
## Слой интерфейса (HealthBar, HurtFlash, Banner, Fade) — назначается из game_root.gd.
var ui: CanvasLayer

const DUNGEON := preload("res://scripts/dungeon.gd")
## Где в мире стоит подземелье: далеко от стартового острова, их никогда не видно вместе.
const DUNGEON_ORIGIN := Vector3(400, 0, 0)
## Поворот подземелья — как у камеры: вход внизу экрана, врата выхода вверху.
const DUNGEON_YAW := 51.0
## Арка портала: полуширина прохода и толщина «плёнки», где срабатывает переход (м).
const PORTAL_HALF_WIDTH := 1.9
const PORTAL_DEPTH := 0.6

var _dungeon: Node3D
const PORTAL_HINT := "Портал в подземелье — войди в арку"
var _vignette: TextureRect
var _in_dungeon := false
var _busy := false

@onready var _level: Node3D = $StartZone
## Арена за мостом (сделана Art в Blender, см. art_source/hades_arena). Может отсутствовать.
@onready var _arena: Node3D = get_node_or_null("Arena")
@onready var _player: CharacterBody3D = $Player
@onready var _camera: Camera3D = $CameraRig/Camera3D

var _portal: Node3D
var _water_cache := {}
var _glow_cache := {}


func _ready() -> void:
	var spawn := _level.find_child("PlayerSpawn", true, false) as Node3D
	if spawn:
		_player.global_position = spawn.global_position + Vector3.UP * 0.5
	_portal = _level.find_child("RunPortal_Trigger", true, false) as Node3D

	_stretch_trees(_level)
	_apply_toon_materials(_level)
	if _arena:
		_apply_toon_materials(_arena)
	_add_bridge_collision()
	LevelBatcher.batch(_level, _material_for)
	$CameraRig.global_position = _player.global_position
	# Рисованные спрайты-«картонки» (PaintedProps) не строим: Art выбрал 3D-модели.
	# Вернуть: _painted = PaintedProps.build(_level, _camera)
	_build_atmosphere()
	_prewarm_shaders()
	_player.health_changed.connect(_on_health_changed)
	_player.hurt.connect(_on_player_hurt)
	_player.died.connect(_on_player_died)
	_player.gold_changed.connect(_on_gold_changed)
	if ui:
		_on_health_changed(_player.hp, _player.max_hp)


## В браузере (WebGL) шейдер компилируется в момент, когда объект с этим материалом
## впервые попадает в кадр, и игра на это время замирает (так было по дороге к мостику).
## Поэтому в первые кадры перед камерой ставим крошечные квадратики со всеми материалами
## мира — обычные и «пачкой» (MultiMesh), с тенью, — и все шейдеры компилируются сразу при загрузке.
func _prewarm_shaders() -> void:
	var mats := {}
	for node in find_children("*", "GeometryInstance3D", true, false):
		var gi := node as GeometryInstance3D
		if gi.material_override:
			mats[gi.material_override] = true
		var mesh: Mesh = null
		if gi is MeshInstance3D:
			mesh = (gi as MeshInstance3D).mesh
			for i in (gi as MeshInstance3D).get_surface_override_material_count():
				var m := (gi as MeshInstance3D).get_surface_override_material(i)
				if m:
					mats[m] = true
		elif gi is MultiMeshInstance3D and (gi as MultiMeshInstance3D).multimesh:
			mesh = (gi as MultiMeshInstance3D).multimesh.mesh
		elif gi is CPUParticles3D:
			mesh = (gi as CPUParticles3D).mesh
		if mesh:
			for i in mesh.get_surface_count():
				var m := mesh.surface_get_material(i)
				if m:
					mats[m] = true
	var holder := Node3D.new()
	holder.name = "ShaderPrewarm"
	_camera.add_child(holder)
	holder.position = Vector3(0, 0, -_camera.near - 2.0)
	var quad := QuadMesh.new()
	quad.size = Vector2(0.02, 0.02)
	var i := 0
	for m in mats:
		var mi := MeshInstance3D.new()
		mi.mesh = quad
		mi.material_override = m
		mi.position = Vector3(float(i % 20) * 0.03, float(i / 20) * 0.03, 0)
		holder.add_child(mi)
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = quad
		mm.instance_count = 1
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.material_override = m
		mmi.position = mi.position + Vector3(0, 0, -0.01)
		holder.add_child(mmi)
		i += 1
	# Несколько кадров — и убираем.
	for _f in 4:
		await get_tree().process_frame
	holder.queue_free()


## У деревянного мостика в start_zone.glb не было коллизии, и игрок проходил сквозь него.
## Строим коллизию по самой модели: настил (по нему можно идти) и перила (не дают упасть).
func _add_bridge_collision() -> void:
	for node in _level.find_children("bridge*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi.mesh and mi.get_child_count() == 0:
			mi.create_trimesh_collision()


## Деревья (модули tree_*) делаем выше: растягиваем по вертикали до сборки в MultiMesh,
## рисованные спрайты берут высоту из того же масштаба (PaintedProps).
func _stretch_trees(root: Node) -> void:
	for node in root.find_children("tree_*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		mi.scale.y *= TREE_HEIGHT


## Места, где сквозь листву падают лучи света (нижний конец луча, мировые координаты).
const SHAFT_SPOTS := [
	Vector3(-7, 0, 3), Vector3(9, 0, -7), Vector3(13, 0, 10), Vector3(-15, 0, -9),
	Vector3(34, 2.5, -17), Vector3(37, 2.5, -13),
]


func _build_atmosphere() -> void:
	var aabb := AABB()
	var first := true
	for root in [_level, _arena]:
		if root == null:
			continue
		for node in root.find_children("*", "MeshInstance3D", true, false):
			var mi := node as MeshInstance3D
			if mi.mesh == null or not mi.is_visible_in_tree() or String(mi.name).ends_with("-convcolonly"):
				continue
			var box := mi.global_transform * mi.get_aabb()
			aabb = box if first else aabb.merge(box)
			first = false
	var sun := get_node_or_null("Sun") as DirectionalLight3D
	var sun_dir := -sun.global_basis.z if sun else Vector3(-0.5, -0.7, -0.5)
	Atmosphere.build(self, aabb, sun_dir, _camera, SHAFT_SPOTS)
	Atmosphere.add_motes(_player)


func _process(_delta: float) -> void:
	if hint:
		if _in_dungeon and _dungeon:
			# в подземелье — подсказки у сундуков, круга возврата и спуска
			hint.text = _dungeon.hint_text()
			hint.visible = not _busy and hint.text != ""
		elif _portal:
			hint.text = PORTAL_HINT
			hint.visible = not _busy \
				and _player.global_position.distance_to(_portal.global_position) < PORTAL_RADIUS
	if _portal and not _in_dungeon and not _busy and not _player.dead:
		var d := _player.global_position - _portal.global_position
		if absf(d.x) < PORTAL_HALF_WIDTH and absf(d.z) < PORTAL_DEPTH and absf(d.y) < 2.5:
			_enter_dungeon()


# ---------------------------------------------------------------- подземелье

func _enter_dungeon() -> void:
	_busy = true
	_player.controls_enabled = false
	await _fade(1.0, 0.45)
	if _dungeon == null:
		_dungeon = DUNGEON.new()
		_dungeon.name = "Dungeon"
		_dungeon.player = _player
		_dungeon.camera = _camera
		var sun := get_node_or_null("Sun") as DirectionalLight3D
		if sun:
			_dungeon.sun_dir = -sun.global_basis.z
		_dungeon.transform = Transform3D(Basis(Vector3.UP, deg_to_rad(DUNGEON_YAW)), DUNGEON_ORIGIN)
		add_child(_dungeon)
		_dungeon.ascend_requested.connect(_leave_dungeon)
		_dungeon.message.connect(_banner)
	_set_hub_visible(false)
	_set_vignette(true)
	_dungeon.visible = true
	_dungeon.process_mode = Node.PROCESS_MODE_INHERIT
	_dungeon.enter()
	_player.teleport(_dungeon.spawn_transform())
	_in_dungeon = true
	await get_tree().create_timer(0.3).timeout
	await _fade(0.0, 0.5)
	_banner(_dungeon.floor_name())
	_player.controls_enabled = true
	_busy = false


func _leave_dungeon(victory: bool) -> void:
	_busy = true
	_player.controls_enabled = false
	await _fade(1.0, 0.5)
	_return_home(_portal_exit_transform() if victory else _spawn_transform())
	await get_tree().create_timer(0.2).timeout
	await _fade(0.0, 0.5)
	_banner("Подземелье пройдено!" if victory else "Героиня вернулась на поверхность")
	_player.controls_enabled = true
	_busy = false


func _on_player_died() -> void:
	if _busy:
		return
	_busy = true
	_player.controls_enabled = false
	_banner("Героиня пала…")
	await get_tree().create_timer(1.2).timeout
	await _fade(1.0, 0.6)
	_return_home(_spawn_transform())
	await get_tree().create_timer(0.3).timeout
	await _fade(0.0, 0.6)
	_player.controls_enabled = true
	_busy = false


func _return_home(xform: Transform3D) -> void:
	if _dungeon:
		_dungeon.reset()
		_dungeon.visible = false
		_dungeon.process_mode = Node.PROCESS_MODE_DISABLED
	_in_dungeon = false
	_set_hub_visible(true)
	_set_vignette(false)
	_player.heal_full()
	_player.teleport(xform)


## Пока героиня в подземелье, стартовый остров не рисуется (и наоборот).
func _set_hub_visible(v: bool) -> void:
	for n in [_level, _arena, get_node_or_null("Atmosphere"), get_node_or_null("TrainingDummy")]:
		if n:
			(n as Node3D).visible = v
	var dummy := get_node_or_null("TrainingDummy")
	if dummy:
		dummy.process_mode = Node.PROCESS_MODE_INHERIT if v else Node.PROCESS_MODE_DISABLED


func _spawn_transform() -> Transform3D:
	var spawn := _level.find_child("PlayerSpawn", true, false) as Node3D
	var p := spawn.global_position + Vector3.UP * 0.5 if spawn else Vector3(0, 2, 9)
	return Transform3D(Basis(), p)


## Перед аркой портала, лицом от неё (к святилищу).
func _portal_exit_transform() -> Transform3D:
	var p := _portal.global_position + Vector3(0, 0, 3.2)
	var hit := get_world_3d().direct_space_state.intersect_ray(
			PhysicsRayQueryParameters3D.create(p + Vector3.UP * 5.0, p + Vector3.DOWN * 10.0))
	if not hit.is_empty():
		p = hit.position
	return Transform3D(Basis(), p + Vector3.UP * 0.3)


# ---------------------------------------------------------------- интерфейс

## Затемнение по краям экрана в подземелье (мрачнее, взгляд — к центру) и тёмный фон вместо сиреневого неба.
func _set_vignette(on: bool) -> void:
	var env_node := get_node_or_null("WorldEnvironment") as WorldEnvironment
	if env_node and env_node.environment:
		if not has_meta("sky_color"):
			set_meta("sky_color", env_node.environment.background_color)
		env_node.environment.background_color = Color(0.02, 0.015, 0.03) if on else get_meta("sky_color")
	if ui == null:
		return
	if _vignette == null:
		_vignette = TextureRect.new()
		_vignette.name = "Vignette"
		_vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_vignette.set_anchors_preset(Control.PRESET_FULL_RECT)
		_vignette.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_vignette.stretch_mode = TextureRect.STRETCH_SCALE
		var g := Gradient.new()
		g.set_color(0, Color(0.02, 0.01, 0.04, 0.0))
		g.add_point(0.55, Color(0.02, 0.01, 0.04, 0.12))
		g.set_color(g.get_point_count() - 1, Color(0.02, 0.01, 0.04, 0.82))
		var tex := GradientTexture2D.new()
		tex.gradient = g
		tex.fill = GradientTexture2D.FILL_RADIAL
		tex.fill_from = Vector2(0.5, 0.5)
		tex.fill_to = Vector2(1.08, 0.5)
		tex.width = 256
		tex.height = 256
		_vignette.texture = tex
		ui.add_child(_vignette)
		ui.move_child(_vignette, 0)
	_vignette.visible = on


func _on_gold_changed(gold: int) -> void:
	var l := ui.get_node_or_null("Gold") as Label if ui else null
	if l:
		l.text = "Золото: %d" % gold
		l.visible = true


func _on_health_changed(hp: float, max_hp: float) -> void:
	var bar := ui.get_node_or_null("HealthBar") if ui else null
	if bar:
		bar.set_health(hp, max_hp)


func _on_player_hurt(_amount: float) -> void:
	var flash := ui.get_node_or_null("HurtFlash") as ColorRect if ui else null
	if flash:
		flash.color.a = 0.18
		flash.create_tween().tween_property(flash, "color:a", 0.0, 0.4)


func _fade(alpha: float, time: float) -> void:
	var fade := ui.get_node_or_null("Fade") as ColorRect if ui else null
	if fade == null:
		return
	var tw := fade.create_tween()
	tw.tween_property(fade, "color:a", alpha, time)
	await tw.finished


func _banner(text: String) -> void:
	var b := ui.get_node_or_null("Banner") as Label if ui else null
	if b == null:
		return
	b.text = text
	b.modulate.a = 0.0
	b.visible = true
	var tw := b.create_tween()
	tw.tween_property(b, "modulate:a", 1.0, 0.3)
	tw.tween_interval(2.0)
	tw.tween_property(b, "modulate:a", 0.0, 0.6)


func _material_for(_mi: MeshInstance3D, surface: int) -> Material:
	return _mi.get_surface_override_material(surface)


func _apply_toon_materials(root: Node) -> void:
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
			elif mat.resource_name == "M_Water":
				# Река рисуется тем же шейдером, что и всё остальное (цвет в вершинах).
				mi.set_surface_override_material(i, _water_material())
			elif mat.resource_name == "M_Sea":
				# Тёмное «море» вокруг острова заменено сиреневой бездной с облаками (Atmosphere).
				mi.visible = false
			elif mat is BaseMaterial3D and (mat as BaseMaterial3D).emission_enabled:
				# Свечение (огонь, портал, кристалл) без тонмаппинга пересвечивалось в белое.
				if not _glow_cache.has(mat):
					var glow := (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
					glow.emission_energy_multiplier = minf(glow.emission_energy_multiplier, GLOW_MAX)
					_glow_cache[mat] = glow
				mi.set_surface_override_material(i, _glow_cache[mat])


func _water_material() -> Material:
	if not _water_cache.has("water"):
		var w := (TOON_MATERIAL as ShaderMaterial).duplicate() as ShaderMaterial
		w.set_shader_parameter("mottle_scale", 0.35)
		w.set_shader_parameter("shadow_tint_stone", Vector3(0.55, 0.55, 0.8))
		_water_cache["water"] = w
	return _water_cache["water"]
