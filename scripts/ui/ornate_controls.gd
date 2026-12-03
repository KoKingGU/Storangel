class_name OrnateControls
## Ползунок и переключатель в стиле меню (рисуются кодом, см. Ornate).


class GemSlider extends Range:
	## Ползунок: золотая дорожка, бирюзовая заливка, ромб-самоцвет вместо ручки.
	var _drag := false
	var _t := 0.0

	func _init() -> void:
		min_value = 0.0
		max_value = 1.0
		step = 0.01
		focus_mode = Control.FOCUS_ALL
		mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		custom_minimum_size = Vector2(260, 40)
		value_changed.connect(func(_v): queue_redraw())
		mouse_entered.connect(grab_focus)
		focus_entered.connect(func(): Settings.play_ui(&"hover"))

	func _process(delta: float) -> void:
		var goal := 1.0 if has_focus() else 0.0
		if not is_equal_approx(_t, goal):
			_t = move_toward(_t, goal, delta * 6.0)
			queue_redraw()

	func _track() -> Rect2:
		return Rect2(Vector2(14, size.y * 0.5 - 4), Vector2(size.x - 28, 8))

	func _gui_input(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
			_drag = event.pressed
			if event.pressed:
				_set_from_x(event.position.x)
			accept_event()
		elif event is InputEventMouseMotion and _drag:
			_set_from_x(event.position.x)
			accept_event()
		elif event.is_action_pressed("ui_left", true):
			value -= 0.05
			accept_event()
		elif event.is_action_pressed("ui_right", true):
			value += 0.05
			accept_event()

	func _set_from_x(x: float) -> void:
		var tr := _track()
		value = clampf((x - tr.position.x) / tr.size.x, 0.0, 1.0) * (max_value - min_value) + min_value

	func _draw() -> void:
		var tr := _track()
		var u := (value - min_value) / maxf(0.0001, max_value - min_value)
		draw_rect(tr, Color(0.02, 0.06, 0.08, 0.9))
		var fill := Rect2(tr.position, Vector2(tr.size.x * u, tr.size.y))
		draw_polygon(
			PackedVector2Array([fill.position, Vector2(fill.end.x, fill.position.y), fill.end, Vector2(fill.position.x, fill.end.y)]),
			PackedColorArray([Ornate.TEAL_DEEP, Ornate.TEAL, Ornate.TEAL, Ornate.TEAL_DEEP]))
		var g := Ornate.GOLD.lerp(Ornate.GOLD_LIGHT, _t * 0.6)
		draw_rect(tr.grow(2.0), g, false, 1.5, true)
		# Насечки.
		for i in range(1, 10):
			var x := tr.position.x + tr.size.x * i / 10.0
			draw_line(Vector2(x, tr.end.y + 4), Vector2(x, tr.end.y + (8 if i == 5 else 6)), Color(g, 0.5), 1.0)
		var kx := tr.position.x + tr.size.x * u
		Ornate.gem(self, Vector2(kx, tr.get_center().y), 8.0 + _t * 1.5, Ornate.GOLD.lerp(Ornate.TEAL_LIGHT, 0.35), 0.4 + _t)


class GemToggle extends BaseButton:
	## Переключатель «Вкл / Выкл»: рамка-плашка, внутри скользит самоцвет.
	var _u := 0.0
	var _t := 0.0

	func _init() -> void:
		toggle_mode = true
		focus_mode = Control.FOCUS_ALL
		mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		custom_minimum_size = Vector2(130, 40)
		mouse_entered.connect(grab_focus)
		focus_entered.connect(func(): Settings.play_ui(&"hover"))
		toggled.connect(func(_on): Settings.play_ui(&"click"))

	func _ready() -> void:
		_u = 1.0 if button_pressed else 0.0

	func _process(delta: float) -> void:
		var gu := 1.0 if button_pressed else 0.0
		var gt := 1.0 if has_focus() else 0.0
		if not is_equal_approx(_u, gu) or not is_equal_approx(_t, gt):
			_u = move_toward(_u, gu, delta * 7.0)
			_t = move_toward(_t, gt, delta * 6.0)
			queue_redraw()

	func _draw() -> void:
		var r := Rect2(Vector2(10, 6), size - Vector2(20, 12))
		Ornate.plate(self, r, _u * 0.85, 2.0, 0.0, 0.8 + _t * 0.2)
		var font: Font = Ornate.FONT_TITLE
		var fs := 20
		var txt := "Вкл" if button_pressed else "Выкл"
		var tw := font.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		var knob_x := lerpf(r.position.x + 14, r.end.x - 14, _u)
		var tx := lerpf(r.end.x - 20 - tw, r.position.x + 18, _u)
		var ty := r.get_center().y + (font.get_ascent(fs) - font.get_descent(fs)) * 0.5
		var fc := Ornate.CREAM.lerp(Ornate.BROWN, _u)
		draw_string_outline(font, Vector2(tx, ty), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 4, Ornate.INK.lerp(Color(1, 0.93, 0.7, 0.5), _u))
		draw_string(font, Vector2(tx, ty), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, fc)
		Ornate.gem(self, Vector2(knob_x, r.get_center().y), 7.0, Ornate.TEAL.lerp(Ornate.TEAL_LIGHT, _u * 0.5), 0.3 + _t)
		if _t > 0.0:
			draw_rect(r.grow(4.0), Color(1, 0.85, 0.5, 0.25 * _t), false, 2.0, true)
