class_name OrnateButton
extends BaseButton
## Кнопка-плашка в стиле меню. Обычно бирюзовая, при наведении/фокусе (или если выбрана) — золотая.
## big = true — большая кнопка главного меню с завитками и кристаллами по краям,
## big = false — компактная (вкладки, клавиши, «Назад»).
## ornament (0–3) меняет украшения по краям, чтобы кнопки в столбце отличались.

@export var text := "":
	set(v):
		text = v
		queue_redraw()
@export var big := true
@export var ornament := 0
@export var font_size := 30
## Залипшее золото (активная вкладка).
@export var selected := false:
	set(v):
		selected = v
		queue_redraw()

var _t := 0.0      # 0 — бирюза, 1 — золото
var _press := 0.0
var _sheen := 0.0
var _time := 0.0


func _init() -> void:
	focus_mode = Control.FOCUS_ALL
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	action_mode = BaseButton.ACTION_MODE_BUTTON_RELEASE


func _ready() -> void:
	if custom_minimum_size == Vector2.ZERO:
		custom_minimum_size = Vector2(440, 84) if big else Vector2(170, 48)
	mouse_entered.connect(func(): if not disabled: grab_focus())
	focus_entered.connect(func(): Settings.play_ui(&"hover"))
	button_down.connect(func(): _press = 1.0)
	pressed.connect(func(): Settings.play_ui(&"click"))
	_t = 1.0 if _lit() else 0.0


func _lit() -> bool:
	return selected or has_focus() or (is_hovered() and not disabled)


func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	_time += delta
	var goal := 1.0 if _lit() else 0.0
	var moving := not is_equal_approx(_t, goal) or _press > 0.0 or _t > 0.01
	_t = move_toward(_t, goal, delta * 5.0)
	_press = maxf(0.0, _press - delta * 5.0)
	if _t > 0.01:
		_sheen += delta * 0.55
	else:
		_sheen = 0.0
	if moving:
		queue_redraw()


func plate_rect() -> Rect2:
	if big:
		return Rect2(Vector2(48, 20), size - Vector2(96, 34))
	return Rect2(Vector2(14, 6), size - Vector2(28, 12))


func _draw() -> void:
	var r := plate_rect()
	var k := 1.0 - _press * 0.03
	if k != 1.0:
		var c := r.get_center()
		draw_set_transform(c - c * k, 0.0, Vector2(k, k))
	var t := _t
	var gold := Ornate.GOLD.lerp(Ornate.GOLD_LIGHT, t * 0.4)
	var teal := Ornate.TEAL.lerp(Ornate.TEAL_LIGHT, t * 0.3)

	# Мягкое свечение вокруг активной плашки.
	if t > 0.0:
		for i in 4:
			var gr := r.grow(3.0 + i * 4.0)
			draw_rect(gr, Color(1.0, 0.8, 0.4, 0.07 * t * (1.0 - i * 0.2)), false, 4.0, true)

	Ornate.plate(self, r, t, float(ornament) * 1.37 + (0.0 if big else 3.0), _sheen, 1.0)

	if big:
		_draw_big_ornaments(r, t, gold, teal)
	else:
		Ornate.gem(self, Vector2(r.position.x, r.get_center().y), 5.0, teal, t)
		Ornate.gem(self, Vector2(r.end.x, r.get_center().y), 5.0, teal, t)

	# Подпись.
	var font: Font = Ornate.FONT_TITLE
	var fs := font_size
	var tw := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs)
	var pos := Vector2(r.get_center().x - tw.x * 0.5, r.get_center().y + (font.get_ascent(fs) - font.get_descent(fs)) * 0.5)
	var fc := Ornate.CREAM.lerp(Ornate.BROWN, t)
	var oc := Ornate.INK.lerp(Color(1.0, 0.93, 0.7, 0.55), t)
	draw_string_outline(font, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 5, oc)
	draw_string(font, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, fc)
	draw_set_transform(Vector2.ZERO)


