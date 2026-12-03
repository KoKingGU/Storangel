extends Node3D
## Корневой скрипт стартовой локации (мир внутри SubViewport):
## - ставит игрока в маркер PlayerSpawn из start_zone.glb;
## - заменяет материал M_Stylized на toon-шейдер (цвет из вершин);
## - собирает одинаковые модули в MultiMesh (LevelBatcher) — главная оптимизация для веба;
## - деревья и колонны рисуются 3D-моделями (рисованные спрайты PaintedProps выключены по решению Art);
## - показывает подсказку у портала (маркер RunPortal_Trigger).

const TOON_MATERIAL := preload("res://shaders/toon_material.tres")
const PORTAL_RADIUS := 4.0
## Предельная яркость свечения (огонь, портал): ярче — уходит в белое пятно.
const GLOW_MAX := 1.3
## Во сколько раз деревья выше, чем в модулях start_zone (только по высоте).
const TREE_HEIGHT := 1.12

## Подсказка у портала (лежит в UI вне мира, назначается из сцены).
@export var hint: Label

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
	# (и убрать assets/sprites/* из exclude_filter в export_presets.cfg — сейчас спрайты не попадают в сборку).
	_build_atmosphere()
	_prewarm_shaders()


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
	_notify_page_ready()


## В браузере: сказать странице (web/shell.html), что шейдеры прогреты, — она уберёт экран загрузки.
## Пока шейдеры компилируются, человек видит «Подготовка графики…», а не застывший чёрный экран.
func _notify_page_ready() -> void:
	if OS.has_feature("web"):
		print("[storangel] шейдеры прогреты за %d мс от старта движка" % Time.get_ticks_msec())
		JavaScriptBridge.eval("window.storangelReady && window.storangelReady()", true)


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
	if _portal and hint:
		hint.visible = _player.global_position.distance_to(_portal.global_position) < PORTAL_RADIUS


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
