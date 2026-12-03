extends Enemy
## Малёк — маленькая рыбка на ножках, её призывает босс во 2-й фазе
## (модель assets/enemies/fishling, исходник art_source/enemies/build_fishling.py).
## Бежит к герою и, оказавшись рядом, замирает на миг (задержка перед прыжком), потом прыгает и кусает.
## Здоровья 1 — умирает от любого удара.

const MODEL := preload("res://assets/enemies/fishling/Fishling.glb")

const JUMP_RANGE := 2.6
const WINDUP := 0.45
const LEAP_SPEED := 8.0
const LEAP_TIME := 0.35
const BITE_DAMAGE := Vector2(4, 6)

var _dir := Vector3.ZERO
var _hit_done := false
var _cd := 0.0


func _ready() -> void:
	max_hp = 1.0
	move_speed = 5.0 + randf_range(-0.4, 0.4)
	turn_speed = 12.0
	display_name = "Малёк"
	body_radius = 0.3
	bar_height = 0.0
	aggro_range = 40.0
	setup_body(MODEL, 1.15, 0.22, 0.55)
	set_state("spawn")


func aim_point() -> Vector3:
	return global_position + Vector3.UP * 0.4


func _physics_process(delta: float) -> void:
	if dead:
		move(Vector3.ZERO, delta)
		return
	check_fall()
	state_t += delta
	_cd -= delta
	var to := to_player()
	var dist := to.length()
	var dir := to / dist if dist > 0.01 else facing()
	var want := Vector3.ZERO
	match state:
		"spawn":
			play("Prep")
			face(dir, delta)
			if state_t > 0.5:
				set_state("chase")
		"chase":
			if not player_alive():
				play("Prep")
			elif dist <= JUMP_RANGE and _cd <= 0.0:
				set_state("prep")
				play("Prep", 0.05, 1.0, true)
			else:
				face(dir, delta)
				want = facing() * move_speed
				play("Run", 0.1, 1.2)
		"prep":
			face(dir, delta, 14.0)
			if state_t >= WINDUP:
				_dir = dir
				rotation.y = atan2(dir.x, dir.z)
				_hit_done = false
				velocity.y = 2.6
				set_state("leap")
				play("Leap", 0.05, 1.0, true)
		"leap":
			want = _dir * LEAP_SPEED
			velocity.x = want.x
			velocity.z = want.z
			if not _hit_done and dist < 0.9:
				_hit_done = true
				hit_player(randf_range(BITE_DAMAGE.x, BITE_DAMAGE.y), 1.1, -1.0, 0.0, 2.0)
			if state_t >= LEAP_TIME:
				_cd = 0.8
				set_state("chase")
	move(want, delta, 60.0 if state == "leap" else 30.0)


func die() -> void:
	super.die()
	EnemyFx.burst(get_parent(), global_position, 0.6, Color(1.0, 0.55, 0.2), Color(0.3, 0.65, 0.45))