func _draw_big_ornaments(r: Rect2, t: float, gold: Color, teal: Color) -> void:
	var cy := r.get_center().y
	var bob := sin(_time * 1.6 + ornament) * 1.5 * t
	# Верх: самоцвет с золотыми лентами.
	var gc := Vector2(r.get_center().x, r.position.y - 4.0)
	Ornate.taper(self, Ornate.bezier(gc + Vector2(-8, 0), gc + Vector2(-40, -9), gc + Vector2(-78, -2)), 2.2, 0.6, gold)
	Ornate.taper(self, Ornate.bezier(gc + Vector2(8, 0), gc + Vector2(40, -9), gc + Vector2(78, -2)), 2.2, 0.6, gold)
	Ornate.gem(self, gc + Vector2(0, -4 + bob), 6.5, teal, 0.5 + t)

	# Низ: тонкая линия под плашкой, уходящая вправо с завитком.
	var by := r.end.y + 7.0
	Ornate.taper(self, PackedVector2Array([Vector2(r.position.x + 24, by), Vector2(r.end.x + 16, by)]), 0.8, 1.6, Color(gold, 0.8))
	Ornate.taper(self, Ornate.spiral(Vector2(r.end.x + 22, by - 5), 6.5, 1.1, PI * 0.5, -1.0), 1.6, 0.6, Color(gold, 0.8))

	# Слева: большой золотой завиток, уходящий в верхнюю линию плашки.
	var lc := Vector2(r.position.x - 14, cy + 4)
	var curl := PackedVector2Array([Vector2(r.position.x + 34, r.position.y - 7), Vector2(r.position.x + 4, r.position.y - 9)])
	curl.append_array(Ornate.spiral(lc, 22.0, 1.25, -PI * 0.5 - 0.35, -1.0))
	Ornate.taper(self, curl, 3.4, 1.0, gold)

	# Бирюзовые кристаллы-перья у левого края.
	var sway := sin(_time * 1.3 + ornament * 0.7) * 2.0
	match ornament % 4:
		0:
			Ornate.feather(self, Vector2(r.position.x + 6, r.position.y + 10), Vector2(r.position.x - 6 + sway, r.position.y - 26), 7.0, -6.0, teal, t)
		1:
			Ornate.feather(self, Vector2(r.position.x + 2, cy + 6), Vector2(r.position.x - 38 + sway, cy + 18), 6.0, 7.0, teal, t)
			Ornate.feather(self, Vector2(r.position.x + 8, r.position.y + 6), Vector2(r.position.x + 2 + sway, r.position.y - 20), 5.0, -5.0, teal, t)
		2:
			Ornate.feather(self, Vector2(r.position.x + 14, r.position.y + 4), Vector2(r.position.x - 30 + sway, r.position.y - 16), 7.0, -7.0, teal, t)
		3:
			Ornate.feather(self, Vector2(r.position.x + 4, r.position.y + 12), Vector2(r.position.x - 8 + sway, r.position.y - 24), 6.0, -6.0, teal, t)
			Ornate.feather(self, Vector2(r.position.x + 4, cy + 8), Vector2(r.position.x - 34 + sway, cy + 22), 5.0, 6.0, teal, t)

	# Справа: разные окончания.
	var rx := r.end.x
	match ornament % 4:
		0, 2:
			Ornate.orb(self, Vector2(rx + 6, cy), 17.0, gold)
			Ornate.taper(self, Ornate.bezier(Vector2(rx - 30, r.position.y - 6), Vector2(rx + 10, r.position.y - 18), Vector2(rx + 26, cy - 8)), 2.0, 0.6, gold)
		1:
			Ornate.feather(self, Vector2(rx - 10, r.end.y - 6), Vector2(rx + 34 - sway, r.position.y - 4), 8.0, 8.0, teal, t)
			Ornate.feather(self, Vector2(rx - 4, r.end.y - 2), Vector2(rx + 26 - sway, r.end.y + 8), 4.0, -4.0, teal, t)
		3:
			var rc := Vector2(rx + 14, cy - 4)
			var rcurl := PackedVector2Array([Vector2(rx - 34, r.end.y + 7), Vector2(rx - 4, r.end.y + 9)])
			rcurl.append_array(Ornate.spiral(rc, 20.0, 1.25, PI * 0.5 - 0.35, -1.0))
			Ornate.taper(self, rcurl, 3.0, 1.0, gold)
			Ornate.feather(self, Vector2(rx - 8, r.position.y + 8), Vector2(rx + 22 - sway, r.position.y - 22), 6.0, 6.0, teal, t)
