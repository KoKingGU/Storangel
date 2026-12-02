extends Node3D
## Корневой скрипт стартовой локации (мир внутри SubViewport):
## - ставит игрока в маркер PlayerSpawn из start_zone.glb;
## - заменяет материал M_Stylized на toon-шейдер (цвет из вершин);
## - собирает одинаковые модули в MultiMesh (LevelBatcher) — главная оптимизация для веба;
## - строит рисованные спрайты для колонн и деревьев (PaintedProps), их можно выключить;
## - показывает подсказку у портала (маркер RunPortal_Trigger).

const TOON_MATERIAL := preload("res://shaders/toon_material.tres")
const PORTAL_RADIUS := 4.0

## Подсказка у портала (лежит в UI вне мира, назначается из сцены).
@export var hint: Label

@onready var _level: Node3D = $StartZone
@onready var _player: CharacterBody3D = $Player
@onready var _camera: Camera3D = $CameraRig/Camera3D

var _portal: Node3D
var _painted: Node3D
var _painted_wanted := true   # игрок хочет спрайты (клавиша P)
var _default_view := true     # камера в стандартном ракурсе — только тогда спрайты выглядят верно
var _water_cache := {}


func _ready() -> void:
	var spawn := _level.find_child("PlayerSpawn", true, false) as Node3D
	if spawn:
		_player.global_position = spawn.global_position + Vector3.UP * 0.5
	_portal = _level.find_child("RunPortal_Trigger", true, false) as Node3D

	_apply_toon_materials(_level)
	LevelBatcher.batch(_level, _material_for)
	# Камера должна стоять на месте, чтобы спрайты повернулись к ней: ставим rig на игрока сразу.
	$CameraRig.global_position = _player.global_position
	_painted = PaintedProps.build(_level, _camera)
	$CameraRig.view_changed.connect(_on_view_changed)


func _process(_delta: float) -> void:
	if _portal and hint:
		hint.visible = _player.global_position.distance_to(_portal.global_position) < PORTAL_RADIUS


func set_painted(enabled: bool) -> void:
	_painted_wanted = enabled
	_update_painted()


func is_painted() -> bool:
	return _painted_wanted


func is_painted_visible() -> bool:
	return _painted != null and _painted.visible


func _on_view_changed(is_default: bool) -> void:
	_default_view = is_default
	_update_painted()


func _update_painted() -> void:
	if _painted:
		PaintedProps.set_enabled(_level, _painted, _painted_wanted and _default_view)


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
			elif mat.resource_name == "M_Water" and mat is BaseMaterial3D:
				# Цвет реки хранится в вершинах — включаем его в материале воды.
				if not _water_cache.has(mat):
					var water := (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
					water.vertex_color_use_as_albedo = true
					_water_cache[mat] = water
				mi.set_surface_override_material(i, _water_cache[mat])
