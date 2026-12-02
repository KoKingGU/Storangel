extends SceneTree
## Проверка границ карты: бот-персонаж бегает по карте и упирается в края.
##
##   godot --headless -s res://tools/check_map_bounds.gd
##   godot --headless -s res://tools/check_map_bounds.gd -- --no-walls   (контроль: без стен бот обязан падать)
##
## Часть 1. Со стенами, страховка выключена: бот много раз бежит к случайным точкам (в том числе далеко
##          за краем карты), прижимается к стенам и скользит вдоль них. Падать нельзя ни разу.
## Часть 2. Без стен, страховка включена: бот бежит с острова в бездну и должен вернуться на землю.
## При ошибке скрипт завершается с кодом 1.

const DT := 1.0 / 60.0
const FALL_LIMIT := -2.0      ## ниже — упал (самый низкий пол карты, русло реки, около −1 м)
const RUNS := 400             ## сколько раз бот выбирает новую цель
const RUN_SECONDS := 14.0
const SEED := 20260312

var _frames := 0
var _scene: Node
var _world: Node3D
var _player: CharacterBody3D
var _spawn := Vector3.ZERO


func _init() -> void:
	_scene = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	root.add_child(_scene)
	_world = _scene.get_node("Game/Viewport/World")
	_player = _world.get_node("Player")


var _ok := true


func _physics_process(_delta: float) -> bool:
	_frames += 1
	if _frames == 10:  # даём сцене собраться (main.gd двигает игрока на точку появления)
		var spawn_node := _world.find_child("PlayerSpawn", true, false) as Node3D
		_spawn = (spawn_node.global_position if spawn_node else _player.global_position) + Vector3.UP * 0.5
		_player.set_physics_process(false)
		_player.camera_rig = null  # управление без поворота камеры: вход -> мировое направление
		if "--no-walls" in OS.get_cmdline_user_args():
			var b := _world.get_node_or_null("MapBounds")
			if b:
				_world.remove_child(b)
				b.free()
		_ok = _check_walls()
	elif _frames == 12:
		# Стены убираем и ждём пару тиков физики, чтобы удаление точно применилось.
		var bounds := _world.get_node_or_null("MapBounds")
		if bounds:
			_world.remove_child(bounds)
			bounds.free()
	elif _frames == 16:
		_ok = _check_respawn() and _ok
		print("ИТОГ: ", "всё в порядке" if _ok else "ЕСТЬ ОШИБКИ")
		quit(0 if _ok else 1)
	return false


func _drive(dir: Vector2) -> void:
	Input.action_release("move_left")
	Input.action_release("move_right")
	Input.action_release("move_forward")
	Input.action_release("move_back")
	if dir.x > 0.0:
		Input.action_press("move_right", dir.x)
	elif dir.x < 0.0:
		Input.action_press("move_left", -dir.x)
	if dir.y > 0.0:
		Input.action_press("move_back", dir.y)
	elif dir.y < 0.0:
		Input.action_press("move_forward", -dir.y)


func _place(p: Vector3) -> void:
	_player.global_position = p
	_player.velocity = Vector3.ZERO


## Путь по настоящим местам: поляна -> мостик через реку -> дорожка -> лестница -> арена и обратно.
## Стены не должны мешать ходить там, где ходить можно.
const ROUTE := [
	Vector3(10, 0, -0.8), Vector3(20, 0.9, -0.8), Vector3(27, 0, 3.0), Vector3(43, 0, 3.0),
	Vector3(43, 2.5, -6.0), Vector3(36, 2.5, -14.0), Vector3(46, 2.5, -18.0),
	Vector3(43, 2.5, -6.0), Vector3(43, 0, 3.0), Vector3(27, 0, 3.0), Vector3(10, 0, -0.8),
]

var _rng := RandomNumberGenerator.new()
var _falls := 0
var _min_y := INF
var _visited := {}
var _reached_bridge := false
var _reached_arena := false


