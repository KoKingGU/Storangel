extends Enemy
## Белый волк — обычный враг (модель assets/enemies/wolf, исходник art_source/enemies/build_wolf.py).
## Атаки:
##  - укус пастью вблизи;
##  - рывок: небольшая задержка (присед, под волком мигает линия прыжка), затем прыжок на героя —
##    урон и совсем короткое оглушение.

const MODEL := preload("res://assets/enemies/wolf/Wolf.glb")

const BITE_RANGE := 1.9
const BITE_DAMAGE := Vector2(6, 8)
const BITE_TIME := 0.3          # момент укуса в анимации Bite
const BITE_CD := 1.4
const LUNGE_MIN := 3.2           # с какого расстояния прыгает
const LUNGE_MAX := 7.5
const LUNGE_WINDUP := 0.55       # задержка перед прыжком
const LUNGE_SPEED := 12.0
const LUNGE_TIME := 0.42
const LUNGE_DAMAGE := Vector2(11, 13)
const LUNGE_STUN := 0.3          # оглушение героя (очень маленькое)
const LUNGE_CD := 4.0

var _bite_cd := 0.0
var _lunge_cd := 1.5
var _lunge_dir := Vector3.ZERO
var _hit_done := false
var _stagger := 0.0


func _ready() -> void:
	max_hp = 60.0
	move_speed = 4.6
	display_name = "Белый волк"
	body_radius = 0.55
	bar_height = 1.55
	setup_body(MODEL, 1.0, 0.45, 1.0)
	_lunge_cd = randf_range(0.8, 2.5)
	set_state("idle")


func _physics_process(delta: float) -> void:
	if dead:
		move(Vector3.ZERO, delta)
		return
	check_fall()
	state_t += delta
	_bite_cd -= delta
	_lunge_cd -= delta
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
				play("Hurt", 0.05)
			elif dist <= BITE_RANGE and _bite_cd <= 0.0:
				set_state("bite")
				_hit_done = false
				play("Bite", 0.08, 1.0, true)
			elif dist >= LUNGE_MIN and dist <= LUNGE_MAX and _lunge_cd <= 0.0:
				set_state("crouch")
				play("Crouch", 0.1, 1.0, true)
				EnemyFx.popup(get_parent(), global_position + Vector3.UP * 1.9, "!", Color(1.0, 0.6, 0.2), 96)
			else:
				face(dir, delta)
				if dist > BITE_RANGE * 0.75:
					want = facing() * move_speed
					play("Run", 0.15, clampf(velocity.length() / 4.6, 0.6, 1.4))
				else:
					play("Idle")
		"bite":
			face(dir, delta, 5.0)
			if not _hit_done and state_t >= BITE_TIME:
				_hit_done = true
				hit_player(randf_range(BITE_DAMAGE.x, BITE_DAMAGE.y), BITE_RANGE + 0.3, 0.2, 0.0, 3.0)
			if state_t >= 0.55:
				_bite_cd = BITE_CD
				set_state("chase")
		"crouch":
			# небольшая задержка перед прыжком: волк приседает и целится
			face(dir, delta, 10.0)
			if state_t >= LUNGE_WINDUP:
				_lunge_dir = dir
				rotation.y = atan2(dir.x, dir.z)
				_hit_done = false
				velocity.y = 3.0
				set_state("leap")
				play("Leap", 0.05, 1.0, true)
		"leap":
			want = _lunge_dir * LUNGE_SPEED
			velocity.x = want.x
			velocity.z = want.z
			if not _hit_done and dist < 1.4:
				_hit_done = true
				hit_player(randf_range(LUNGE_DAMAGE.x, LUNGE_DAMAGE.y), 1.6, -1.0, LUNGE_STUN, 6.0)
			if state_t >= LUNGE_TIME:
				_lunge_cd = LUNGE_CD + randf_range(0.0, 1.5)
				set_state("recover")
		"recover":
			play("Idle", 0.2)
			if state_t >= 0.5:
				set_state("chase")
	move(want, delta, 60.0 if state == "leap" else 30.0)


func on_hit(_amount: float, heavy: bool) -> void:
	# Удар сбивает приседание перед прыжком; в прыжке волка не остановить.
	if state == "leap":
		return
	if state == "crouch" or heavy or state == "chase":
		_stagger = 0.25 if not heavy else 0.45
		_lunge_cd = maxf(_lunge_cd, 1.0)
		set_state("chase")
		play("Hurt", 0.05, 1.0, true)
	if state == "idle":
		set_state("chase")
