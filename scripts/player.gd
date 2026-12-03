extends CharacterBody3D
## Игрок — демоница (assets/characters/demon/DemonCharacter.glb).
## Ходьба WASD / стрелками относительно поворота камеры, анимации Idle / Walk / Run из .glb,
## материалы модели заменяются на toon-шейдер персонажей (тот же свет, что у локации).

const TOON_CHARACTER := preload("res://shaders/toon_character.gdshader")
## Скорость (м/с), при которой анимация играет с обычной скоростью (шаг ног совпадает с движением).
const WALK_ANIM_SPEED := 1.6
const RUN_ANIM_SPEED := 5.6
## Быстрее этой скорости (м/с) — бег, медленнее — шаг.
const RUN_THRESHOLD := 3.0
const GRIMOIRE := preload("res://scripts/grimoire.gd")
## Кость, в которой гримуар, и его положение относительно неё
## (оси кости руки: y — вдоль пальцев, x — вперёд, z — наружу от ладони).
const GRIMOIRE_BONE := "LeftHand"
var grimoire_offset := Transform3D(Basis(Vector3(1, 0, 0), Vector3(0, 0, 1), Vector3(0, -1, 0)).scaled(Vector3.ONE * 0.75), Vector3(0.05, 0.08, 0.05))
## Пауза между ударами (с).
const ATTACK_COOLDOWN := 0.5

## Страховка от падения: невидимые стены (scenes/map_bounds.tscn) не пускают за край карты,
## но если персонаж всё же оказался ниже FALL_Y, он возвращается на последнюю безопасную точку.
## Самый низкий пол карты — русло реки, около −1 м, поэтому −6 м это уже точно бездна.
const FALL_Y := -6.0
## Безопасной считаем точку, где персонаж стоит на ровной земле (не на крутом склоне у края).
const SAFE_MAX_SLOPE := deg_to_rad(35.0)
## Раз в столько секунд запоминаем точку, всего храним SAFE_HISTORY точек и возвращаем самую старую
## (около секунды назад): так персонаж не окажется снова в шаге от края.
const SAFE_INTERVAL := 0.25
const SAFE_HISTORY := 4

signal fell_off_map

@export var move_speed := 6.0
@export var acceleration := 40.0
@export var turn_speed := 12.0
## Узел, по повороту которого считается «вперёд» (обычно CameraRig).
@export var camera_rig: Node3D
## Выключатель страховки (нужен только проверкам, чтобы видеть падение «как есть»).
@export var respawn_enabled := true

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _anim: AnimationPlayer
var _grimoire: GRIMOIRE
var _attack_cd := 0.0
var _safe_points: Array[Vector3] = []
var _safe_timer := 0.0

@onready var _body: Node3D = $Body


func _ready() -> void:
	_anim = _body.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if _anim:
		# Анимации зациклены (суффикс -loop в .glb), но на всякий случай включаем повтор явно.
		for anim_name in ["Idle", "Walk", "Run"]:
			var a := _find_animation(anim_name)
			if a != "":
				_anim.get_animation(a).loop_mode = Animation.LOOP_LINEAR
	_attach_grimoire()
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
	if respawn_enabled:
		_track_safe_position(delta)

	_attack_cd = maxf(0.0, _attack_cd - delta)
	if Input.is_action_just_pressed("attack") and _attack_cd <= 0.0 and _grimoire:
		_attack_cd = ATTACK_COOLDOWN
		var facing := Vector3(sin(_body.rotation.y), 0.0, cos(_body.rotation.y))
		_grimoire.cast(get_parent(), global_position + facing * 1.4 + Vector3.UP * 0.05, facing)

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


## Запоминает безопасные точки и, если персонаж провалился ниже FALL_Y, возвращает его назад.
func _track_safe_position(delta: float) -> void:
	if is_on_floor() and get_floor_normal().angle_to(Vector3.UP) <= SAFE_MAX_SLOPE:
		_safe_timer -= delta
		if _safe_points.is_empty() or _safe_timer <= 0.0:
			_safe_timer = SAFE_INTERVAL
			_safe_points.append(global_position)
			if _safe_points.size() > SAFE_HISTORY:
				_safe_points.pop_front()
	if global_position.y < FALL_Y and not _safe_points.is_empty():
		global_position = _safe_points[0] + Vector3.UP * 0.1
		velocity = Vector3.ZERO
		_safe_points = [_safe_points[0]]
		_safe_timer = SAFE_INTERVAL
		fell_off_map.emit()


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


## Гримуар в левой руке: BoneAttachment3D следует за костью при любой анимации.
func _attach_grimoire() -> void:
	var skel := _body.find_child("Skeleton3D", true, false) as Skeleton3D
	if skel == null or skel.find_bone(GRIMOIRE_BONE) < 0:
		return
	var holder := BoneAttachment3D.new()
	holder.name = "GrimoireHolder"
	holder.bone_name = GRIMOIRE_BONE
	skel.add_child(holder)
	_grimoire = GRIMOIRE.new()
	_grimoire.name = "Grimoire"
	_grimoire.transform = grimoire_offset
	holder.add_child(_grimoire)
