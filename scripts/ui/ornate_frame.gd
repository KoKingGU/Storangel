class_name OrnateFrame
extends MarginContainer
## Рамка-панель для окон меню (настройки): тёмная бирюзовая подложка, двойная золотая рамка,
## завитки по углам, самоцвет и заголовок-плашка сверху.

@export var title := ""

var _time := 0.0


func _init() -> void:
	for side in ["left", "right"]:
		add_theme_constant_override("margin_" + side, 46)
	add_theme_constant_override("margin_top", 70)
	add_theme_constant_override("margin_bottom", 34)


func _process(delta: float) -> void:
	if is_visible_in_tree():
		_time += delta
		queue_redraw()


func _draw() -> void:
	var r := Rect2(Vector2(14, 22), size - Vector2(28, 36))
	# Подложка: сверху чуть светлее.
	draw_polygon(
		PackedVector2Array([r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)]),
		PackedColorArray([Color(0.06, 0.16, 0.19, 0.94), Color(0.05, 0.13, 0.16, 0.94), Color(0.02, 0.05, 0.07, 0.95), Color(0.03, 0.07, 0.09, 0.95)]))
	# Дымка гор внизу панели.
	var pts := PackedVector2Array()
	for i in 41:
		var u := i / 40.0
		pts.append(Vector2(r.position.x + r.size.x * u, r.end.y - 70.0 * (0.3 + 0.7 * absf(sin(u * 6.0 + 1.3)) * (0.6 + 0.4 * sin(u * 2.0)))))
	pts.append(r.end)
	pts.append(Vector2(r.position.x, r.end.y))
	draw_colored_polygon(pts, Color(0.3, 0.6, 0.62, 0.08))

	var g := Ornate.GOLD
	draw_rect(r, g, false, 2.0, true)
	draw_rect(r.grow(-6.0), Color(g, 0.45), false, 1.0, true)
	# Угловые завитки.
	for corner in 4:
		var sx := -1.0 if corner % 2 == 0 else 1.0
		var sy := -1.0 if corner < 2 else 1.0
		var c := Vector2(r.position.x if sx < 0 else r.end.x, r.position.y if sy < 0 else r.end.y)
		var inward := Vector2(-sx, -sy)
		var curl := Ornate.spiral(c + inward * 22.0, 13.0, 1.2, atan2(sy, sx) + PI * 0.75 * sx * sy, sx * sy)
		Ornate.taper(self, curl, 2.4, 0.8, g)
		Ornate.gem(self, c, 5.0, Ornate.TEAL, 0.3)
	# Заголовок-плашка.
	if title != "":
		var font: Font = Ornate.FONT_TITLE
		var fs := 34
		var tw := font.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		var pr := Rect2(Vector2(r.get_center().x - tw * 0.5 - 50, r.position.y - 20), Vector2(tw + 100, 46))
		Ornate.plate(self, pr, 1.0, 4.2, _time * 0.25, 1.0)
		Ornate.feather(self, Vector2(pr.position.x + 8, pr.end.y - 6), Vector2(pr.position.x - 34, pr.position.y - 2), 6.0, -6.0, Ornate.TEAL, 0.6)
		Ornate.feather(self, Vector2(pr.end.x - 8, pr.end.y - 6), Vector2(pr.end.x + 34, pr.position.y - 2), 6.0, 6.0, Ornate.TEAL, 0.6)
		Ornate.gem(self, Vector2(pr.get_center().x, pr.position.y - 6 + sin(_time * 1.5) * 1.5), 6.5, Ornate.TEAL, 1.0)
		var pos := Vector2(pr.get_center().x - tw * 0.5, pr.get_center().y + (font.get_ascent(fs) - font.get_descent(fs)) * 0.5)
		draw_string_outline(font, pos, title, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 5, Color(1, 0.93, 0.7, 0.55))
		draw_string(font, pos, title, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Ornate.BROWN)
