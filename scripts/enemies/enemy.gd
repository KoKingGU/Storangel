class_name Enemy
extends CharacterBody3D
## Общая основа врагов подземелья (волк, оборотень, босс, мальки).
## - модель из .glb (assets/enemies/*), toon-материалы как у героев, анимации из Blender;
## - здоровье, полоска над головой, цифры урона, вспышка и откидывание от удара;
## - получает урон от огненных шаров и меча (take_hit, как манекен), состоит в группе "targetable"
##   (захват цели Tab / ПКМ) и "enemies";
## - бьёт героя через player.take_damage(урон, направление, оглушение, откидывание).
## Поведение (ИИ) — в наследниках: wolf.gd, werewolf.gd, boss.gd, fishling.gd.

signal died(enemy: Enemy)

## Слой столкновений врагов: враги не мешают ходить герою и друг другу, но стоят на полу
## и в них попадают огненные шары (луч проверяет все слои).
const ENEMY_LAYER := 4

@export var max_hp := 60.0
@export var move_speed := 4.5
@export var turn_speed := 8.0
@export var display_name := "Враг"
## С какого расстояния враг замечает героя (м).
@export var aggro_range := 16.0
## Радиус тела (м): меч достаёт с учётом него, враги расталкиваются.
@export var body_radius := 0.5
## Высота полоски здоровья (0 — без полоски).
@export var bar_height := 1.6
## Множитель входящего урона (у босса во 2-й фазе < 1 — защита).
var damage_taken_mult := 1.0
## Постоянный оттенок модели (вспышка от удара считается поверх него).
var base_tint := Color.WHITE

var hp := 60.0
var dead := false
## Цель — герой (узел из группы "player").
var player: Node3D
var model: Node3D
var anim: AnimationPlayer
var skeleton: Skeleton3D

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _mats: Array[ShaderMaterial] = []
var _flash := 0.0
var _bar: MeshInstance3D
var _bar_mat: ShaderMaterial
var _lag := 1.0
var _since_hit := 99.0
var _knock := Vector3.ZERO
## Время в текущем состоянии ИИ (наследники сбрасывают при смене состояния).
var state := ""
var state_t := 0.0


## Вызывается из _ready наследника: модель, масштаб, форма столкновения.
func setup_body(scene: PackedScene, scale_k: float, capsule_r: float, capsule_h: float) -> void:
	add_to_group("enemies")
	add_to_group("targetable")
	collision_layer = ENEMY_LAYER
	collision_mask = 1
	hp = max_hp
	model = scene.instantiate() as Node3D
	model.scale = Vector3.ONE * scale_k
	add_child(model)
	Characters.apply_toon(model)
	for mi in model.find_children("*", "MeshInstance3D", true, false):
		var m := mi as MeshInstance3D
		for i in m.get_surface_override_material_count():
			var sm := m.get_surface_override_material(i) as ShaderMaterial
			if sm:
				_mats.append(sm)
	anim = model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	skeleton = model.find_child("Skeleton3D", true, false) as Skeleton3D
	var shape := CollisionShape3D.new()
	shape.name = "Collision"
	var cap := CapsuleShape3D.new()
	cap.radius = capsule_r
	cap.height = maxf(capsule_h, capsule_r * 2.0)
	shape.shape = cap
	shape.position.y = cap.height * 0.5
	add_child(shape)
	if bar_height > 0.0:
		_bar = EnemyFx.health_bar(self, bar_height, 0.9 if max_hp < 100.0 else 1.2)
		_bar_mat = _bar.material_override as ShaderMaterial
		_bar.visible = false
	set_loop(["Idle", "Run", "Walk", "Grab"])


func set_loop(names: Array) -> void:
	if anim == null:
		return
	for n in names:
		if anim.has_animation(n):
			anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR


func find_player() -> Node3D:
	if player == null or not is_instance_valid(player):
		player = get_tree().get_first_node_in_group("player") as Node3D
		# Враг не сталкивается с телом героя: иначе, появившись внутри него (выскок босса из-под земли,
		# прыжок), он «выталкивался» вверх и стоял у героя на голове. Дистанцию держит сам ИИ.
		if player is PhysicsBody3D:
			add_collision_exception_with(player)
	return player


## Герой жив и его можно бить.
func player_alive() -> bool:
	var p := find_player()
	return p != null and not bool(p.get("is_dead"))


func play(anim_name: String, blend := 0.12, speed := 1.0, restart := false) -> void:
	if anim == null or not anim.has_animation(anim_name):
		return
	if restart or anim.current_animation != anim_name:
		anim.play(anim_name, blend)
		if restart:
			anim.seek(0.0, true)
	anim.speed_scale = speed


func set_state(s: String) -> void:
	state = s
	state_t = 0.0


## Точка, куда целиться (грудь).
func aim_point() -> Vector3:
	return global_position + Vector3.UP * bar_height * 0.6


