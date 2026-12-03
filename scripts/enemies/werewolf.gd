extends Enemy
## Синий оборотень — сильный враг (модель assets/enemies/werewolf, исходник art_source/enemies/build_werewolf.py).
## Ходит на задних лапах, быстрее обычных волков, здоровья втрое больше.
## Атаки — режущие удары когтями: правой, левой и иногда третий — двумя лапами сверху (сильнее, чуть оглушает).
## Обычные удары его не сбивают, только тяжёлые (добивание комбо).

const MODEL := preload("res://assets/enemies/werewolf/Werewolf.glb")

const CLAW_RANGE := 2.3
## [анимация, момент удара (с), длина (с), урон мин-макс, дальность, оглушение]
const COMBO := [
	["Claw1", 0.3, 0.5, Vector2(10, 13), 2.6, 0.0],
	["Claw2", 0.3, 0.5, Vector2(10, 13), 2.6, 0.0],
	["Claw3", 0.5, 0.95, Vector2(16, 20), 2.9, 0.25],
]
const COMBO_CD := 1.3
const LUNGE_SPEED := 4.0         # шаг вперёд во время удара

var _cd := 0.6
var _step := 0
var _hit_done := false
var _stagger := 0.0


func _ready() -> void:
	max_hp = 180.0
	move_speed = 5.6
	turn_speed = 9.0
	display_name = "Оборотень"
	body_radius = 0.55
	bar_height = 2.45
	setup_body(MODEL, 1.0, 0.45, 2.1)
	set_state("idle")


func knockback_amount(heavy: bool) -> float:
	return 2.0 if heavy else 0.4


func _physics_process(delta: float) -> void:
	if dead:
		move(Vector3.ZERO, delta)
		return
	check_fall()
	state_t += delta
	_cd -= delta
	_stagger -= delta
	var to := to_player()
	var dist := to.length()
	var dir := to / dist if dist > 0.01 else facing()
	var want := Vector3.ZERO
	match state:
		"idle":
			play("Idle")
			if player_alive() and dist < aggro_range:
				set_state("chase")
		"chase":
			if not player_alive():
				set_state("idle")
			elif _stagger > 0.0:
				pass
			elif dist <= CLAW_RANGE and _cd <= 0.0:
				_step = 0
				_start_claw()
			else:
				face(dir, delta)
				if dist > CLAW_RANGE * 0.7:
					want = facing() * move_speed
					play("Run", 0.15, clampf(velocity.length() / 5.0, 0.7, 1.4))
				else:
					play("Idle", 0.2)
		"claw":
			var c: Array = COMBO[_step]
			if state_t < float(c[1]):
				face(dir, delta, 6.0)
			if state_t > float(c[1]) - 0.12 and state_t < float(c[1]) + 0.05:
				want = facing() * LUNGE_SPEED
			if not _hit_done and state_t >= float(c[1]):
				_hit_done = true
				var dmg: Vector2 = c[3]
				hit_player(randf_range(dmg.x, dmg.y), float(c[4]), 0.1, float(c[5]), 4.5 if _step == 2 else 3.0)
			if state_t >= float(c[2]):
				# дальше по комбо: 1 → 2 → (иногда) 3, если герой всё ещё рядом
				var next := _step + 1
				if next < COMBO.size() and (next < 2 or randf() < 0.45) and dist < CLAW_RANGE + 1.2 \
						and player_alive():
					_step = next
					_start_claw()
				else:
					_cd = COMBO_CD + randf_range(0.0, 0.6)
					set_state("recover")
		"recover":
			play("Idle", 0.25)
			face(dir, delta, 4.0)
			if state_t >= 0.45:
				set_state("chase")
	move(want, delta)


func _start_claw() -> void:
	set_state("claw")
	_hit_done = false
	play(str(COMBO[_step][0]), 0.08, 1.0, true)


func on_hit(_amount: float, heavy: bool) -> void:
	if state == "idle":
		set_state("chase")
	if heavy:
		_stagger = 0.45
		_cd = maxf(_cd, 0.5)
		set_state("chase")
		play("Hurt", 0.05, 1.0, true)
