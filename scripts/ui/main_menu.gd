extends Control
## Главное меню (при запуске) и меню паузы (Esc в игре). Кнопки стоят столбцом в левой части экрана,
## справа видна живая сцена мира (в главном меню камера медленно облетает остров, см. menu_camera.gd).

signal play_pressed
signal settings_pressed(tab: int)
signal resume_pressed
signal change_hero_pressed
signal main_menu_pressed

const OVERLAY := preload("res://shaders/menu_overlay.gdshader")

enum Mode { MAIN, PAUSE }

var mode := Mode.MAIN
var _overlay: ColorRect
var _column: VBoxContainer
var _buttons: VBoxContainer
var _title_box: Control
var _subtitle: Label
var _fade := 0.0


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	theme = Ornate.make_theme()

	_overlay = ColorRect.new()
	_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mat := ShaderMaterial.new()
	mat.shader = OVERLAY
	_overlay.material = mat
	add_child(_overlay)

	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_LEFT_WIDE)
	margin.add_theme_constant_override("margin_left", 56)
	margin.add_theme_constant_override("margin_top", 40)
	margin.add_theme_constant_override("margin_bottom", 40)
	margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(margin)

	_column = VBoxContainer.new()
	_column.alignment = BoxContainer.ALIGNMENT_CENTER
	_column.add_theme_constant_override("separation", 6)
	_column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	margin.add_child(_column)

	_title_box = TitleEmblem.new()
	_column.add_child(_title_box)
	_subtitle = Ornate.label("", 24, Color(0.85, 0.96, 0.95, 0.85))
	_subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_subtitle.custom_minimum_size.x = 440
	_column.add_child(_subtitle)
	var gap := Control.new()
	gap.custom_minimum_size.y = 18
	_column.add_child(gap)

	_buttons = VBoxContainer.new()
	_buttons.add_theme_constant_override("separation", 2)
	_column.add_child(_buttons)

	var gap2 := Control.new()
	gap2.custom_minimum_size.y = 14
	_column.add_child(gap2)
	var hint := Ornate.label("↑ ↓ — выбор   ·   Enter — подтвердить", 18, Color(0.85, 0.95, 0.95, 0.55))
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hint.custom_minimum_size.x = 440
	_column.add_child(hint)

	resized.connect(_on_resized)
	_on_resized()


func open(m: Mode) -> void:
	mode = m
	for c in _buttons.get_children():
		c.queue_free()
		_buttons.remove_child(c)
	if mode == Mode.MAIN:
		_subtitle.text = "Поляна Первого Света"
		_add_button("Играть", 0, func(): play_pressed.emit())
		_add_button("Настройки", 1, func(): settings_pressed.emit(0))
		_add_button("Управление", 2, func(): settings_pressed.emit(2))
	else:
		_subtitle.text = "Пауза"
		_add_button("Продолжить", 0, func(): resume_pressed.emit())
		_add_button("Сменить героя", 1, func(): change_hero_pressed.emit())
		_add_button("Настройки", 3, func(): settings_pressed.emit(0))
		_add_button("Главное меню", 2, func(): main_menu_pressed.emit())
	var mat := _overlay.material as ShaderMaterial
	# В паузе сцена справа чуть темнее (игра стоит за меню).
	mat.set_shader_parameter("right_dark", 0.18 if mode == Mode.MAIN else 0.4)
	visible = true
	_fade = 0.0
	focus_first()


func focus_first() -> void:
	if _buttons.get_child_count() > 0:
		(_buttons.get_child(0) as Control).grab_focus.call_deferred()


func _add_button(text: String, ornament: int, cb: Callable) -> void:
	var b := OrnateButton.new()
	b.text = text
	b.ornament = ornament
	b.pressed.connect(cb)
	_buttons.add_child(b)


func _process(delta: float) -> void:
	if not visible:
		return
	if _fade < 1.0:
		_fade = minf(1.0, _fade + delta * 2.5)
		(_overlay.material as ShaderMaterial).set_shader_parameter("fade", _fade)
		_column.modulate.a = _fade


func _on_resized() -> void:
	if size.y > 0.0:
		(_overlay.material as ShaderMaterial).set_shader_parameter("aspect", size.x / size.y)
		# Ширина тёмной полосы — под столбец кнопок (~560 px), на узком экране — шире в долях.
		(_overlay.material as ShaderMaterial).set_shader_parameter("panel_end", clampf(620.0 / size.x, 0.3, 0.8))


func _unhandled_input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_ESCAPE:
		if mode == Mode.PAUSE:
			Settings.play_ui(&"back")
			resume_pressed.emit()
		get_viewport().set_input_as_handled()


class TitleEmblem extends Control:
	## Название игры с золотыми завитками, кристаллами и самоцветом.
	var _time := 0.0

	func _init() -> void:
		custom_minimum_size = Vector2(440, 150)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _process(delta: float) -> void:
		if is_visible_in_tree():
			_time += delta
			queue_redraw()

	func _draw() -> void:
		var c := Vector2(size.x * 0.5, 78)
		var font: Font = Ornate.FONT_TITLE
		var fs := 70
		var title := "Storangel"
		var tw := font.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		var pos := Vector2(c.x - tw * 0.5, c.y + (font.get_ascent(fs) - font.get_descent(fs)) * 0.5 - 6)
		var g := Ornate.GOLD
		# Ленты над названием и самоцвет.
		var top := Vector2(c.x, 18)
		Ornate.taper(self, Ornate.bezier(top + Vector2(-10, 4), top + Vector2(-90, -8), top + Vector2(-170, 14)), 2.6, 0.7, g)
		Ornate.taper(self, Ornate.bezier(top + Vector2(10, 4), top + Vector2(90, -8), top + Vector2(170, 14)), 2.6, 0.7, g)
		Ornate.taper(self, Ornate.spiral(top + Vector2(-176, 24), 10.0, 1.2, -PI * 0.5, -1.0), 2.0, 0.7, g)
		Ornate.taper(self, Ornate.spiral(top + Vector2(176, 24), 10.0, 1.2, -PI * 0.5, 1.0), 2.0, 0.7, g)
		var sway := sin(_time * 1.2) * 2.0
		Ornate.feather(self, top + Vector2(-6, 6), top + Vector2(-26 + sway, -16), 6.0, -5.0, Ornate.TEAL, 0.8)
		Ornate.feather(self, top + Vector2(6, 6), top + Vector2(26 + sway, -16), 6.0, 5.0, Ornate.TEAL, 0.8)
		Ornate.gem(self, top + Vector2(0, 2 + sin(_time * 1.5) * 1.5), 8.0, Ornate.TEAL, 1.2)
		# Название: тёмная обводка, золото с бликом снизу.
		draw_string_outline(font, pos + Vector2(0, 3), title, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 10, Color(0, 0, 0, 0.55))
		draw_string_outline(font, pos, title, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 6, Color(0.2, 0.1, 0.03))
		draw_string(font, pos, title, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Ornate.GOLD_LIGHT)
		# Нижняя линия-разделитель.
		Ornate.divider(self, Vector2(c.x - 190, 136), Vector2(c.x + 190, 136), g, Ornate.TEAL)
