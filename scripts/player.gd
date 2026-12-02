extends CharacterBody3D
## Игрок — демоница (assets/characters/demon/DemonCharacter.glb).
## Ходьба WASD / стрелками относительно поворота камеры, анимации Idle / Walk / Run из .glb,
## материалы модели заменяются на toon-шейдер персонажей (тот же свет, что у локации).

const TOON_CHARACTER := preload("res://shaders/toon_character.gdshader")
## Скорость (м/с), при которой анимация играет с обычной скоростью (шаг ног совпадает с движением).
const WALK_ANIM_SPEED := 1.6
const RUN_ANIM_SPEED := 6.5
## Быстрее этой скорости (м/с) — бег, медленнее — шаг.
const RUN_THRESHOLD := 3.0

@export var move_speed := 6.0
@export var acceleration := 40.0
@export var turn_speed := 12.0
## Узел, по повороту которого считается «вперёд» (обычно CameraRig).
@export var camera_rig: Node3D

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _anim: AnimationPlayer

@onready var _body: Node3D = $Body


func _ready() -> void:
	_anim = _body.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if _anim:
		# Анимации зациклены (суффикс -loop в .glb), но на всякий случай включаем повтор явно.
		for anim_name in ["Idle", "Walk", "Run"]:
			var a := _find_animation(anim_name)
			if a != "":
				_anim.get_animation(a).loop_mode = Animation.LOOP_LINEAR
	_apply_toon(_body)
	_play("Idle", 1.0)


func _physics_process(delta: float) -> void:
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var dir := Vector3(input.x, 0.0, input.y)
	if camera_rig:
		dir = dir.rotated(Vector3.UP, camera_rig.global_rotation.y)
	dir = dir.normalized() * min(input.length(), 1.0)

	var target := dir * move_speed
	velocity.x = move_toward(velocity.x, target.x, acceleration * delta)
	velocity.z = move_toward(velocity.z, target.z, acceleration * delta)
	if is_on_floor():
		velocity.y = -0.1
	else:
		velocity.y -= _gravity * delta

	move_and_slide()

	if dir.length_squared() > 0.001:
		var target_yaw := atan2(dir.x, dir.z)
		_body.rotation.y = lerp_angle(_body.rotation.y, target_yaw, clamp(turn_speed * delta, 0.0, 1.0))

	var speed := Vector2(velocity.x, velocity.z).length()
	if speed >= RUN_THRESHOLD and _find_animation("Run") != "":
		_play("Run", clampf(speed / RUN_ANIM_SPEED, 0.7, 1.6))
	elif speed > 0.3:
		_play("Walk", clampf(speed / WALK_ANIM_SPEED, 0.6, 2.0))
	else:
		_play("Idle", 1.0)


## Имя анимации в AnimationPlayer: Godot убирает суффикс -loop при импорте, но поддерживаем оба варианта.
func _find_animation(anim_name: String) -> String:
	if _anim == null:
		return ""
	if _anim.has_animation(anim_name):
		return anim_name
	if _anim.has_animation(anim_name + "-loop"):
		return anim_name + "-loop"
	return ""


func _play(anim_name: String, speed_scale: float) -> void:
	var a := _find_animation(anim_name)
	if a == "":
		return
	if _anim.current_animation != a:
		_anim.play(a, 0.15)
	_anim.speed_scale = speed_scale


## Материалы модели (StandardMaterial3D из .glb) -> toon-шейдер с тем же цветом.
func _apply_toon(root: Node) -> void:
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi.mesh == null:
			continue
		for i in mi.mesh.get_surface_count():
			var src := mi.get_active_material(i)
			var mat := ShaderMaterial.new()
			mat.shader = TOON_CHARACTER
			if src is BaseMaterial3D:
				mat.set_shader_parameter("albedo", (src as BaseMaterial3D).albedo_color)
			mi.set_surface_override_material(i, mat)