## Горизонтальное направление и расстояние до героя.
func to_player() -> Vector3:
	var p := find_player()
	if p == null:
		return Vector3.ZERO
	var d := p.global_position - global_position
	d.y = 0.0
	return d


func facing() -> Vector3:
	return Vector3(sin(rotation.y), 0.0, cos(rotation.y))


func face(dir: Vector3, delta: float, rate := -1.0) -> void:
	if dir.length_squared() < 0.0001:
		return
	var yaw := atan2(dir.x, dir.z)
	rotation.y = lerp_angle(rotation.y, yaw, clampf((turn_speed if rate < 0.0 else rate) * delta, 0.0, 1.0))


## Шаг движения: желаемая горизонтальная скорость + гравитация + откидывание + расталкивание.
func move(want: Vector3, delta: float, accel := 30.0) -> void:
	want += _separation() * move_speed * 0.6
	velocity.x = move_toward(velocity.x, want.x, accel * delta)
	velocity.z = move_toward(velocity.z, want.z, accel * delta)
	velocity += _knock   # толчок от удара — один раз, дальше гасится ускорением
	_knock = Vector3.ZERO
	if is_on_floor() and velocity.y <= 0.0:
		velocity.y = -0.1
	else:
		velocity.y -= _gravity * delta
	move_and_slide()


func _separation() -> Vector3:
	var push := Vector3.ZERO
	for n in get_tree().get_nodes_in_group("enemies"):
		var e := n as Enemy
		if e == null or e == self or e.dead:
			continue
		var d := global_position - e.global_position
		d.y = 0.0
		var min_d := body_radius + e.body_radius + 0.2
		var l := d.length()
		if l < min_d and l > 0.001:
			push += d / l * (1.0 - l / min_d)
	return push.limit_length(1.0)


## Ударить героя, если он в радиусе reach перед врагом (cone — косинус половины угла, -1 — со всех сторон).
func hit_player(amount: float, reach: float, cone := 0.3, stun := 0.0, knock := 4.0, center := Vector3.INF) -> bool:
	var p := find_player()
	if p == null or not p.has_method("take_damage") or not player_alive():
		return false
	var from := global_position if center == Vector3.INF else center
	var to := p.global_position - from
	to.y = 0.0
	var d := to.length()
	if d > reach:
		return false
	if cone > -1.0 and d > 0.4 and facing().dot(to / d) < cone:
		return false
	var dir := to / d if d > 0.01 else facing()
	return p.take_damage(amount, dir, stun, knock)


## Получить удар (огненный шар, меч): amount — урон, from_dir — направление удара, heavy — добивание комбо.
func take_hit(amount: float, from_dir: Vector3 = Vector3.ZERO, heavy := false) -> void:
	if dead or not is_in_group("targetable"):
		return
	amount *= damage_taken_mult
	hp = maxf(0.0, hp - amount)
	_since_hit = 0.0
	_flash = 1.0
	EnemyFx.number(get_parent(), aim_point() + Vector3.UP * 0.5, amount, heavy)
	var d := Vector3(from_dir.x, 0.0, from_dir.z)
	if d.length() > 0.01:
		_knock = d.normalized() * knockback_amount(heavy)
	if _bar:
		_bar.visible = true
	if hp <= 0.0:
		die()
	else:
		on_hit(amount, heavy)


## Насколько отталкивает удар (м/с за кадр удара) — у тяжёлых врагов меньше.
func knockback_amount(heavy: bool) -> float:
	return 3.0 if heavy else 1.2


## Реакция наследника на удар (оглушение, прерывание атаки).
func on_hit(_amount: float, _heavy: bool) -> void:
	pass


func die() -> void:
	if dead:
		return
	dead = true
	remove_from_group("targetable")
	collision_layer = 0
	set_state("dead")
	play("Death", 0.08, 1.0, true)
	if _bar:
		_bar.visible = false
	died.emit(self)
	var tw := create_tween()
	tw.tween_interval(2.2)
	tw.tween_property(model, "position:y", -1.6 * model.scale.y, 1.2).set_ease(Tween.EASE_IN)
	tw.tween_callback(queue_free)


func _process(delta: float) -> void:
	_since_hit += delta
	if _flash > 0.0:
		_flash = maxf(0.0, _flash - delta * 6.0)
		apply_tint()
	if _bar and _bar.visible:
		var v := hp / max_hp
		if v >= _lag:
			_lag = v
		elif _since_hit > 0.35:
			_lag = move_toward(_lag, v, delta * 0.8)
		_bar_mat.set_shader_parameter("value", v)
		_bar_mat.set_shader_parameter("lag", _lag)


func apply_tint() -> void:
	for m in _mats:
		m.set_shader_parameter("brightness", 1.0 + _flash * 0.9)
		m.set_shader_parameter("tint", base_tint * Color(1.0, 1.0 - _flash * 0.5, 1.0 - _flash * 0.45))


## Падение в бездну (вне арены): враг просто исчезает.
func check_fall() -> void:
	if global_position.y < -8.0 and not dead:
		dead = true
		died.emit(self)
		queue_free()
