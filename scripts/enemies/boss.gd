extends Enemy
## Тинозуб — босс подземелья (модель assets/enemies/boss, исходник art_source/enemies/build_boss.py).
##
## Здоровье 1400 — в ~23 раза больше волка. Две фазы (вторая — с половины здоровья).
## Атаки 1-й фазы:
##  - удар лапой вблизи;
##  - нырок в другое пространство: босс уходит в портал, под героем появляется область, которая
##    ползёт за ним с небольшим отставанием (позиция героя 0,3 с назад), затем замирает и
##    босс выскакивает из-под земли — урон по области. Если двигаться — можно увернуться;
##  - редкий прыжок-рывок на героя: задел — захват. Вырваться — быстро жать атаку (J / ЛКМ),
##    иначе босс бьёт героя об пол (большой урон).
## 2-я фаза: рёв, небольшая защита (урон по боссу ×0,75), те же атаки чаще и призыв мальков.

signal phase_changed(phase: int)

const MODEL := preload("res://assets/enemies/boss/Boss.glb")
const FISHLING := preload("res://scripts/enemies/fishling.gd")
const GLOW_SHADER := preload("res://shaders/fireball_glow.gdshader")

const SCALE := 1.4
const PHASE2_AT := 0.5
const PHASE2_DEFENSE := 0.75      # урон по боссу во 2-й фазе
# удар лапой
const SWIPE_RANGE := 3.4
const SWIPE_HIT := 0.4
const SWIPE_DAMAGE := Vector2(14, 18)
# нырок
const DIVE_SINK := 0.4            # с какого момента анимации Dive уходит под землю
const ZONE_RADIUS := 2.4
const ZONE_LAG := 0.3             # на сколько секунд область отстаёт от героя
const TRACK_TIME := [2.4, 2.0]    # сколько область ползёт за героем (фаза 1, 2)
const LOCK_TIME := [0.55, 0.45]   # сколько стоит на месте перед выскоком
const ERUPT_DAMAGE := Vector2(24, 28)
# прыжок-захват
const LEAP_MIN := 4.0
const LEAP_MAX := 11.0
const PREP_TIME := 0.6
const LEAP_TIME := 0.6
const LEAP_HEIGHT := 2.4
const GRAB_RADIUS := 1.9
const GRAB_TIME := 2.6            # сколько есть времени вырваться
const GRAB_PRESSES := [10, 13]    # сколько нажатий атаки нужно (фаза 1, 2)
const SLAM_HIT := 0.53            # момент удара об пол в анимации Slam
const SLAM_DAMAGE := 38.0
# мальки
const SUMMON_COUNT := [3, 4]
const MAX_FISHLINGS := 8

var phase := 1
var grab_presses := 0
var grab_need := 10
var grab_left := 0.0
## Герой в захвате (для HUD).
var grabbing := false

var _swipe_cd := 1.0
var _dive_cd := 5.0
var _leap_cd := 9.0
var _summon_cd := 0.0
var _decide := 0.0
var _hit_done := false
var _pending_phase2 := false
var _invuln := false
var _zone: MeshInstance3D
var _portal: MeshInstance3D
var _hist: Array = []             # [время, позиция героя]
var _time := 0.0
var _leap_from := Vector3.ZERO
var _leap_to := Vector3.ZERO
var _ground_y := 0.0
var _shell: MeshInstance3D
var _fishlings: Array[Node] = []


func _ready() -> void:
	max_hp = 1400.0
	move_speed = 3.0
	turn_speed = 4.0
	display_name = "Тинозуб, владыка глубин"
	body_radius = 1.1
	bar_height = 0.0
	aggro_range = 18.0
	setup_body(MODEL, SCALE, 0.9, 3.1)
	add_to_group("boss")
	_ground_y = global_position.y
	set_state("idle")


func aim_point() -> Vector3:
	return global_position + Vector3.UP * 2.1


func knockback_amount(_heavy: bool) -> float:
	return 0.0


