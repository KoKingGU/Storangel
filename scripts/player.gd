extends CharacterBody3D
## Игрок — один из персонажей Characters.LIST (демоница или рыцарь), выбирается в меню (character_select.gd).
## Ходьба WASD / стрелками относительно поворота камеры, анимации Idle / Walk / Run из .glb,
## материалы модели заменяются на toon-шейдер персонажей (тот же свет, что у локации).
## Удар (J / ЛКМ): у демоницы ("weapon": "grimoire") — огненный шар из гримуара,
## у рыцаря ("weapon": "sword") — комбо из двух ударов мечом (анимации Attack1 / Attack2 из .glb).

## Скорость (м/с), при которой анимация играет с обычной скоростью (шаг ног совпадает с движением).
const WALK_ANIM_SPEED := 1.6
const RUN_ANIM_SPEED := 5.6
## Быстрее этой скорости (м/с) — бег, медленнее — шаг.
const RUN_THRESHOLD := 3.0
const GRIMOIRE := preload("res://scripts/grimoire.gd")
## Где парит гримуар относительно героини (её +X — левая сторона, +Z — вперёд).
const GRIMOIRE_ANCHOR := Vector3(0.85, 1.3, 0.15)
## Пауза между ударами (с).
const ATTACK_COOLDOWN := 0.55
const CAST_GESTURE := preload("res://scripts/cast_gesture.gd")
## Момент жеста «Cast», когда руки выброшены вперёд и вылетает шар (кадр 9 из 17 при 30 fps).
const CAST_RELEASE := 0.27
## Комбо мечом (как в видео-референсе): 1 — рывок с горизонтальным взмахом, 2 — присед и удар снизу вверх,
## 3 — добивающий: прыжок вперёд и удар сверху вниз в землю двумя руками (с волной по земле).
## slash — момент появления следа (с), sweep — сколько длится взмах, combo — с какого момента
## можно перейти ко второму удару, lunge — [начало, конец, скорость м/с] рывка вперёд.
## Дуга следа: arc = [от°, до°, внутр. радиус, внеш. радиус], center — центр дуги у героя (+Z — вперёд),
## vertical — дуга в вертикальной плоскости, shock — время удара о землю (волна), -1 — нет.
const SWORD_COMBO := [
	{"anim": "Attack1", "slash": 0.16, "sweep": 0.2, "combo": 0.38, "lunge": [0.12, 0.38, 5.0],
		"arc": [-115.0, 95.0, 0.5, 2.0], "center": Vector3(0.0, 1.1, 0.3), "vertical": false, "shock": -1.0},
	{"anim": "Attack2", "slash": 0.24, "sweep": 0.2, "combo": 0.44, "lunge": [0.2, 0.4, 2.0],
		"arc": [-75.0, 150.0, 0.5, 1.95], "center": Vector3(-0.15, 0.95, 0.15), "vertical": true, "shock": -1.0},
	{"anim": "Attack3", "slash": 0.18, "sweep": 0.15, "combo": 9.0, "lunge": [0.1, 0.33, 4.5],
		"arc": [125.0, -60.0, 0.5, 1.95], "center": Vector3(-0.05, 0.9, 0.35), "vertical": true, "shock": 0.33},
]
## Сколько секунд после конца удара ещё можно продолжить комбо.
const COMBO_GRACE := 0.25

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
## Пока открыто меню выбора персонажа, игрок стоит на месте и не бьёт.
var controls_enabled := true
## Индекс текущего персонажа в Characters.LIST (-1 — модель из сцены, ещё не заменялась).
var character_index := -1

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _anim: AnimationPlayer
var _grimoire: GRIMOIRE
var _attack_cd := 0.0
var _gesture: CAST_GESTURE
## Оружие текущего персонажа: "grimoire" или "sword".
var _weapon := "grimoire"
## Удар мечом: номер в SWORD_COMBO (-1 — не бьёт), время с начала удара, нажат ли следующий удар.
var _swing := -1
var _swing_t := 0.0
var _swing_len := 0.0
var _swing_slashed := false
var _swing_shocked := false
var _swing_next := false
var _since_swing := 99.0
var _last_swing := -1
var _safe_points: Array[Vector3] = []
var _safe_timer := 0.0

@onready var _body: Node3D = $Body


func _ready() -> void:
	_anim = Characters.find_anim_player(_body)
	if _anim:
		# Анимации зациклены (суффикс -loop в .glb), но на всякий случай включаем повтор явно.
		for anim_name in ["Idle", "Walk", "Run"]:
			var a := _find_animation(anim_name)
			if a != "":
				_anim.get_animation(a).loop_mode = Animation.LOOP_LINEAR
	Characters.apply_toon(_body)
	_attach_grimoire()
	_setup_gesture()
	add_child(SwordSlash.make_prewarm_holder())
	_play("Idle", 1.0)


## Меняет модель игрока на персонажа из Characters.LIST (поворот сохраняется).
func set_character(index: int) -> void:
	if index == character_index:
		return
	character_index = index
	if _grimoire:
		_grimoire.queue_free()
		_grimoire = null
	_gesture = null  # жест — дочерний узел скелета, удалится вместе с моделью
	for child in _body.get_children():
		_body.remove_child(child)
		child.queue_free()
	var model := Characters.instantiate(index)
	_body.add_child(model)
	_anim = Characters.find_anim_player(model)
	_swing = -1
	_weapon = str(Characters.LIST[index].get("weapon", ""))
	if _weapon == "grimoire":
		_attach_grimoire()
		_setup_gesture()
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
	if _swing >= 0:
		target = _swing_velocity()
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
	var attack_pressed := controls_enabled and Input.is_action_just_pressed("attack")
	if _weapon == "sword":
		_update_sword(delta, attack_pressed, dir)
		if _swing >= 0:
			return
	elif attack_pressed and _attack_cd <= 0.0 and _grimoire:
		_attack_cd = ATTACK_COOLDOWN
		if _gesture:
			_gesture.play()
			get_tree().create_timer(CAST_RELEASE).timeout.connect(_release_cast)
		else:
			_release_cast()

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


