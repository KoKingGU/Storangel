extends Node3D
## Корневой скрипт стартовой локации (мир внутри SubViewport):
## - ставит игрока в маркер PlayerSpawn из start_zone.glb;
## - заменяет материал M_Stylized на toon-шейдер (цвет из вершин);
## - собирает одинаковые модули в MultiMesh (LevelBatcher) — главная оптимизация для веба;
## - строит рисованные спрайты для колонн и деревьев (PaintedProps), их можно выключить;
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
var _painted: Node3D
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
	LevelBatcher.batch(_level, _material_for)
	# Камера должна стоять на месте, чтобы спрайты повернулись к ней: ставим rig на игрока сразу.
	$CameraRig.global_position = _player.global_position
	_painted = PaintedProps.build(_level, _camera)
	_build_atmosphere()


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


func set_painted(enabled: bool) -> void:
	if _painted:
		PaintedProps.set_enabled(_level, _painted, enabled)


func is_painted() -> bool:
	return _painted != null and _painted.visible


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