func _physics_process(delta: float) -> void:
	_time += delta
	_record_player()
	if dead:
		move(Vector3.ZERO, delta)
		return
	state_t += delta
	_swipe_cd -= delta
	_dive_cd -= delta
	_leap_cd -= delta
	_summon_cd -= delta
	_decide -= delta
	var to := to_player()
	var dist := to.length()
	var dir := to / dist if dist > 0.01 else facing()
	var want := Vector3.ZERO
	match state:
		"idle":
			play("Idle", 0.3)
			if player_alive() and dist < aggro_range:
				set_state("chase")
		"chase":
			if not player_alive():
				set_state("idle")
			elif _pending_phase2:
				_start_roar()
			elif _dive_cd <= 0.0:
				set_state("dive")
				play("Dive", 0.1, 1.0, true)
			elif phase == 2 and _summon_cd <= 0.0 and _alive_fishlings() < MAX_FISHLINGS - 2:
				set_state("summon")
				_hit_done = false
				play("Summon", 0.1, 1.0, true)
			elif _leap_cd <= 0.0 and dist >= LEAP_MIN and dist <= LEAP_MAX and _decide <= 0.0 and randf() < 0.5:
				set_state("prep")
				play("Prep", 0.1, 1.0, true)
				EnemyFx.popup(get_parent(), global_position + Vector3.UP * 3.6, "!", Color(1.0, 0.4, 0.2), 120)
			elif dist <= SWIPE_RANGE and _swipe_cd <= 0.0:
				set_state("swipe")
				_hit_done = false
				play("Swipe", 0.1, 1.0, true)
			else:
				if _decide <= 0.0:
					_decide = 1.0
				face(dir, delta)
				if dist > SWIPE_RANGE * 0.75:
					want = facing() * move_speed * (1.15 if phase == 2 else 1.0)
					play("Walk", 0.2, clampf(velocity.length() / 2.6, 0.7, 1.5))
				else:
					play("Idle", 0.25)
		"swipe":
			if state_t < SWIPE_HIT - 0.07:
				face(dir, delta, 6.0)
			elif state_t < SWIPE_HIT + 0.06:
				want = facing() * 3.0
			if not _hit_done and state_t >= SWIPE_HIT:
				_hit_done = true
				hit_player(randf_range(SWIPE_DAMAGE.x, SWIPE_DAMAGE.y), SWIPE_RANGE + 0.3, 0.0, 0.0, 6.0)
			if state_t >= 0.9:
				_swipe_cd = 1.6 if phase == 1 else 1.2
				set_state("recover")
		"dive":
			_update_dive()
		"under":
			_update_under(delta)
			return
		"lock":
			_update_lock()
			return
		"erupt":
			if state_t >= 1.35:
				set_state("chase")
		"prep":
			face(dir, delta, 8.0)
			if state_t >= PREP_TIME:
				_start_leap()
		"leap":
			_update_leap()
			return
		"grab":
			_update_grab(delta)
			return
		"slam":
			_update_slam()
			return
		"dazed":
			if state_t >= 1.7:
				set_state("chase")
		"summon":
			face(dir, delta, 2.0)
			if not _hit_done and state_t >= 0.45:
				_hit_done = true
				_summon(SUMMON_COUNT[phase - 1])
			if state_t >= 1.3:
				_summon_cd = randf_range(12.0, 15.0)
				set_state("recover")
		"roar":
			if not _hit_done and state_t >= 0.5:
				_hit_done = true
				_enter_phase2()
			if state_t >= 1.3:
				_invuln = false
				_summon_cd = 0.0
				set_state("chase")
		"recover":
			play("Idle", 0.25)
			face(dir, delta, 2.5)
			if state_t >= 0.5:
				set_state("chase")
	move(want, delta)