## Комбо мечом: первый удар по нажатию, второй — если нажать ещё раз во время первого.
func _update_sword(delta: float, pressed: bool, dir: Vector3) -> void:
	_since_swing += delta
	if _swing < 0:
		if pressed:
			# Сразу после первого удара второе нажатие продолжает комбо, иначе — снова первый удар.
			# (третий удар начинается с меча над головой, поэтому только из второго — во время него)
			_start_swing(1 if _since_swing < COMBO_GRACE and _last_swing == 0 else 0, dir)
		return
	_swing_t += delta
	var s: Dictionary = SWORD_COMBO[_swing]
	if pressed and _swing + 1 < SWORD_COMBO.size():
		_swing_next = true
	if not _swing_slashed and _swing_t >= float(s.slash):
		_swing_slashed = true
		_spawn_slash(s)
	if not _swing_shocked and float(s.shock) >= 0.0 and _swing_t >= float(s.shock):
		_swing_shocked = true
		_spawn_shockwave()
	if _swing_next and _swing_t >= float(s.combo):
		_start_swing(_swing + 1, dir)
	elif _swing_t >= _swing_len:
		_last_swing = _swing
		_swing = -1
		_since_swing = 0.0


func _start_swing(i: int, dir: Vector3) -> void:
	var s: Dictionary = SWORD_COMBO[i]
	var a := _find_animation(str(s.anim))
	if a == "":
		return
	# Если зажато направление — бьём туда (поворот сразу, как в Hades).
	if dir.length_squared() > 0.001:
		_body.rotation.y = atan2(dir.x, dir.z)
	_swing = i
	_swing_t = 0.0
	_swing_slashed = false
	_swing_shocked = false
	_swing_next = false
	_swing_len = _anim.get_animation(a).length
	_anim.speed_scale = 1.0
	_anim.play(a, 0.06)
	_anim.seek(0.0, true)


## Рывок вперёд в момент удара.
func _swing_velocity() -> Vector3:
	var lunge: Array = SWORD_COMBO[_swing].lunge
	if _swing_t >= float(lunge[0]) and _swing_t <= float(lunge[1]):
		return Vector3(sin(_body.rotation.y), 0.0, cos(_body.rotation.y)) * float(lunge[2])
	return Vector3.ZERO


func _spawn_slash(s: Dictionary) -> void:
	var arc: Array = s.arc
	var xf := _body.global_transform.orthonormalized()
	xf.origin = _body.global_transform * Vector3(s.center)
	if s.vertical:
		# Плоскость дуги — вертикальная, вдоль взгляда: локальная +X дуги смотрит вверх.
		xf.basis = xf.basis * Basis(Vector3.BACK, PI / 2.0)
	SwordSlash.spawn(get_parent(), xf, arc[0], arc[1], arc[2], arc[3], float(s.sweep))


## Волна по земле от удара сверху: плоское синее кольцо быстро расходится и гаснет, искры.
func _spawn_shockwave() -> void:
	var xf := _body.global_transform.orthonormalized()
	xf.origin = _body.global_transform * Vector3(0.0, 0.0, 1.35)
	xf.origin.y = global_position.y + 0.08
	var ring := SwordSlash.spawn(get_parent(), xf, -180.0, 180.0, 0.55, 1.0, 0.05, 0.0)
	ring.scale = Vector3.ONE * 0.4
	ring.create_tween().tween_property(ring, "scale", Vector3.ONE * 1.8, 0.35) \
		.set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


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


## Гримуар парит у левого плеча и догоняет точку-якорь с лёгкой задержкой (сам в мире, top_level).
func _attach_grimoire() -> void:
	var anchor := Node3D.new()
	anchor.name = "GrimoireAnchor"
	anchor.position = GRIMOIRE_ANCHOR
	_body.add_child(anchor)
	_grimoire = GRIMOIRE.new()
	_grimoire.name = "Grimoire"
	_grimoire.anchor = anchor
	add_child(_grimoire)
	Characters.apply_toon(_grimoire)



## Выстрел в момент, когда руки выброшены вперёд (направление берём на этот момент).
func _release_cast() -> void:
	if _grimoire == null:
		return
	var facing := Vector3(sin(_body.rotation.y), 0.0, cos(_body.rotation.y))
	var ignore: Array[RID] = [get_rid()]
	_grimoire.cast(get_parent(), facing, ignore)


## Жест рук при ударе — модификатор скелета поверх Idle / Walk / Run (scripts/cast_gesture.gd).
func _setup_gesture() -> void:
	var skel := _body.find_child("Skeleton3D", true, false) as Skeleton3D
	if skel == null or _anim == null:
		return
	_gesture = CAST_GESTURE.new()
	_gesture.name = "CastGesture"
	skel.add_child(_gesture)
	if not _gesture.setup(_anim):
		_gesture.queue_free()
		_gesture = null
