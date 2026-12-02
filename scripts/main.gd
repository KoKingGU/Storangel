extends Node3D
## Корневой скрипт стартовой локации:
## - ставит игрока в маркер PlayerSpawn из start_zone.glb;
## - заменяет материал M_Stylized на toon-шейдер (цвет из вершин);
## - показывает подсказку у портала (маркер RunPortal_Trigger).

const TOON_MATERIAL := preload("res://shaders/toon_material.tres")
const PORTAL_RADIUS := 4.0

@onready var _level: Node3D = $StartZone
@onready var _player: CharacterBody3D = $Player
@onready var _hint: Label = $UI/Hint

var _portal: Node3D


func _ready() -> void:
	_apply_toon_materials(_level)

	var spawn := _level.find_child("PlayerSpawn", true, false) as Node3D
	if spawn:
		_player.global_position = spawn.global_position + Vector3.UP * 0.5
	_portal = _level.find_child("RunPortal_Trigger", true, false) as Node3D


func _process(_delta: float) -> void:
	if _portal:
		var near := _player.global_position.distance_to(_portal.global_position) < PORTAL_RADIUS
		_hint.visible = near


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
				var water := (mat as BaseMaterial3D).duplicate() as BaseMaterial3D
				water.vertex_color_use_as_albedo = true
				mi.set_surface_override_material(i, water)
