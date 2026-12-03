extends CharacterBody3D
## Враг подземелья (модели из art_source/dungeon/build_enemies.py):
##   "shade"  — Тень: быстро сближается и бьёт когтями с рывком (ближний бой);
##   "keeper" — Хранитель чаши: держит дистанцию и бросает зелёные сгустки огня (дальний бой).
## Появляется из призрачного круга, получает урон от огненных шаров героини (take_hit),
## показывает цифры урона и полоску здоровья, при гибели рассыпается искрами.
## В группах "enemies" и "targetable" (захват цели Tab / ПКМ).

signal died(enemy: Node)

const SHADE_MODEL := preload("res://assets/enemies/Shade.glb")
const KEEPER_MODEL := preload("res://assets/enemies/Keeper.glb")
const TOON := preload("res://shaders/toon_material.tres")
const HEALTH_BAR := preload("res://shaders/health_bar.gdshader")
const MARKER_SHADER := preload("res://shaders/target_marker.gdshader")
const ORB := preload("res://scripts/enemy_orb.gd")

## Слои столкновений: 1 — мир и героиня, 2 — невидимые стены, 3 — враги.
const LAYER_WORLD := 1
const LAYER_BOUNDS := 2
const LAYER_ENEMY := 4
const GLOW_MAX := 1.6
const MAX_ATTACKERS := 2

enum State { SPAWN, CHASE, ATTACK, HURT, DEAD }

var kind := "shade"
var target: Node3D            # героиня
var max_hp := 45.0
var hp := 45.0
var move_speed := 4.2
var attack_range := 1.9       # с какого расстояния начинает атаку
var damage := 7.0
var cooldown := Vector2(1.1, 1.8)
var hit_time := 0.4           # момент удара / выстрела в анимации Attack (с)
var keep_distance := 0.0      # Хранитель держится на этом расстоянии
var radius := 0.45
var height := 1.75

var _state := State.SPAWN
var _state_t := 0.0
var _cd := 0.6
var _did_hit := false
var _lunge := Vector3.ZERO
var _knock := Vector3.ZERO
var _stuck_t := 0.0
var _side_t := 0.0
var _side := 1.0
var _model: Node3D
var _anim: AnimationPlayer
var _mats: Array[ShaderMaterial] = []
var _flash := 0.0
var _bar: MeshInstance3D
var _bar_mat: ShaderMaterial
var _lag := 1.0
var _since_hit := 99.0
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")


## Настроить тип врага до добавления в сцену.
func setup(enemy_kind: String, player: Node3D) -> void:
	kind = enemy_kind
	target = player
	if kind == "keeper":
		max_hp = 70.0
		move_speed = 2.6
		attack_range = 12.0
		damage = 7.0
		cooldown = Vector2(2.4, 3.2)
		hit_time = 0.57
		keep_distance = 7.5
		radius = 0.6
		height = 2.15
	hp = max_hp


