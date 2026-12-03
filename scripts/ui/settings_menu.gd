extends Control
## Экран настроек: вкладки «Звук», «Экран», «Управление». Окно стоит в левой части экрана,
## как и главное меню. Всё сохраняется сразу (Settings, user://settings.cfg).
## Esc или «Назад» — вернуться туда, откуда открыли.

signal closed

const OVERLAY := preload("res://shaders/menu_overlay.gdshader")
const TABS := ["Звук", "Экран", "Управление"]

var _overlay: ColorRect
var _frame: OrnateFrame
var _tab_buttons: Array[OrnateButton] = []
var _pages: Array[Control] = []
var _tab := 0
var _rebinding := ""  # действие, для которого ждём клавишу
var _key_buttons := {}
var _master: OrnateControls.GemSlider
var _sfx: OrnateControls.GemSlider
var _master_val: Label
var _sfx_val: Label
var _fullscreen: OrnateControls.GemToggle
var _shake: OrnateControls.GemToggle
var _controls_hint: OrnateControls.GemToggle
var _fps: OrnateControls.GemToggle
var _back: OrnateButton


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	theme = Ornate.make_theme()

	_overlay = ColorRect.new()
	_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mat := ShaderMaterial.new()
	mat.shader = OVERLAY
	mat.set_shader_parameter("right_dark", 0.35)
	_overlay.material = mat
	add_child(_overlay)

	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_LEFT_WIDE)
	margin.add_theme_constant_override("margin_left", 40)
	margin.add_theme_constant_override("margin_top", 30)
	margin.add_theme_constant_override("margin_bottom", 30)
	margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(margin)
	var center := VBoxContainer.new()
	center.alignment = BoxContainer.ALIGNMENT_CENTER
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	margin.add_child(center)

	_frame = OrnateFrame.new()
	_frame.title = "Настройки"
	_frame.custom_minimum_size = Vector2(640, 0)
	center.add_child(_frame)

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 14)
	_frame.add_child(col)

	var tabs := HBoxContainer.new()
	tabs.alignment = BoxContainer.ALIGNMENT_CENTER
	tabs.add_theme_constant_override("separation", 0)
	col.add_child(tabs)
	for i in TABS.size():
		var b := OrnateButton.new()
		b.big = false
		b.text = TABS[i]
		b.font_size = 22
		b.custom_minimum_size = Vector2(178, 50)
		b.pressed.connect(_show_tab.bind(i))
		tabs.add_child(b)
		_tab_buttons.append(b)

	var pages := Control.new()
	pages.custom_minimum_size = Vector2(540, 400)
	col.add_child(pages)
	_pages = [_build_audio(), _build_screen(), _build_controls()]
	for p in _pages:
		p.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		pages.add_child(p)

	var bottom := HBoxContainer.new()
	bottom.alignment = BoxContainer.ALIGNMENT_CENTER
	bottom.add_theme_constant_override("separation", 16)
	col.add_child(bottom)
	var reset := OrnateButton.new()
	reset.big = false
	reset.text = "Сбросить всё"
	reset.font_size = 22
	reset.custom_minimum_size = Vector2(210, 50)
	reset.pressed.connect(func(): Settings.reset_all())
	bottom.add_child(reset)
	_back = OrnateButton.new()
	_back.big = false
	_back.text = "Назад"
	_back.font_size = 22
	_back.custom_minimum_size = Vector2(210, 50)
	_back.pressed.connect(close)
	bottom.add_child(_back)

	Settings.changed.connect(_sync)
	resized.connect(func():
		if size.y > 0.0:
			mat.set_shader_parameter("aspect", size.x / size.y)
			mat.set_shader_parameter("panel_end", clampf(760.0 / size.x, 0.35, 0.85)))
	visible = false


func open(tab := 0) -> void:
	visible = true
	_rebinding = ""
	_sync()
	_fullscreen.set_pressed_no_signal(Settings.is_fullscreen())
	_fullscreen.queue_redraw()
	_show_tab(tab, true)


func close() -> void:
	if not visible:
		return
	_rebinding = ""
	visible = false
	closed.emit()


func _show_tab(i: int, focus := false) -> void:
	_tab = i
	for j in _pages.size():
		_pages[j].visible = j == i
		_tab_buttons[j].selected = j == i
	if focus:
		_tab_buttons[i].grab_focus.call_deferred()


# --- Страницы ---

func _row(parent: Control, text: String, control: Control, value_label: Label = null) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	var l := Ornate.label(text, 24)
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(l)
	row.add_child(control)
	if value_label:
		value_label.custom_minimum_size.x = 64
		value_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		value_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		row.add_child(value_label)
	parent.add_child(row)


func _page() -> VBoxContainer:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	return v


