extends CharacterBody3D
## Игрок — один из персонажей Characters.LIST (демоница или рыцарь), выбирается в меню (character_select.gd).
## Ходьба WASD / стрелками относительно поворота камеры, анимации Idle / Walk / Run из .glb,
## материалы модели заменяются на toon-шейдер персонажей (тот же свет, что у локации).
## Скорость (м/с), при которой анимация играет с обычной скоростью (шаг ног совпадает с движением).
const WALK_ANIM_SPEED := 1.6
const RUN_ANIM_SPEED := 5.6
## Быстрее этой скорости (м/с) — бег, медленнее — шаг.
const RUN_THRESHOLD := 3.0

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
## Пока открыто меню выбора персонажа, игрок стоит на месте.
var controls_enabled := true
## Индекс текущего персонажа в Characters.LIST (-1 — модель из сцены, ещё не заменялась).
var character_index := -1

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _anim: AnimationPlayer
var _safe_points: Array[Vector3] = []
var _safe_timer := 0.0

@onready var _body: Node3D = $Body


func _ready() -> void:
	_anim = Characters.find_anim_player(_body)
	if _anim:
		for anim_name in ["Idle", "Walk", "Run"]:
			var a := _find_animation(anim_name)
			if a != "":
				_anim.get_animation(a).loop_mode = Animation.LOOP_LINEAR
	Characters.apply_toon(_body)
	_play("Idle", 1.0)


## Меняет модель игрока на персонажа из Characters.LIST (поворот и анимация сохраняются).
func set_character(index: int) -> void:
	if index == character_index:
		return
	character_index = index
	for child in _body.get_children():
		_body.remove_child(child)
		child.queue_free()
	var model := Characters.instantiate(index)
	_body.add_child(model)
	_anim = Characters.find_anim_player(model)
	_play("Idle", 1.0)


func _physics_process(delta: float) -> void:
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	if not controls_enabled:
		input = Vector2.ZERO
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
	return Characters.anim_name(_anim, anim_name)


func _play(anim_name: String, speed_scale: float) -> void:
	var a := _find_animation(anim_name)
	if a == "":
		return
	if _anim.current_animation != a:
		_anim.play(a, 0.15)
	_anim.speed_scale = speed_scale