## Идёт к цели по прямой, обходя препятствия. Возвращает true, если дошёл (с точностью 1.5 м).
func _walk_to(target: Vector3, seconds: float) -> bool:
	var avoid := 0       # сколько тиков ещё обходим препятствие
	var avoid_dir := Vector2.ZERO
	var last := Vector2(_player.global_position.x, _player.global_position.z)
	for tick in int(seconds / DT):
		var pos2 := Vector2(_player.global_position.x, _player.global_position.z)
		var to := Vector2(target.x, target.z) - pos2
		if to.length() < 1.5:
			return true
		# Застрял (почти не двигается за полсекунды) — идём в случайную сторону секунду.
		if tick % 30 == 0:
			if tick > 0 and pos2.distance_to(last) < 0.5:
				avoid = 60
				avoid_dir = to.normalized().rotated(_rng.randf_range(-2.6, 2.6))
			last = pos2
		var dir := to.normalized()
		if avoid > 0:
			avoid -= 1
			dir = avoid_dir
		_drive(dir)
		_player._physics_process(DT)
		var p := _player.global_position
		_min_y = minf(_min_y, p.y)
		_visited[Vector2i(floori(p.x), floori(p.z))] = true
		if p.x > 36.0 and p.y > 1.5:
			_reached_arena = true
		if p.x > 17.0 and p.x < 23.0 and p.z > -2.0 and p.z < 0.2 and p.y > 0.3:
			_reached_bridge = true
		if p.y < FALL_LIMIT:
			_falls += 1
			print("  УПАЛ: цель %s, место %s" % [target, p])
			_place(_spawn)
			return false
	return false


func _check_walls() -> bool:
	print("--- Часть 1: стены (страховка выключена)")
	_player.respawn_enabled = false
	_place(_spawn)
	_rng.seed = SEED
	# 1a. Настоящий маршрут: через мостик в арену и обратно.
	var route_ok := true
	for i in ROUTE.size():
		var t: Vector3 = ROUTE[i]
		if not _walk_to(t, 40.0):
			print("  маршрут: не дошёл до точки %d %s, сейчас %s" % [i, t, _player.global_position])
			route_ok = false
			break
	print("  маршрут поляна -> мостик -> арена -> обратно: %s" % ("пройден" if route_ok else "НЕ ПРОЙДЕН"))
	# 1b. Случайные цели, в том числе далеко за краем: бот упирается в стены и скользит вдоль них.
	for run in RUNS:
		var target: Vector3
		match run % 4:
			0:
				target = Vector3(_rng.randf_range(-60, 80), 0, _rng.randf_range(-60, 60))
			1:
				target = Vector3(_rng.randf_range(20, 56), 0, _rng.randf_range(-30, 12))
			2:
				target = Vector3(_rng.randf_range(-45, 35), 0, _rng.randf_range(-45, 45))
			_:
				target = Vector3(_rng.randf_range(25, 70), 0, _rng.randf_range(-26, 14))
		_walk_to(target, RUN_SECONDS)
		if run % 50 == 49:  # время от времени возвращаем на поляну, чтобы пройти вокруг всего острова
			_place(_spawn)
	_drive(Vector2.ZERO)
	print("  заходов %d, посещено клеток 1×1 м: %d, самая низкая точка: %.2f м" % [RUNS, _visited.size(), _min_y])
	print("  был на мостике: %s, на арене: %s" % [_reached_bridge, _reached_arena])
	var ok := _falls == 0 and route_ok and _reached_arena and _reached_bridge
	print("  падений: %d -> %s" % [_falls, "OK" if ok else "ОШИБКА"])
	return ok


func _check_respawn() -> bool:
	print("--- Часть 2: страховка (стен нет)")
	_player.respawn_enabled = true
	_place(_spawn)
	var emitted := [0]
	_player.fell_off_map.connect(func(): emitted[0] += 1)
	# Старт у края острова и бег прямо в бездну: запад, север, юг, восток (в промежуток перед ареной).
	var cases := [
		[Vector3(-24, 0.5, 0), Vector2(-1, 0)],
		[Vector3(0, 0.5, -26), Vector2(0, -1)],
		[Vector3(0, 0.5, 24), Vector2(0, 1)],
		[Vector3(26, 0.5, -6), Vector2(1, 0)],
		[Vector3(-20, 0.5, 20), Vector2(-1, 1)],
	]
	var ok := true
	for c in cases:
		_place(c[0])
		emitted[0] = 0
		_drive(Vector2.ZERO)
		for _s in 90:  # постоять: запоминается безопасная точка
			_player._physics_process(DT)
		var start_pos := _player.global_position
		var fell_before: int = emitted[0]
		_drive((c[1] as Vector2).normalized())
		for _s in int(12.0 / DT):
			_player._physics_process(DT)
			if emitted[0] > fell_before:
				break
		_drive(Vector2.ZERO)
		for _s in 90:
			_player._physics_process(DT)
		var p := _player.global_position
		var back: bool = emitted[0] > fell_before and p.y > FALL_LIMIT and _player.is_on_floor()
		print("  старт %s -> %s: страховка сработала и персонаж на земле: %s, позиция после: %s" % [start_pos, c[1], back, p])
		ok = ok and back
	print("  -> %s" % ("OK" if ok else "ОШИБКА"))
	return ok
