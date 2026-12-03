extends Node3D
## Испытательная площадка для врагов подземелья — пока подземелья в игре нет.
## Отдельный каменный круг вдали от острова (сама карта не меняется).
## T — перенестись на площадку и обратно. На площадке:
##   1 — стая волков, 2 — оборотень, 3 — оборотень и два волка, 4 — босс Тинозуб, 0 — убрать врагов.
## Если герой погиб на площадке, он встаёт у её края, а текущий бой начинается заново.

const TOON_CHARACTER := preload("res://shaders/toon_character.gdshader")
const TOON_MATERIAL := preload("res://shaders/toon_material.tres")
const ZONE_SHADER := preload("res://shaders/danger_zone.gdshader")
const WOLF := preload("res://scripts/enemies/wolf.gd")
const WEREWOLF := preload("res://scripts/enemies/werewolf.gd")
const BOSS := preload("res://scripts/enemies/boss.gd")
const PROPS := {
	"column_broken": preload("res://assets/start_zone/modules/column_broken.glb"),
	"ruin_pillar": preload("res://assets/start_zone/modules/ruin_pillar.glb"),
	"rock_large": preload("res://assets/start_zone/modules/rock_large.glb"),
	"rock_medium": preload("res://assets/start_zone/modules/rock_medium.glb"),
}

## Центр площадки — далеко к югу от острова, над той же бездной.
const CENTER := Vector3(0.0, 0.0, 125.0)
const RADIUS := 15.0
const ENTRY := Vector3(0.0, 0.3, 10.0)     # куда встаёт герой (от центра)

@export var player: CharacterBody3D
@export var camera_rig: Node3D
## Подсказка с клавишами (UI вне мира, назначается из сцены).
@export var panel: Label

var in_arena := false
var _return_pos := Vector3.ZERO
var _return_respawn := Vector3.ZERO
var _wave := 0
var _enemies: Array[Node] = []

const WAVES := {
	1: "Стая волков",
	2: "Оборотень",
	3: "Оборотень и волки",
	4: "Босс: Тинозуб",
}


func _ready() -> void:
	position = CENTER
	_build_floor()
	_build_walls()
	_build_props()
	_add_prewarm()
	if player:
		player.revived.connect(_on_player_revived)
	if panel:
		panel.visible = false


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	if player == null or not player.controls_enabled:
		return
	match event.physical_keycode:
		KEY_T:
			if in_arena:
				leave()
			else:
				enter()
		KEY_1, KEY_2, KEY_3, KEY_4:
			if in_arena:
				start_wave(int(event.physical_keycode - KEY_0))
		KEY_0:
			if in_arena:
				_clear()
				_wave = 0
				_update_panel()


func enter() -> void:
	if player.is_dead:
		return
	in_arena = true
	_return_pos = player.global_position
	_return_respawn = player.respawn_point
	player.respawn_point = CENTER + ENTRY
	_teleport(CENTER + ENTRY)
	player.heal_full()
	_update_panel()


func leave() -> void:
	in_arena = false
	_clear()
	_wave = 0
	player.respawn_point = _return_respawn
	_teleport(_return_pos)
	_update_panel()


func _teleport(pos: Vector3) -> void:
	player.global_position = pos
	player.velocity = Vector3.ZERO
	player.locked_target = null
	if camera_rig:
		camera_rig.global_position = pos


func start_wave(n: int) -> void:
	_clear()
	_wave = n
	player.heal_full()
	match n:
		1:
			for x in [-3.0, 0.0, 3.0]:
				_spawn(WOLF, Vector3(x, 0.0, -7.0 - absf(x) * 0.5))
		2:
			_spawn(WEREWOLF, Vector3(0, 0, -7))
		3:
			_spawn(WEREWOLF, Vector3(0, 0, -8))
			_spawn(WOLF, Vector3(-4, 0, -6))
			_spawn(WOLF, Vector3(4, 0, -6))
		4:
			_spawn(BOSS, Vector3(0, 0, -8))
	_update_panel()


func _spawn(script: Script, local: Vector3) -> Node:
	var e := CharacterBody3D.new()
	e.set_script(script)
	get_parent().add_child(e)
	e.global_position = CENTER + local + Vector3.UP * 0.05
	e.aggro_range = 60.0   # на площадке враги сразу идут в бой
	var to := (CENTER + ENTRY) - e.global_position
	e.rotation.y = atan2(to.x, to.z)
	_enemies.append(e)
	return e


func _clear() -> void:
	for e in _enemies:
		if is_instance_valid(e):
			e.queue_free()
	_enemies.clear()
	# мальки босса и прочие враги на площадке
	for n in get_tree().get_nodes_in_group("enemies"):
		var e := n as Node3D
		if e and e.global_position.distance_to(CENTER) < RADIUS + 10.0:
			e.queue_free()


