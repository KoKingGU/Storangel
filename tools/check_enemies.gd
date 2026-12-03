extends SceneTree
## Проверка врагов без окна: godot --headless -s res://tools/check_enemies.gd
## Переносит героя на испытательную площадку, запускает бои и проверяет механики:
## волки бьют героя, герой убивает врага, нырок босса (стоишь — получаешь урон, бежишь — уворачиваешься),
## захват (вырваться нажатиями / бросок об пол), 2-я фаза с защитой и мальками, смерть и возрождение героя.

var main: Node
var world: Node3D
var player: CharacterBody3D
var arena: Node3D
var fails := 0


func _init() -> void:
	main = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	_run.call_deferred()


func ok(cond: bool, what: String) -> void:
	print(("  OK   " if cond else "  FAIL ") + what)
	if not cond:
		fails += 1


func frames(n: int, each: Callable = Callable()) -> void:
	for i in n:
		if each.is_valid():
			each.call()
		await physics_frame


func _run() -> void:
	await frames(5)
	world = main.get_node("Game/Viewport/World")
	player = world.get_node("Player")
	arena = world.get_node("EnemyTestArena")
	main.get_node("UI/CharacterSelect").visible = false
	player.controls_enabled = true
	arena.enter()
	await frames(10)
	ok(player.global_position.distance_to(arena.CENTER) < 12.0, "герой на площадке")

	print("— волки")
	arena.start_wave(1)
	await frames(10)
	var wolves := get_nodes_in_group("enemies")
	ok(wolves.size() == 3, "3 волка (%d)" % wolves.size())
	await frames(60 * 6)
	ok(player.hp < player.max_hp, "волки ранили героя: hp %.0f" % player.hp)
	for w in get_nodes_in_group("enemies"):
		w.take_hit(30.0, Vector3.FORWARD)
		w.take_hit(30.0, Vector3.FORWARD)
	await frames(5)
	ok(get_nodes_in_group("targetable").filter(func(n): return n is Enemy).is_empty(), "волки убиты (60 урона каждому)")

	print("— оборотень")
	arena.start_wave(2)
	await frames(60 * 5)
	var ww: Enemy = get_first_node_in_group("enemies")
	ok(player.hp < player.max_hp, "оборотень ранил героя: hp %.0f" % player.hp)
	ww.take_hit(100.0)
	ok(not ww.dead, "оборотень жив после 100 урона (hp 180)")

	print("— босс: нырок, стоим на месте")
	arena.start_wave(4)
	await frames(3)
	var boss: Enemy = get_first_node_in_group("boss")
	boss._dive_cd = 0.0
	boss._leap_cd = 99.0
	boss._swipe_cd = 99.0
	player.global_position = arena.CENTER + Vector3(0, 0.3, 2)
	var hp0: float = player.hp
	var seen_under := false
	for i in 60 * 5:
		await physics_frame
		if boss.state == "under":
			seen_under = true
		if boss.state == "erupt":
			break
	ok(seen_under, "босс нырнул под землю")
	ok(boss.state == "erupt", "босс выскочил (%s)" % boss.state)
	await frames(2)
	ok(player.hp < hp0, "стоял на месте — урон от выскока: %.0f" % (hp0 - player.hp))
	await frames(60)
	ok(boss.global_position.y < arena.CENTER.y + 0.3, "после выскока босс на земле, а не на голове героя (y %.2f)" % boss.global_position.y)

	print("— босс: нырок, герой бежит")
	await frames(90)
	player.heal_full()
	boss._dive_cd = 0.0
	boss._swipe_cd = 99.0
	for i in 60 * 2:
		await physics_frame
		if boss.state == "under":
			break
	hp0 = player.hp
	var dirx := 1.0
	for i in 60 * 4:
		# бег 6 м/с по кругу внутри площадки
		var p := player.global_position + Vector3(dirx, 0, 0.0) * 6.0 / 60.0
		if absf(p.x - arena.CENTER.x) > 9.0:
			dirx = -dirx
		player.global_position = p
		await physics_frame
		if boss.state == "erupt":
			break
	await frames(2)
	ok(boss.state == "erupt" and player.hp == hp0, "бегущий герой увернулся (hp %.0f → %.0f)" % [hp0, player.hp])

	print("— босс: захват, вырываемся")
	await frames(90)
	boss._dive_cd = 99.0
	boss._leap_cd = 0.0
	boss._decide = 0.0
	player.global_position = boss.global_position + boss.facing() * 7.0 + Vector3.UP * 0.3
	var grabbed := false
	for i in 60 * 6:
		boss._decide = 0.0
		await physics_frame
		if player.is_grabbed():
			grabbed = true
			break
	ok(grabbed, "прыжок босса — герой в захвате")
	for i in 12:
		boss.struggle()
	await frames(2)
	ok(not player.is_grabbed() and boss.state == "dazed", "вырвался быстрыми нажатиями, босс оглушён (%s)" % boss.state)

	print("— босс: захват, не вырываемся")
	await frames(120)
	player.heal_full()
	boss._leap_cd = 0.0
	player.global_position = boss.global_position + boss.facing() * 7.0 + Vector3.UP * 0.3
	grabbed = false
	for i in 60 * 6:
		boss._decide = 0.0
		await physics_frame
		if player.is_grabbed():
			grabbed = true
			break
	hp0 = player.hp
	await frames(60 * 4)
	ok(grabbed and hp0 - player.hp >= 30.0, "бросок об пол: урон %.0f" % (hp0 - player.hp))

	print("— босс: 2-я фаза")
	player.heal_full()
	boss._leap_cd = 99.0
	boss._dive_cd = 99.0
	boss.take_hit(720.0)
	await frames(60 * 2)
	ok(boss.phase == 2, "2-я фаза")
	var hpb: float = boss.hp
	boss.take_hit(100.0)
	ok(absf((hpb - boss.hp) - 75.0) < 0.1, "защита: 100 урона → %.0f" % (hpb - boss.hp))
	await frames(60 * 2)
	var fish := get_nodes_in_group("enemies").filter(func(n): return n != boss and not n.dead)
	ok(fish.size() >= 3, "мальки призваны: %d" % fish.size())
	if fish.size() > 0:
		fish[0].take_hit(9.0)
		ok(fish[0].dead, "малёк умер от одного удара")

	print("— смерть и возрождение героя")
	player.take_damage(500.0, Vector3.FORWARD, 0.0, 0.0, true)
	ok(player.is_dead, "герой пал")
	await frames(60 * 4)
	ok(not player.is_dead and player.hp == player.max_hp, "герой встал с полным здоровьем")
	var boss2: Enemy = get_first_node_in_group("boss")
	ok(boss2 != null and boss2 != boss and boss2.hp == boss2.max_hp, "бой с боссом начался заново")

	print("— смерть босса")
	boss2.take_hit(5000.0)
	ok(boss2.dead, "босс повержен")
	arena.leave()
	await frames(10)
	ok(player.global_position.distance_to(arena.CENTER) > 50.0, "герой вернулся на поляну")
	print("ИТОГ: ", "всё работает" if fails == 0 else "%d проверок не прошли" % fails)
	quit(1 if fails > 0 else 0)