func take_hit(amount: float, from_dir: Vector3 = Vector3.ZERO, heavy := false) -> void:
	if _invuln:
		if not dead:
			EnemyFx.popup(get_parent(), aim_point() + Vector3.UP * 0.8, "защита", Color(0.6, 0.8, 1.0), 48)
		return
	super.take_hit(amount, from_dir, heavy)
	if not dead and phase == 1 and hp <= max_hp * PHASE2_AT:
		_pending_phase2 = true


func die() -> void:
	_release_player()
	_clear_zone()
	model.visible = true
	model.position.y = 0.0
	super.die()
	for f in _fishlings:
		if is_instance_valid(f) and not f.dead:
			f.die()


# ------------------------------------------------------------------ нырок
func _update_dive() -> void:
	if state_t >= DIVE_SINK and _portal == null:
		_portal = EnemyFx.zone(get_parent(), 2.2, 1, Color(0.45, 0.2, 0.85))
		_portal.global_position = global_position + Vector3.UP * 0.06
		_portal.scale = Vector3.ONE * 0.2
		var tw := _portal.create_tween()
		tw.tween_property(_portal, "scale", Vector3.ONE, 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		var m := model
		create_tween().tween_property(m, "position:y", -4.2, 0.32).set_ease(Tween.EASE_IN)
	if state_t >= DIVE_SINK + 0.35:
		# под землёй: не видно, нельзя захватить и ударить
		model.visible = false
		remove_from_group("targetable")
		collision_layer = 0
		var p := _portal
		_portal = null
		var tw := p.create_tween()
		tw.tween_property(p, "scale", Vector3.ONE * 0.05, 0.3).set_ease(Tween.EASE_IN)
		tw.tween_callback(p.queue_free)
		_zone = EnemyFx.zone(get_parent(), ZONE_RADIUS, 0)
		_zone.global_position = _delayed_player_pos() + Vector3.UP * 0.07
		set_state("under")


func _update_under(_delta: float) -> void:
	var track: float = TRACK_TIME[phase - 1]
	var pos := _delayed_player_pos()
	_zone.global_position = Vector3(pos.x, _ground_y + 0.07, pos.z)
	EnemyFx.zone_param(_zone, "fill", clampf(state_t / track, 0.0, 1.0) * 0.6)
	global_position = Vector3(pos.x, _ground_y, pos.z)
	if state_t >= track:
		set_state("lock")


func _update_lock() -> void:
	var lt: float = LOCK_TIME[phase - 1]
	var k := clampf(state_t / lt, 0.0, 1.0)
	EnemyFx.zone_param(_zone, "fill", 0.6 + 0.4 * k)
	EnemyFx.zone_param(_zone, "flash", k * k * 0.8)
	if state_t >= lt:
		_erupt()


func _erupt() -> void:
	var c := _zone.global_position
	c.y = _ground_y
	_clear_zone()
	global_position = c
	model.visible = true
	model.position.y = -3.0
	create_tween().tween_property(model, "position:y", 0.0, 0.16).set_ease(Tween.EASE_OUT)
	add_to_group("targetable")
	collision_layer = ENEMY_LAYER
	var to := to_player()
	if to.length() > 0.1:
		rotation.y = atan2(to.x, to.z)
	play("Emerge", 0.02, 1.0, true)
	EnemyFx.burst(get_parent(), c, ZONE_RADIUS, Color(0.6, 0.3, 1.0))
	EnemyFx.shake(self, 0.4)
	hit_player(randf_range(ERUPT_DAMAGE.x, ERUPT_DAMAGE.y), ZONE_RADIUS + 0.3, -1.0, 0.4, 8.0, c)
	_dive_cd = randf_range(9.0, 11.0) if phase == 1 else randf_range(7.0, 8.5)
	set_state("erupt")


func _clear_zone() -> void:
	if is_instance_valid(_zone):
		_zone.queue_free()
	_zone = null
	if is_instance_valid(_portal):
		_portal.queue_free()
	_portal = null


func _record_player() -> void:
	var p := find_player()
	if p == null:
		return
	_hist.append([_time, p.global_position])
	while _hist.size() > 2 and float(_hist[1][0]) < _time - 1.0:
		_hist.pop_front()


## Где был герой ZONE_LAG секунд назад — область чуть-чуть отстаёт, чтобы можно было увернуться.
func _delayed_player_pos() -> Vector3:
	var t := _time - ZONE_LAG
	for e in _hist:
		if float(e[0]) >= t:
			return e[1]
	var p := find_player()
	return p.global_position if p else global_position


# ------------------------------------------------------------------ прыжок и захват
func _start_leap() -> void:
	var p := find_player()
	_leap_from = global_position
	var target := p.global_position if p else global_position
	var d := target - _leap_from
	d.y = 0.0
	if d.length() > LEAP_MAX:
		d = d.normalized() * LEAP_MAX
	_leap_to = _leap_from + d
	_leap_to.y = _ground_y
	if d.length() > 0.1:
		rotation.y = atan2(d.x, d.z)
	collision_layer = 0
	_hit_done = false
	set_state("leap")
	play("Leap", 0.05, 1.0, true)


func _update_leap() -> void:
	var k := clampf(state_t / LEAP_TIME, 0.0, 1.0)
	var pos := _leap_from.lerp(_leap_to, k)
	pos.y = _ground_y + sin(k * PI) * LEAP_HEIGHT
	global_position = pos
	velocity = Vector3.ZERO
	# задел героя на снижении — захват
	if k > 0.45 and player_alive():
		var p := find_player()
		var d := p.global_position - global_position
		d.y = 0.0
		if d.length() < GRAB_RADIUS and p.has_method("start_grab") and p.start_grab(self):
			global_position.y = _ground_y
			_start_grab()
			return
	if k >= 1.0:
		collision_layer = ENEMY_LAYER
		EnemyFx.burst(get_parent(), global_position, 1.6, Color(0.6, 0.9, 0.5))
		EnemyFx.shake(self, 0.25)
		_leap_cd = randf_range(13.0, 16.0)
		set_state("recover")
		state_t = -0.6   # промахнулся — дольше приходит в себя
		play("Hurt", 0.1, 1.0, true)


func _start_grab() -> void:
	collision_layer = ENEMY_LAYER
	grabbing = true
	grab_presses = 0
	grab_need = GRAB_PRESSES[phase - 1]
	grab_left = GRAB_TIME
	set_state("grab")
	play("Grab", 0.08)
	EnemyFx.shake(self, 0.2)


## Герой жмёт атаку в захвате (вызывает player.gd).
func struggle() -> void:
	if state != "grab":
		return
	grab_presses += 1
	model.position.x = randf_range(-0.05, 0.05)
	if grab_presses >= grab_need:
		_escape()


func _update_grab(delta: float) -> void:
	grab_left -= delta
	_hold_player()
	if not player_alive():
		_release_player()
		set_state("recover")
		return
	if grab_left <= 0.0:
		set_state("slam")
		_hit_done = false
		play("Slam", 0.08, 1.0, true)


func _update_slam() -> void:
	if not _hit_done:
		_hold_player()
		if state_t >= SLAM_HIT:
			_hit_done = true
			var p := find_player()
			var spot := global_position + facing() * 1.6
			spot.y = _ground_y
			_release_player(spot)
			if p:
				p.take_damage(SLAM_DAMAGE, facing(), 0.9, 1.0, true)
			EnemyFx.burst(get_parent(), spot, 1.8, Color(1.0, 0.5, 0.25))
			EnemyFx.shake(self, 0.5)
	if state_t >= 1.1:
		_leap_cd = randf_range(13.0, 16.0)
		set_state("recover")


func _escape() -> void:
	var p := find_player()
	var away := facing()
	_release_player(global_position + away * 2.4, away * 9.0)
	EnemyFx.popup(get_parent(), global_position + Vector3.UP * 3.2, "Вырвался!", Color(0.7, 1.0, 0.6), 72)
	if p:
		EnemyFx.burst(get_parent(), p.global_position, 0.8, Color(0.7, 1.0, 0.6), Color(0.6, 0.6, 0.6))
	_leap_cd = randf_range(13.0, 16.0)
	set_state("dazed")
	play("Hurt", 0.05, 0.6, true)


## Держит героя в лапах: позиция между кистями.
func _hold_player() -> void:
	var p := find_player()
	if p == null or skeleton == null:
		return
	var hl := skeleton.find_bone("Hand_L")
	var hr := skeleton.find_bone("Hand_R")
	var a := skeleton.global_transform * skeleton.get_bone_global_pose(hl).origin
	var b := skeleton.global_transform * skeleton.get_bone_global_pose(hr).origin
	var hold := (a + b) * 0.5
	var pos := hold - Vector3.UP * 1.0
	pos.y = maxf(pos.y, _ground_y)
	if p.has_method("set_grab_position"):
		p.set_grab_position(pos, global_position)


func _release_player(at := Vector3.INF, push := Vector3.ZERO) -> void:
	if not grabbing:
		return
	grabbing = false
	var p := find_player()
	if p and p.has_method("end_grab"):
		p.end_grab(at, push)


# ------------------------------------------------------------------ 2-я фаза и мальки
func _start_roar() -> void:
	_pending_phase2 = false
	_invuln = true
	_hit_done = false
	set_state("roar")
	play("Summon", 0.1, 1.0, true)
	EnemyFx.shake(self, 0.3)


func _enter_phase2() -> void:
	phase = 2
	damage_taken_mult = PHASE2_DEFENSE
	base_tint = Color(1.05, 0.9, 0.92)
	apply_tint()
	_dive_cd = minf(_dive_cd, 4.0)
	# защита — едва заметная оболочка, мерцает по краю
	_shell = MeshInstance3D.new()
	var sph := SphereMesh.new()
	sph.radius = 1.0
	sph.height = 2.0
	_shell.mesh = sph
	var m := ShaderMaterial.new()
	m.shader = GLOW_SHADER
	m.set_shader_parameter("mode", 0)
	m.set_shader_parameter("color", Color(0.35, 0.6, 1.0))
	m.set_shader_parameter("intensity", 0.35)
	_shell.material_override = m
	_shell.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_shell.scale = Vector3(1.5, 1.9, 1.5)
	_shell.position.y = 1.7
	model.add_child(_shell)
	_shell.scale /= SCALE
	_shell.position /= SCALE
	EnemyFx.popup(get_parent(), global_position + Vector3.UP * 3.8, "Фаза 2", Color(1.0, 0.55, 0.3), 96)
	phase_changed.emit(2)


func _alive_fishlings() -> int:
	var n := 0
	for f in _fishlings:
		if is_instance_valid(f) and not f.dead:
			n += 1
	return n


func _summon(count: int) -> void:
	count = mini(count, MAX_FISHLINGS - _alive_fishlings())
	for i in count:
		var a := rotation.y + TAU * (float(i) + 0.5) / float(count)
		var pos := global_position + Vector3(sin(a), 0.0, cos(a)) * 2.4
		pos.y = _ground_y + 0.2
		var f := CharacterBody3D.new()
		f.set_script(FISHLING)
		f.name = "Fishling"
		get_parent().add_child(f)
		f.global_position = pos
		f.rotation.y = a
		_fishlings.append(f)
		var portal := EnemyFx.zone(get_parent(), 0.7, 1, Color(0.45, 0.2, 0.85))
		portal.global_position = Vector3(pos.x, _ground_y + 0.06, pos.z)
		var tw := portal.create_tween()
		tw.tween_interval(0.5)
		tw.tween_property(portal, "scale", Vector3.ONE * 0.05, 0.25)
		tw.tween_callback(portal.queue_free)
	_fishlings = _fishlings.filter(func(f): return is_instance_valid(f))
