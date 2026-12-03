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
## Где парит гримуар относительно героини (её +X — левая сторона, +Z — вперёд).
const GRIMOIRE_ANCHOR := Vector3(0.85, 1.3, 0.15)
## Комбо из трёх ударов (J / ЛКМ подряд):
##   1 — шар одной рукой (случайно левой или правой), 2 — шар другой рукой,
##   3 — добивание обеими руками: веер из трёх шаров, центральный большой и бьёт сильнее.
## COMBO_BUSY — сколько длится удар (с), раньше следующий не начнётся; нажатие в это время
## запоминается и выполняется сразу после. COMBO_WINDOW — сколько ждём следующего нажатия
## после удара, иначе комбо начинается сначала. После добивания — пауза FINISHER_RECOVERY.
const COMBO_BUSY := [0.0, 0.36, 0.36, 0.5]
const COMBO_WINDOW := 0.6
const FINISHER_RECOVERY := 0.35
const CAST_GESTURE := preload("res://scripts/cast_gesture.gd")
## Момент жеста «Cast», когда руки выброшены вперёд и вылетает шар (кадр 9 из 17 при 30 fps).
const CAST_RELEASE := 0.27
## Захват цели (Tab / ПКМ): ищем цели группы "targetable" ближе LOCK_RANGE,
## захват слетает, если цель дальше LOCK_BREAK.
const LOCK_RANGE := 16.0
const LOCK_BREAK := 20.0
const TARGET_MARKER := preload("res://shaders/target_marker.gdshader")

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
## Здоровье героини (враги подземелья бьют через take_damage).
signal health_changed(hp: float, max_hp: float)
signal hurt(amount: float)
signal died

@export var move_speed := 6.0
@export var acceleration := 40.0
@export var turn_speed := 12.0
## Узел, по повороту которого считается «вперёд» (обычно CameraRig).
@export var camera_rig: Node3D
## Выключатель страховки (нужен только проверкам, чтобы видеть падение «как есть»).
@export var respawn_enabled := true
@export var max_hp := 100.0
## Неуязвимость после удара (с), героиня мигает.
const HURT_IFRAMES := 0.9

var hp := 100.0
var dead := false
## Выключается на время переходов (портал, гибель): героиня стоит и не атакует.
var controls_enabled := true
var _iframes := 0.0
var _hurt_flash := 0.0
var _toon_mats: Array[ShaderMaterial] = []

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _anim: AnimationPlayer
var _grimoire: GRIMOIRE
var _combo_step := 0        # последний выполненный удар комбо (0 — ещё не было)
var _combo_left := 0.0      # сколько ещё можно продолжить комбо (с)
var _busy := 0.0            # сколько ещё длится текущий удар (с)
var _queued := false        # нажали во время удара — выполнить следующий сразу после
var _last_side := "Left"
var _gesture: CAST_GESTURE
## Захваченная цель (null — нет захвата).
var locked_target: Node3D
var _marker: MeshInstance3D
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
	_apply_toon(_body)
	_attach_grimoire()
	_setup_gesture()
	_make_marker()
	hp = max_hp
	# слои: 1 — мир, 2 — невидимые стены подземелья, 3 — враги (не проходим сквозь них)
	collision_mask = 1 | 2 | 4
	_play("Idle", 1.0)


func _physics_process(delta: float) -> void:
	var can_act := controls_enabled and not dead
	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back") if can_act else Vector2.ZERO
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

	if can_act and Input.is_action_just_pressed("lock_target"):
		_toggle_lock()
	_update_lock()

	if can_act:
		_update_combo(delta)
	_iframes = maxf(0.0, _iframes - delta)

	if locked_target:
		# С захватом всегда смотрим на цель (идём боком / спиной вперёд)
		var to := locked_target.global_position - global_position
		_body.rotation.y = lerp_angle(_body.rotation.y, atan2(to.x, to.z), clamp(turn_speed * delta, 0.0, 1.0))
	elif dir.length_squared() > 0.001:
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
			_toon_mats.append(mat)
			if src is BaseMaterial3D:
				mat.set_shader_parameter("albedo", (src as BaseMaterial3D).albedo_color)
			mi.set_surface_override_material(i, mat)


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
	_apply_toon(_grimoire)



## Комбо: приём нажатий, очередь и окно продолжения.
func _update_combo(delta: float) -> void:
	_busy = maxf(0.0, _busy - delta)
	_combo_left = maxf(0.0, _combo_left - delta)
	if _grimoire == null:
		return
	if Input.is_action_just_pressed("attack"):
		if _busy > 0.0:
			_queued = true
		else:
			_attack()
	elif _queued and _busy <= 0.0:
		_queued = false
		_attack()