func _note(parent: Control, text: String) -> void:
	var n := Ornate.label(text, 18, Color(0.85, 0.95, 0.95, 0.6))
	n.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	n.custom_minimum_size.x = 520
	parent.add_child(n)


func _build_audio() -> Control:
	var v := _page()
	_master = OrnateControls.GemSlider.new()
	_master_val = Ornate.label("", 22, Ornate.GOLD_LIGHT)
	_master.value_changed.connect(func(x): Settings.set_value("master_volume", x))
	_row(v, "Общая громкость", _master, _master_val)
	_sfx = OrnateControls.GemSlider.new()
	_sfx_val = Ornate.label("", 22, Ornate.GOLD_LIGHT)
	_sfx.value_changed.connect(func(x): Settings.set_value("sfx_volume", x))
	_row(v, "Эффекты и меню", _sfx, _sfx_val)
	_note(v, "← → — точная настройка, когда ползунок выбран.")
	return v


func _build_screen() -> Control:
	var v := _page()
	_fullscreen = OrnateControls.GemToggle.new()
	_fullscreen.toggled.connect(func(on): Settings.set_fullscreen(on))
	_row(v, "Полноэкранный режим", _fullscreen)
	_shake = OrnateControls.GemToggle.new()
	_shake.toggled.connect(func(on): Settings.set_value("camera_shake", on))
	_row(v, "Тряска камеры от ударов", _shake)
	_controls_hint = OrnateControls.GemToggle.new()
	_controls_hint.toggled.connect(func(on): Settings.set_value("show_controls", on))
	_row(v, "Подсказка управления на экране", _controls_hint)
	_fps = OrnateControls.GemToggle.new()
	_fps.toggled.connect(func(on): Settings.set_value("show_fps", on))
	_row(v, "Счётчик FPS (F3)", _fps)
	_note(v, "В браузере полноэкранный режим также выключается клавишей Esc.")
	return v


func _build_controls() -> Control:
	var v := _page()
	v.add_theme_constant_override("separation", 4)
	for a in Settings.REBINDABLE:
		var b := OrnateButton.new()
		b.big = false
		b.font_size = 22
		b.custom_minimum_size = Vector2(170, 44)
		b.pressed.connect(_start_rebind.bind(a.action))
		_key_buttons[a.action] = b
		_row(v, a.name, b)
	_note(v, "Нажми на кнопку и затем новую клавишу (Esc — отмена). Стрелки, ЛКМ (удар), ПКМ (захват), "
		+ "C (сменить героя), F3 и Esc (пауза) работают всегда.")
	return v


func _start_rebind(action: String) -> void:
	_rebinding = action
	_sync()


func _sync() -> void:
	if _master == null:
		return
	_master.set_value_no_signal(Settings.master_volume)
	_sfx.set_value_no_signal(Settings.sfx_volume)
	_master.queue_redraw()
	_sfx.queue_redraw()
	_master_val.text = "%d%%" % roundi(Settings.master_volume * 100.0)
	_sfx_val.text = "%d%%" % roundi(Settings.sfx_volume * 100.0)
	_shake.set_pressed_no_signal(Settings.camera_shake)
	_controls_hint.set_pressed_no_signal(Settings.show_controls)
	_fps.set_pressed_no_signal(Settings.show_fps)
	for a in Settings.REBINDABLE:
		var b: OrnateButton = _key_buttons[a.action]
		b.selected = _rebinding == a.action
		b.text = "Нажми клавишу…" if _rebinding == a.action else Settings.key_name(Settings.primary_key(a.action))
		b.font_size = 18 if _rebinding == a.action else 22


func _input(event: InputEvent) -> void:
	# Ожидание новой клавиши перехватываем раньше всех (иначе Enter/стрелки уйдут в навигацию по меню).
	if not visible or _rebinding == "":
		return
	if event is InputEventKey and event.pressed and not event.echo:
		var kc: int = event.physical_keycode if event.physical_keycode != 0 else event.keycode
		if kc != KEY_ESCAPE and kc not in [KEY_C, KEY_F3]:
			Settings.rebind(_rebinding, kc)
			Settings.play_ui(&"click")
		else:
			Settings.play_ui(&"back")
		_rebinding = ""
		_sync()
		get_viewport().set_input_as_handled()


func _unhandled_input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		match event.physical_keycode:
			KEY_ESCAPE:
				Settings.play_ui(&"back")
				close()
			KEY_Q, KEY_PAGEUP:
				_show_tab(posmod(_tab - 1, TABS.size()), true)
			KEY_E, KEY_PAGEDOWN:
				_show_tab(posmod(_tab + 1, TABS.size()), true)
			_:
				return
		get_viewport().set_input_as_handled()