func _ready() -> void:
	add_to_group("enemies")
	add_to_group("targetable")
	collision_layer = LAYER_ENEMY
	collision_mask = LAYER_WORLD | LAYER_BOUNDS | LAYER_ENEMY
	floor_snap_length = 0.4
	var shape := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = radius
	cap.height = height
	shape.shape = cap
	shape.position.y = height * 0.5
	add_child(shape)

	_model = (KEEPER_MODEL if kind == "keeper" else SHADE_MODEL).instantiate()
	add_child(_model)
	_anim = _model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	for a in ["Idle", "Move"]:
		if _anim and _anim.has_animation(a):
			_anim.get_animation(a).loop_mode = Animation.LOOP_LINEAR
	_apply_materials()
	_make_bar()
	_spawn_fx()
	_play("Idle")
	# Появление: вырастает из круга
	_model.scale = Vector3.ONE * 0.15
	_model.position.y = -0.6
	var tw := create_tween().set_parallel(true)
	tw.tween_property(_model, "scale", Vector3.ONE, 0.55).set_delay(0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_property(_model, "position:y", 0.0, 0.55).set_delay(0.45).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_cd = randf_range(0.6, 1.4)


## Точка, куда целиться (грудь).
func aim_point() -> Vector3:
	return global_position + Vector3.UP * height * 0.6


func is_dead() -> bool:
	return _state == State.DEAD


## Урон от огненного шара героини.
func take_hit(amount: float, from_dir: Vector3 = Vector3.ZERO, heavy := false) -> void:
	if _state == State.DEAD or _state == State.SPAWN:
		return
	hp = maxf(0.0, hp - amount)
	_since_hit = 0.0
	_flash = 1.0
	_bar.visible = true
	_number(amount, heavy)
	var d := Vector3(from_dir.x, 0.0, from_dir.z)
	if d.length() > 0.01:
		_knock = d.normalized() * (7.0 if heavy else 2.5)
	if hp <= 0.0:
		_die()
		return
	# Лёгкий удар не прерывает атаку, тяжёлый (добивание комбо) — всегда
	if heavy or _state != State.ATTACK:
		_set_state(State.HURT)
		_play("Hit", 0.05)


func _physics_process(delta: float) -> void:
	_state_t += delta
	_cd -= delta
	_since_hit += delta
	if not is_on_floor():
		velocity.y -= _gravity * delta
	else:
		velocity.y = -0.1
	var want := Vector3.ZERO
	var face_to := Vector3.ZERO
	var tpos := target.global_position if target and is_instance_valid(target) else global_position
	var to := tpos - global_position
	to.y = 0.0
	var dist := to.length()
	var dir := to / maxf(dist, 0.001)
	var target_alive: bool = target != null and is_instance_valid(target) and not target.get("dead")

	match _state:
		State.SPAWN:
			if _state_t > 1.0:
				_set_state(State.CHASE)
		State.CHASE:
			face_to = dir
			if not target_alive:
				_play("Idle")
			elif kind == "keeper":
				# держит дистанцию: подходит, если далеко, отступает, если героиня близко
				if dist > keep_distance + 2.5:
					want = dir
				elif dist < keep_distance - 2.5:
					want = -dir
				else:
					want = Vector3(-dir.z, 0, dir.x) * _side * 0.5  # обходит по кругу
				if _cd <= 0.0 and dist < attack_range:
					_start_attack()
			else:
				if dist > attack_range * 0.8:
					want = dir
				if _cd <= 0.0 and dist < attack_range:
					_start_attack()
			if _state == State.CHASE:
				want = _avoid(want)
				_play("Move" if want.length() > 0.1 else "Idle")
		State.ATTACK:
			face_to = dir if _state_t < hit_time * 0.85 else Vector3.ZERO
			if not _did_hit and _state_t >= hit_time:
				_did_hit = true
				_release(dir)
			if _anim == null or _state_t >= _anim.get_animation("Attack").length:
				_set_state(State.CHASE)
				_cd = randf_range(cooldown.x, cooldown.y)
		State.HURT:
			if _state_t > 0.32:
				_set_state(State.CHASE)
		State.DEAD:
			pass

	var speed := move_speed
	var v := want.normalized() * speed if want.length() > 0.01 else Vector3.ZERO
	v += _lunge + _knock
	velocity.x = move_toward(velocity.x, v.x, 30.0 * delta)
	velocity.z = move_toward(velocity.z, v.z, 30.0 * delta)
	_lunge = _lunge.move_toward(Vector3.ZERO, 30.0 * delta)
	_knock = _knock.move_toward(Vector3.ZERO, 18.0 * delta)
	move_and_slide()
	_check_stuck(want, delta)

	if face_to.length() > 0.1:
		_model.rotation.y = lerp_angle(_model.rotation.y, atan2(face_to.x, face_to.z), clampf(10.0 * delta, 0.0, 1.0))
	if global_position.y < -12.0 and _state != State.DEAD:
		_die()


func _process(delta: float) -> void:
	if _flash > 0.0:
		_flash = maxf(0.0, _flash - delta * 5.0)
		for m in _mats:
			m.set_shader_parameter("brightness", 1.0 + _flash * 1.1)
			m.set_shader_parameter("tint", Color(1.0, 1.0 - _flash * 0.5, 1.0 - _flash * 0.45))
	if _bar.visible:
		var val := hp / max_hp
		if val >= _lag:
			_lag = val
		elif _since_hit > 0.35:
			_lag = move_toward(_lag, val, delta * 0.8)
		_bar_mat.set_shader_parameter("value", val)
		_bar_mat.set_shader_parameter("lag", _lag)


func _start_attack() -> void:
	# одновременно атакуют не больше MAX_ATTACKERS врагов — остальные ждут своей очереди
	var busy := 0
	for e in get_tree().get_nodes_in_group("enemies"):
		if e != self and e.get("_state") == State.ATTACK:
			busy += 1
	if busy >= MAX_ATTACKERS:
		_cd = randf_range(0.3, 0.6)
		return
	_set_state(State.ATTACK)
	_did_hit = false
	_play("Attack", 0.08)


## Момент удара: Тень делает рывок и бьёт перед собой, Хранитель бросает сгусток.
func _release(dir: Vector3) -> void:
	var fwd := Vector3(sin(_model.rotation.y), 0.0, cos(_model.rotation.y))
	if kind == "keeper":
		var orb: Node3D = ORB.new()
		orb.damage = damage
		orb.target = target
		var from := global_position + Vector3.UP * 1.6 + fwd * 0.7
		orb.direction = ((target.global_position + Vector3.UP * 1.0) - from).normalized() if target else fwd
		get_parent().add_child(orb)
		orb.global_position = from
		return
	_lunge = fwd * 7.0
	# удар чуть позже начала рывка (если враг к этому времени погиб, таймер просто отключится)
	get_tree().create_timer(0.06).timeout.connect(_strike.bind(fwd))


## Удар когтями: достаёт на 2 м перед собой, в секторе ±70°.
func _strike(fwd: Vector3) -> void:
	if _state == State.DEAD or target == null or not is_instance_valid(target):
		return
	var to := target.global_position - global_position
	to.y = 0.0
	if to.length() < 2.1 and fwd.dot(to.normalized()) > 0.35 and target.has_method("take_damage"):
		target.take_damage(damage, global_position)


func _die() -> void:
	if _state == State.DEAD:
		return
	_set_state(State.DEAD)
	remove_from_group("targetable")
	remove_from_group("enemies")
	collision_layer = 0
	collision_mask = LAYER_WORLD
	_bar.visible = false
	_play("Death", 0.05)
	died.emit(self)
	var tw := create_tween()
	tw.tween_interval(0.75)
	tw.tween_callback(_burst)
	tw.tween_property(_model, "scale", Vector3(1.3, 0.05, 1.3), 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_IN)
	tw.tween_callback(queue_free)


func _set_state(s: State) -> void:
	_state = s
	_state_t = 0.0


func _play(anim_name: String, blend := 0.15) -> void:
	if _anim == null or not _anim.has_animation(anim_name):
		return
	if _anim.current_animation == anim_name and anim_name in ["Idle", "Move"]:
		return
	_anim.play(anim_name, blend)


## Обход соседей и препятствий: отталкиваемся от других врагов.
func _avoid(want: Vector3) -> Vector3:
	var push := Vector3.ZERO
	for e in get_tree().get_nodes_in_group("enemies"):
		if e == self:
			continue
		var d: Vector3 = global_position - (e as Node3D).global_position
		d.y = 0.0
		var l := d.length()
		if l < 1.6 and l > 0.001:
			push += d / l * (1.6 - l)
	var w := want + push * 1.2
	if _side_t > 0.0:
		w += Vector3(-want.z, 0, want.x) * _side * 1.2
	return w


## Если упёрлись (в статую, колонну) — полсекунды обходим боком.
func _check_stuck(want: Vector3, delta: float) -> void:
	_side_t = maxf(0.0, _side_t - delta)
	if want.length() > 0.1 and Vector2(velocity.x, velocity.z).length() < move_speed * 0.25:
		_stuck_t += delta
		if _stuck_t > 0.35:
			_stuck_t = 0.0
			_side_t = 0.7
			_side = -_side
	else:
		_stuck_t = 0.0


func _apply_materials() -> void:
	for node in _model.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var src := mi.mesh.surface_get_material(i)
			if src == null:
				continue
			if src.resource_name == "M_Stylized":
				# общий рисованный шейдер; «акварельные» пятна в мировых координатах на движущемся
				# персонаже «плыли» бы, поэтому их выключаем
				var m := (TOON as ShaderMaterial).duplicate() as ShaderMaterial
				m.set_shader_parameter("mottle_dark", Vector3.ONE)
				m.set_shader_parameter("mottle_light", Vector3.ONE)
				m.set_shader_parameter("edge_noise", 0.0)
				_mats.append(m)
				mi.set_surface_override_material(i, m)
			elif src is BaseMaterial3D and (src as BaseMaterial3D).emission_enabled:
				var g := (src as BaseMaterial3D).duplicate() as BaseMaterial3D
				g.emission_energy_multiplier = minf(g.emission_energy_multiplier, GLOW_MAX)
				mi.set_surface_override_material(i, g)


func _make_bar() -> void:
	_bar = MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(0.9, 0.1)
	_bar.mesh = quad
	_bar_mat = ShaderMaterial.new()
	_bar_mat.shader = HEALTH_BAR
	_bar_mat.set_shader_parameter("size", Vector2(0.9, 0.1))
	_bar_mat.set_shader_parameter("fill_color", Color(0.62, 0.4, 1.0) if kind == "shade" else Color(0.3, 0.95, 0.6))
	_bar_mat.render_priority = 10
	_bar.material_override = _bar_mat
	_bar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_bar.position.y = height + 0.45
	_bar.visible = false
	add_child(_bar)


## Призрачный круг на земле, из которого появляется враг.
func _spawn_fx() -> void:
	var ring := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(2.2, 2.2)
	ring.mesh = pm
	var m := ShaderMaterial.new()
	m.shader = MARKER_SHADER
	m.set_shader_parameter("color", Color(0.65, 0.45, 1.0) if kind == "shade" else Color(0.35, 1.0, 0.65))
	m.set_shader_parameter("spin", -3.0)
	ring.material_override = m
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ring.position.y = 0.06
	add_child(ring)
	ring.scale = Vector3.ONE * 0.2
	var tw := ring.create_tween()
	tw.tween_property(ring, "scale", Vector3.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_interval(0.6)
	tw.tween_property(ring, "scale", Vector3.ZERO, 0.3)
	tw.tween_callback(ring.queue_free)
	_sparks(18, 0.9, 1.6)


## Облачко искр (при появлении и гибели).
func _sparks(amount: int, life: float, speed: float, detached := false) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.85
	p.amount = amount
	p.lifetime = life
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.5
	p.direction = Vector3.UP
	p.spread = 70.0
	p.initial_velocity_min = speed * 0.5
	p.initial_velocity_max = speed
	p.gravity = Vector3(0, 1.2, 0)
	var quad := QuadMesh.new()
	quad.size = Vector2(0.16, 0.16)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.albedo_color = Color(0.75, 0.6, 1.0) if kind == "shade" else Color(0.45, 1.0, 0.7)
	quad.material = mat
	p.mesh = quad
	var curve := Curve.new()
	curve.add_point(Vector2(0, 1))
	curve.add_point(Vector2(1, 0))
	p.scale_amount_curve = curve
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if detached:
		# искры гибели живут дольше самого врага — кладём их в мир и убираем по таймеру
		get_parent().add_child(p)
		p.global_position = global_position + Vector3.UP * 0.8
		get_tree().create_timer(life + 0.2).timeout.connect(p.queue_free)
	else:
		p.position.y = 0.8
		add_child(p)
	p.emitting = true


func _burst() -> void:
	_sparks(36, 1.1, 3.2, true)


## Всплывающая цифра урона (как у манекена).
func _number(amount: float, heavy: bool) -> void:
	var l := Label3D.new()
	l.text = str(int(round(amount)))
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.render_priority = 20
	l.outline_render_priority = 19
	l.font_size = 132 if heavy else 72
	l.outline_size = 24 if heavy else 18
	l.pixel_size = 0.008
	l.modulate = Color(1.0, 0.5, 0.2) if heavy else Color(1.0, 0.9, 0.55)
	l.outline_modulate = Color(0.35, 0.02, 0.08)
	l.top_level = true
	get_parent().add_child(l)
	l.global_position = aim_point() + Vector3(randf_range(-0.35, 0.35), 0.6, randf_range(-0.35, 0.35))
	l.scale = Vector3.ONE * 1.5
	var tw := l.create_tween().set_parallel(true)
	tw.tween_property(l, "scale", Vector3.ONE, 0.15).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_property(l, "global_position", l.global_position + Vector3.UP * 0.9, 0.8).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(l, "modulate:a", 0.0, 0.3).set_delay(0.5)
	tw.tween_property(l, "outline_modulate:a", 0.0, 0.3).set_delay(0.5)
	tw.chain().tween_callback(l.queue_free)
