extends Node3D
## Гримуар — оружие демоницы (assets/weapons/grimoire).
## Парит у её плеча: догоняет точку-якорь с задержкой, покачивается вверх-вниз и поворачивается (idle).
## cast(): книга раскрывается и выпускает кристальный огненный шар (scripts/fireball.gd).

const CLOSED := preload("res://assets/weapons/grimoire/Grimoire_Closed.glb")
const OPEN := preload("res://assets/weapons/grimoire/Grimoire_Open.glb")
const FIREBALL := preload("res://scripts/fireball.gd")

## Точка, за которой летит книга (узел у плеча героини).
var anchor: Node3D
@export var follow_sharpness := 7.0
@export var book_scale := 0.945   # +35% к исходным 0.7
## Idle: покачивание.
@export var bob_height := 0.07
@export var bob_period := 2.6
## Сколько книга остаётся раскрытой после выстрела (с).
@export var open_time := 0.5

var _visual: Node3D
var _closed: Node3D
var _open: Node3D
var _t := 0.0
var _open_left := 0.0
var _kick := 0.0   # короткий рывок-«отдача» при выстреле


func _ready() -> void:
	top_level = true
	_visual = Node3D.new()
	add_child(_visual)
	_closed = CLOSED.instantiate()
	_open = OPEN.instantiate()
	for book in [_closed, _open]:
		book.scale = Vector3.ONE * book_scale
		_visual.add_child(book)
	_open.visible = false
	if anchor:
		global_transform = anchor.global_transform


func _process(delta: float) -> void:
	_t += delta
	if anchor:
		var k := 1.0 - exp(-follow_sharpness * delta)
		var target := anchor.global_transform
		global_position = global_position.lerp(target.origin, k)
		global_basis = global_basis.slerp(target.basis.orthonormalized(), k)
	# Idle: книга стоит обложкой вперёд, наклонена к камере, плавно качается и чуть поворачивается.
	var bob := sin(_t * TAU / bob_period)
	_visual.position = Vector3(0.0, bob * bob_height, -_kick * 0.12)
	var tilt := deg_to_rad(35.0 if _open_left > 0.0 else 60.0)
	_visual.rotation = Vector3(tilt + sin(_t * 1.3) * 0.07, sin(_t * 0.8) * 0.18, sin(_t * 1.1) * 0.08)
	_kick = move_toward(_kick, 0.0, delta * 4.0)
	if _open_left > 0.0:
		_open_left -= delta
		if _open_left <= 0.0:
			_open.visible = false
			_closed.visible = true


## Выстрел: раскрыть книгу и выпустить огненный шар по направлению `facing`.
## `world` — куда добавить снаряд, `exclude` — тела, сквозь которые шар пролетает (сама героиня).
func cast(world: Node3D, facing: Vector3, exclude: Array[RID] = [], target: Node3D = null) -> void:
	_closed.visible = false
	_open.visible = true
	_open_left = open_time
	_kick = 1.0
	var ball: Node3D = FIREBALL.new()
	ball.direction = facing.normalized() if facing.length() > 0.1 else Vector3.FORWARD
	ball.exclude = exclude
	ball.target = target
	if target and target.has_method("aim_point"):
		var to: Vector3 = target.aim_point() - _visual.global_position
		if to.length() > 0.1:
			ball.direction = to.normalized()
	world.add_child(ball)
	ball.global_position = _visual.global_position + ball.direction * 0.35