func _on_player_revived() -> void:
	if in_arena and _wave > 0:
		start_wave(_wave)


func _update_panel() -> void:
	if panel == null:
		return
	panel.visible = in_arena
	var cur: String = ("Сейчас: " + WAVES[_wave] + "\n") if _wave > 0 else ""
	panel.text = "Испытательная площадка\n" + cur + \
		"1 — стая волков   2 — оборотень   3 — оборотень и волки   4 — босс Тинозуб\n" + \
		"0 — убрать врагов   T — вернуться на поляну"


# ------------------------------------------------------------------ постройка площадки
func _toon(c: Color) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = TOON_CHARACTER
	m.set_shader_parameter("albedo", c)
	return m


func _build_floor() -> void:
	var body := StaticBody3D.new()
	body.name = "Floor"
	add_child(body)
	var cyl := CylinderMesh.new()
	cyl.top_radius = RADIUS + 0.6
	cyl.bottom_radius = RADIUS - 1.5
	cyl.height = 2.0
	cyl.radial_segments = 48
	var mi := MeshInstance3D.new()
	mi.mesh = cyl
	mi.position.y = -1.0
	mi.material_override = _toon(Color(0.5, 0.46, 0.56))
	body.add_child(mi)
	# узор: внутренний круг и кольцо плит
	var rings := [[RADIUS - 2.0, Color(0.44, 0.4, 0.5)], [9.0, Color(0.52, 0.48, 0.58)], [4.0, Color(0.42, 0.38, 0.5)]]
	for k in rings.size():
		var c2 := CylinderMesh.new()
		c2.top_radius = float(rings[k][0])
		c2.bottom_radius = float(rings[k][0])
		c2.height = 0.02
		c2.radial_segments = 48
		var m2 := MeshInstance3D.new()
		m2.mesh = c2
		m2.position.y = 0.005 + 0.012 * k   # каждое следующее кольцо чуть выше — без мерцания
		m2.material_override = _toon(rings[k][1])
		m2.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		body.add_child(m2)
	var shape := CollisionShape3D.new()
	var cs := CylinderShape3D.new()
	cs.radius = RADIUS + 0.6
	cs.height = 2.0
	shape.shape = cs
	shape.position.y = -1.0
	body.add_child(shape)


func _build_walls() -> void:
	# невидимая стена по краю, как на острове (герой и враги не падают)
	var body := StaticBody3D.new()
	body.name = "Walls"
	add_child(body)
	var n := 32
	for i in n:
		var a := TAU * i / n
		var shape := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = Vector3(TAU * (RADIUS + 0.6) / n + 0.4, 4.0, 0.6)
		shape.shape = box
		shape.position = Vector3(sin(a), 0.0, cos(a)) * (RADIUS + 0.3) + Vector3.UP * 2.0
		shape.rotation.y = a
		body.add_child(shape)


func _build_props() -> void:
	var spots := [
		["column_broken", 0.35, 1.0], ["ruin_pillar", 1.1, 1.0], ["rock_large", 1.75, 0.9],
		["column_broken", 2.4, 1.1], ["ruin_pillar", 3.5, 1.0], ["rock_medium", 4.1, 1.0],
		["column_broken", 4.8, 0.95], ["ruin_pillar", 5.5, 1.05], ["rock_large", 5.95, 0.8],
	]
	for s in spots:
		var a := float(s[1])
		var node: Node3D = (PROPS[s[0]] as PackedScene).instantiate()
		node.position = Vector3(sin(a), 0.0, cos(a)) * (RADIUS - 0.4)
		node.rotation.y = a + PI
		node.scale = Vector3.ONE * float(s[2])
		add_child(node)
		for mi in node.find_children("*", "MeshInstance3D", true, false):
			var m := mi as MeshInstance3D
			for i in m.mesh.get_surface_count():
				var mat := m.mesh.surface_get_material(i)
				if mat and mat.resource_name == "M_Stylized":
					m.set_surface_override_material(i, TOON_MATERIAL)


## Материалы областей атак — в сцену заранее, чтобы main.gd скомпилировал их шейдеры при загрузке
## (иначе в браузере первая атака босса на миг «замирает»).
func _add_prewarm() -> void:
	var holder := Node3D.new()
	holder.name = "ZonePrewarm"
	holder.visible = false
	add_child(holder)
	var quad := QuadMesh.new()
	quad.size = Vector2(0.01, 0.01)
	for mode in [0, 1]:
		var m := ShaderMaterial.new()
		m.shader = ZONE_SHADER
		m.set_shader_parameter("mode", mode)
		var mi := MeshInstance3D.new()
		mi.mesh = quad
		mi.material_override = m
		holder.add_child(mi)
