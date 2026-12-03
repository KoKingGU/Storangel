extends Node
## Настройки игры (автозагрузка Settings): громкость, экран, управление.
## Хранятся в user://settings.cfg — том же файле, где запоминается выбранный герой (в браузере — между запусками).
##
## Звук идёт через шины Master и SFX (эффекты и звуки меню); музыкальной шины пока нет, потому что нет музыки.

signal changed

const PATH := "user://settings.cfg"

## Действия, которые можно переназначить в настройках (основная клавиша; стрелки и мышь остаются как были).
const REBINDABLE := [
	{"action": "move_forward", "name": "Вперёд"},
	{"action": "move_back", "name": "Назад"},
	{"action": "move_left", "name": "Влево"},
	{"action": "move_right", "name": "Вправо"},
	{"action": "attack", "name": "Удар"},
	{"action": "lock_target", "name": "Захват цели"},
	{"action": "interact", "name": "Действие (сундук, круг)"},
]

const UI_SOUNDS := {
	&"hover": preload("res://assets/ui/sounds/hover.wav"),
	&"click": preload("res://assets/ui/sounds/click.wav"),
	&"back": preload("res://assets/ui/sounds/back.wav"),
}

var master_volume := 0.8
var sfx_volume := 0.8
var camera_shake := true
var show_controls := true
var show_fps := false

var _default_keys := {}  # действие -> physical keycode из project.godot
var _players: Array[AudioStreamPlayer] = []
var _next_player := 0
var _muted_until_ready := true


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	if AudioServer.get_bus_index("SFX") < 0:
		AudioServer.add_bus()
		var i := AudioServer.bus_count - 1
		AudioServer.set_bus_name(i, "SFX")
		AudioServer.set_bus_send(i, "Master")
	for a in REBINDABLE:
		_default_keys[a.action] = primary_key(a.action)
	for i in 4:
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		add_child(p)
		_players.append(p)
	load_settings()
	apply()
	# Звук фокуса при первом показе меню не играем.
	await get_tree().create_timer(0.3).timeout
	_muted_until_ready = false


func load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(PATH) != OK:
		return
	master_volume = clampf(float(cfg.get_value("audio", "master", master_volume)), 0.0, 1.0)
	sfx_volume = clampf(float(cfg.get_value("audio", "sfx", sfx_volume)), 0.0, 1.0)
	camera_shake = bool(cfg.get_value("screen", "camera_shake", camera_shake))
	show_controls = bool(cfg.get_value("screen", "show_controls", show_controls))
	show_fps = bool(cfg.get_value("screen", "show_fps", show_fps))
	for a in REBINDABLE:
		var kc := int(cfg.get_value("keys", a.action, 0))
		if kc != 0:
			_set_primary_key(a.action, kc)


func save() -> void:
	var cfg := ConfigFile.new()
	cfg.load(PATH)  # сохраняем и выбор героя, который лежит в этом же файле
	cfg.set_value("audio", "master", master_volume)
	cfg.set_value("audio", "sfx", sfx_volume)
	cfg.set_value("screen", "camera_shake", camera_shake)
	cfg.set_value("screen", "show_controls", show_controls)
	cfg.set_value("screen", "show_fps", show_fps)
	for a in REBINDABLE:
		cfg.set_value("keys", a.action, primary_key(a.action))
	cfg.save(PATH)


## Применяет громкость и сообщает интерфейсу, что настройки поменялись.
func apply() -> void:
	_set_volume("Master", master_volume)
	_set_volume("SFX", sfx_volume)
	changed.emit()


func set_value(key: String, value) -> void:
	set(key, value)
	apply()
	save()


func _set_volume(bus: String, v: float) -> void:
	var i := AudioServer.get_bus_index(bus)
	if i < 0:
		return
	AudioServer.set_bus_mute(i, v <= 0.001)
	AudioServer.set_bus_volume_db(i, linear_to_db(maxf(v, 0.001)))


# --- Полноэкранный режим (в браузере не запоминается: его можно включить только по нажатию) ---

func is_fullscreen() -> bool:
	var m := DisplayServer.window_get_mode()
	return m == DisplayServer.WINDOW_MODE_FULLSCREEN or m == DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN


func set_fullscreen(on: bool) -> void:
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if on else DisplayServer.WINDOW_MODE_WINDOWED)
	changed.emit()


# --- Клавиши ---

func primary_key(action: String) -> int:
	for e in InputMap.action_get_events(action):
		if e is InputEventKey:
			var k := e as InputEventKey
			return k.physical_keycode if k.physical_keycode != 0 else k.keycode
	return 0


func key_name(kc: int) -> String:
	if kc == 0:
		return "—"
	var s := OS.get_keycode_string(kc)
	match s:
		"Space": return "Пробел"
		"Tab": return "Tab"
		"Escape": return "Esc"
		"Up": return "↑"
		"Down": return "↓"
		"Left": return "←"
		"Right": return "→"
	return s


## Ставит новую основную клавишу. Если она была основной у другого действия, клавиши меняются местами.
func rebind(action: String, kc: int) -> void:
	var old := primary_key(action)
	for a in REBINDABLE:
		if a.action == action:
			continue
		if primary_key(a.action) == kc:
			_set_primary_key(a.action, old)
		else:
			# Если клавиша была запасной у другого действия (например, стрелка), убираем её оттуда.
			for e in InputMap.action_get_events(a.action):
				if e is InputEventKey and (e as InputEventKey).physical_keycode == kc:
					InputMap.action_erase_event(a.action, e)
	_set_primary_key(action, kc)
	save()
	changed.emit()


func reset_keys() -> void:
	for a in REBINDABLE:
		_set_primary_key(a.action, int(_default_keys[a.action]))
	save()
	changed.emit()


func reset_all() -> void:
	master_volume = 0.8
	sfx_volume = 0.8
	camera_shake = true
	show_controls = true
	show_fps = false
	reset_keys()
	apply()
	save()


func _set_primary_key(action: String, kc: int) -> void:
	if not InputMap.has_action(action):
		return
	var events := InputMap.action_get_events(action)
	for e in events:
		if e is InputEventKey:
			InputMap.action_erase_event(action, e)
	var first := true
	var ev := InputEventKey.new()
	ev.physical_keycode = kc as Key
	InputMap.action_add_event(action, ev)
	# Остальные клавиши (стрелки и т. п.) возвращаем после основной, без повтора новой.
	for e in events:
		if e is InputEventKey:
			if first:
				first = false
				continue
			var k := e as InputEventKey
			if k.physical_keycode != kc:
				InputMap.action_add_event(action, e)


# --- Звуки меню ---

func play_ui(name: StringName) -> void:
	if _muted_until_ready or not UI_SOUNDS.has(name):
		return
	var p := _players[_next_player]
	_next_player = (_next_player + 1) % _players.size()
	p.stream = UI_SOUNDS[name]
	p.pitch_scale = randf_range(0.97, 1.03)
	p.volume_db = -4.0 if name == &"hover" else 0.0
	p.play()