func _attack() -> void:
	var step := 1
	if _combo_left > 0.0 and _combo_step < 3:
		step = _combo_step + 1
	_combo_step = step
	_busy = COMBO_BUSY[step]
	_combo_left = _busy + COMBO_WINDOW
	var side: String
	match step:
		1: side = "Left" if randf() < 0.5 else "Right"
		2: side = "Right" if _last_side == "Left" else "Left"
		_: side = "Both"
	_last_side = side
	if step == 3:
		_busy += FINISHER_RECOVERY
		_combo_left = 0.0
		_queued = false
	if _gesture:
		_gesture.play(side)
		get_tree().create_timer(CAST_RELEASE).timeout.connect(_release_cast.bind(step == 3))
	else:
		_release_cast(step == 3)


## Выстрел в момент, когда руки выброшены вперёд (направление берём на этот момент).
func _release_cast(finisher := false) -> void:
	if _grimoire == null:
		return
	var facing := Vector3(sin(_body.rotation.y), 0.0, cos(_body.rotation.y))
	var ignore: Array[RID] = [get_rid()]
	var t: Node3D = locked_target if locked_target and is_instance_valid(locked_target) else null
	if t:
		var to := t.global_position - global_position
		facing = Vector3(to.x, 0.0, to.z).normalized()
	_grimoire.cast(get_parent(), facing, ignore, t, finisher)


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


## Tab / ПКМ: без захвата — берём ближайшую цель (предпочитая ту, что перед героиней),
## с захватом — переключаемся на следующую, а если других нет — снимаем захват.
func _toggle_lock() -> void:
	var facing := Vector3(sin(_body.rotation.y), 0.0, cos(_body.rotation.y))
	var best: Node3D = null
	var best_score := INF
	for n in get_tree().get_nodes_in_group("targetable"):
		var c := n as Node3D
		if c == null or c == locked_target or not c.is_visible_in_tree():
			continue
		var to := c.global_position - global_position
		to.y = 0.0
		var d := to.length()
		if d > LOCK_RANGE:
			continue
		# Цели за спиной считаем вдвое дальше
		var score := d * (1.0 + 0.5 * (1.0 - facing.dot(to / maxf(d, 0.001))))
		if score < best_score:
			best_score = score
			best = c
	locked_target = best


func _update_lock() -> void:
	if locked_target and (not is_instance_valid(locked_target) or not locked_target.is_inside_tree() \
			or not locked_target.is_in_group("targetable")):
		# цель погибла — сразу берём следующую ближайшую (если есть)
		locked_target = null
		_toggle_lock()
	if locked_target and locked_target.global_position.distance_to(global_position) > LOCK_BREAK:
		locked_target = null
	_marker.visible = locked_target != null
	if locked_target:
		_marker.global_position = locked_target.global_position + Vector3.UP * 0.17


## Метка захвата — кольцо на земле под целью (shaders/target_marker.gdshader).
func _make_marker() -> void:
	_marker = MeshInstance3D.new()
	_marker.name = "TargetMarker"
	var quad := PlaneMesh.new()
	quad.size = Vector2(1.6, 1.6)
	_marker.mesh = quad
	var m := ShaderMaterial.new()
	m.shader = TARGET_MARKER
	m.render_priority = 5
	_marker.material_override = m
	_marker.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_marker.top_level = true
	_marker.visible = false
	add_child(_marker)


func _process(delta: float) -> void:
	# мигание после удара и красная вспышка
	if _iframes > 0.0 and not dead:
		_body.visible = fmod(_iframes, 0.14) > 0.05
	elif not _body.visible:
		_body.visible = true
	if _hurt_flash > 0.0:
		_hurt_flash = maxf(0.0, _hurt_flash - delta * 4.0)
		for m in _toon_mats:
			m.set_shader_parameter("tint", Color(1.0, 1.0 - _hurt_flash * 0.65, 1.0 - _hurt_flash * 0.6))


## Удар врага: урон, отбрасывание от from_pos, короткая неуязвимость.
func take_damage(amount: float, from_pos: Vector3) -> void:
	if dead or _iframes > 0.0 or not controls_enabled:
		return
	hp = maxf(0.0, hp - amount)
	_iframes = HURT_IFRAMES
	_hurt_flash = 1.0
	var away := global_position - from_pos
	away.y = 0.0
	if away.length() > 0.01:
		velocity += away.normalized() * 7.0
	if camera_rig and camera_rig.has_method("shake"):
		camera_rig.shake(0.15)
	hurt.emit(amount)
	health_changed.emit(hp, max_hp)
	if hp <= 0.0:
		dead = true
		locked_target = null
		died.emit()


func heal_full() -> void:
	hp = max_hp
	dead = false
	_iframes = 0.0
	health_changed.emit(hp, max_hp)


## Мгновенно переставить героиню (портал, возвращение домой).
func teleport(xform: Transform3D) -> void:
	global_position = xform.origin
	velocity = Vector3.ZERO
	_body.rotation.y = xform.basis.get_euler().y
	_safe_points.clear()
	_safe_timer = 0.0
	locked_target = null
	_queued = false
	_busy = 0.0
	_combo_left = 0.0
	if camera_rig:
		camera_rig.global_position = global_position
