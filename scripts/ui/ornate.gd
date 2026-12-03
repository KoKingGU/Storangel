class_name Ornate
## Общий стиль меню: золото и бирюза, завитки, кристаллы-«перья», ромбы-самоцветы.
## Всё рисуется кодом (без картинок), поэтому чётко на любом экране и легко меняется:
## цвета — константы ниже, формы — функции рисования.

const GOLD := Color(0.95, 0.78, 0.42)
const GOLD_LIGHT := Color(1.0, 0.93, 0.7)
const GOLD_DARK := Color(0.6, 0.42, 0.17)
const TEAL := Color(0.38, 0.86, 0.88)
const TEAL_LIGHT := Color(0.8, 1.0, 0.98)
const TEAL_DEEP := Color(0.05, 0.2, 0.24)
const INK := Color(0.03, 0.05, 0.07)
const CREAM := Color(1.0, 0.95, 0.83)
const BROWN := Color(0.24, 0.13, 0.04)

## Плашка: бирюзовая (t = 0) или золотая (t = 1).
const PLATE_TEAL := [Color(0.16, 0.42, 0.46), Color(0.07, 0.23, 0.28), Color(0.5, 0.78, 0.76, 0.28)]
const PLATE_GOLD := [Color(0.98, 0.84, 0.5), Color(0.82, 0.58, 0.24), Color(1.0, 0.95, 0.76, 0.32)]

const FONT_TITLE := preload("res://assets/ui/fonts/CormorantSC-Bold.ttf")
const FONT_TEXT_FILE := preload("res://assets/ui/fonts/CormorantGaramond.ttf")

static var _text_font: FontVariation


## Шрифт для обычного текста (Cormorant Garamond, полужирный).
static func text_font() -> Font:
	if _text_font == null:
		_text_font = FontVariation.new()
		_text_font.base_font = FONT_TEXT_FILE
		_text_font.variation_opentype = {"wght": 600}
	return _text_font


## Тема для всех экранов меню: шрифты и цвета подписей.
static func make_theme() -> Theme:
	var th := Theme.new()
	th.default_font = text_font()
	th.default_font_size = 22
	th.set_color("font_color", "Label", CREAM)
	th.set_color("font_outline_color", "Label", INK)
	th.set_constant("outline_size", "Label", 3)
	return th


static func label(text: String, size: int, color: Color = CREAM, title := false) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	if title:
		l.add_theme_font_override("font", FONT_TITLE)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


static func plate_colors(t: float) -> Array:
	var out := []
	for i in 3:
		out.append((PLATE_TEAL[i] as Color).lerp(PLATE_GOLD[i], t))
	return out


## Плашка с градиентом, «нарисованными» горами внизу, бликом и двойной золотой рамкой.
static func plate(ci: CanvasItem, r: Rect2, t: float, seed: float, sheen := 0.0, border := 1.0) -> void:
	var c := plate_colors(t)
	var top: Color = c[0]
	var bottom: Color = c[1]
	# Градиент: полосы по ширине, к краям чуть темнее (как мазок краски).
	var n := 14
	for i in n:
		var x0 := r.position.x + r.size.x * i / n
		var x1 := r.position.x + r.size.x * (i + 1) / n
		var k0 := _edge_shade(float(i) / n)
		var k1 := _edge_shade(float(i + 1) / n)
		ci.draw_polygon(
			PackedVector2Array([Vector2(x0, r.position.y), Vector2(x1, r.position.y), Vector2(x1, r.end.y), Vector2(x0, r.end.y)]),
			PackedColorArray([top.darkened(k0), top.darkened(k1), bottom.darkened(k1), bottom.darkened(k0)]))
	# Два слоя гор/облаков.
	for layer in 2:
		var pts := PackedVector2Array()
		var steps := 28
		var h := r.size.y * (0.42 if layer == 0 else 0.26)
		for i in steps + 1:
			var u := float(i) / steps
			var x := r.position.x + r.size.x * u
			var y := r.end.y - h * (0.35 + 0.65 * absf(sin(u * (5.0 + layer * 3.0) + seed * (1.7 + layer)))
				* (0.6 + 0.4 * sin(u * 2.3 + seed + layer)))
			pts.append(Vector2(x, y))
		pts.append(r.end)
		pts.append(Vector2(r.position.x, r.end.y))
		var mc: Color = c[2]
		mc.a *= 1.0 if layer == 0 else 0.7
		ci.draw_colored_polygon(pts, mc)
	# Диагональный блик, бежит по плашке при наведении.
	if sheen > 0.0:
		var sx := r.position.x + r.size.x * fposmod(sheen, 1.4) - r.size.x * 0.2
		var w := r.size.y * 0.7
		var poly := PackedVector2Array([
			Vector2(sx, r.position.y), Vector2(sx + w * 0.5, r.position.y),
			Vector2(sx + w * 0.5 - r.size.y * 0.6, r.end.y), Vector2(sx - r.size.y * 0.6, r.end.y)])
		var clipped := Geometry2D.intersect_polygons(poly, _rect_poly(r))
		for p in clipped:
			ci.draw_colored_polygon(p, Color(1, 1, 0.95, 0.16 * t))
	# Рамка: внешняя линия и тонкая внутренняя.
	var g := GOLD.lerp(GOLD_LIGHT, t * 0.5)
	g.a = border
	ci.draw_rect(r, g, false, 2.0, true)
	var inner := r.grow(-4.0)
	var gi := g
	gi.a *= 0.55
	ci.draw_rect(inner, gi, false, 1.0, true)


static func _edge_shade(u: float) -> float:
	return 0.22 * pow(absf(u - 0.42) * 1.7, 2.0)


static func _rect_poly(r: Rect2) -> PackedVector2Array:
	return PackedVector2Array([r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)])


## Спираль-завиток: от внешнего конца (угол a0) внутрь. dir = 1 — по часовой стрелке (на экране).
static func spiral(center: Vector2, radius: float, turns: float, a0: float, dir: float, tightness := 0.55) -> PackedVector2Array:
	var pts := PackedVector2Array()
	var steps := int(36 * turns) + 4
	for i in steps + 1:
		var u := float(i) / steps
		var a := a0 + dir * u * TAU * turns
		var rr := radius * pow(1.0 - u * tightness, 1.6)
		pts.append(center + Vector2(cos(a), sin(a)) * rr)
	return pts


## Линия, сужающаяся от w0 к w1 (для завитков и лент).
static func taper(ci: CanvasItem, pts: PackedVector2Array, w0: float, w1: float, col: Color) -> void:
	var n := pts.size()
	for i in n - 1:
		var w := lerpf(w0, w1, float(i) / maxf(1.0, n - 2))
		ci.draw_line(pts[i], pts[i + 1], col, w, true)
	# Круглые стыки, чтобы толстая линия не «рвалась» на изгибах.
	if w0 > 2.5:
		for i in range(1, n - 1, 2):
			var w := lerpf(w0, w1, float(i) / maxf(1.0, n - 2))
			ci.draw_circle(pts[i], w * 0.5, col)


## Квадратичная кривая Безье.
static func bezier(a: Vector2, ctrl: Vector2, b: Vector2, steps := 16) -> PackedVector2Array:
	var pts := PackedVector2Array()
	for i in steps + 1:
		var u := float(i) / steps
		pts.append(a.lerp(ctrl, u).lerp(ctrl.lerp(b, u), u))
	return pts


## Ромб-самоцвет с гранью-бликом.
static func gem(ci: CanvasItem, c: Vector2, s: float, fill: Color, glow := 0.0) -> void:
	if glow > 0.0:
		for i in 3:
			var gc := fill
			gc.a = 0.12 * glow
			ci.draw_circle(c, s * (1.6 + i * 0.7), gc)
	var poly := PackedVector2Array([c + Vector2(0, -s * 1.35), c + Vector2(s, 0), c + Vector2(0, s * 1.35), c + Vector2(-s, 0)])
	ci.draw_colored_polygon(poly, fill.darkened(0.25))
	ci.draw_colored_polygon(PackedVector2Array([poly[0], poly[1], c]), fill.lightened(0.35))
	ci.draw_colored_polygon(PackedVector2Array([poly[3], poly[0], c]), fill)
	poly.append(poly[0])
	ci.draw_polyline(poly, GOLD, 1.5, true)


## Кристальное «перо»/пламя (как бирюзовые завитки на референсе): от основания к кончику с изгибом.
static func feather(ci: CanvasItem, base: Vector2, tip: Vector2, width: float, bend: float, col: Color, glow := 0.0) -> void:
	var d := tip - base
	var nrm := Vector2(-d.y, d.x).normalized()
	var mid := base + d * 0.5 + nrm * bend
	var a := bezier(base, mid + nrm * width, tip, 14)
	var b := bezier(base, mid - nrm * width * 0.35, tip, 14)
	var poly := PackedVector2Array()
	poly.append_array(a)
	for i in range(b.size() - 2, 0, -1):
		poly.append(b[i])
	if glow > 0.0:
		var gc := col
		gc.a = 0.18 * glow
		ci.draw_polyline(a, gc, width * 0.9, true)
	ci.draw_colored_polygon(poly, col)
	# Светлая сердцевина.
	var core := bezier(base.lerp(tip, 0.08), mid + nrm * width * 0.25, tip.lerp(base, 0.1), 12)
	taper(ci, core, 2.0, 0.6, TEAL_LIGHT)


## Золотое кольцо с шаром внутри.
static func orb(ci: CanvasItem, c: Vector2, r: float, col: Color) -> void:
	ci.draw_arc(c, r, 0, TAU, 40, col, 1.6, true)
	ci.draw_arc(c, r * 0.72, -2.4, 0.9, 20, Color(col, col.a * 0.6), 1.0, true)
	ci.draw_circle(c + Vector2(r * 0.18, r * 0.12), r * 0.42, GOLD_DARK.lerp(col, 0.6))
	ci.draw_circle(c + Vector2(r * 0.08, 0.0), r * 0.32, col.lightened(0.15))
	ci.draw_circle(c + Vector2(-r * 0.02, -r * 0.12), r * 0.12, GOLD_LIGHT)


## Разделитель: золотая линия с самоцветом в центре и завитками на концах.
static func divider(ci: CanvasItem, from: Vector2, to: Vector2, col: Color, gem_col: Color) -> void:
	var c := (from + to) * 0.5
	var half := (to.x - from.x) * 0.5
	var pts := PackedVector2Array([c + Vector2(-14, 0), Vector2(from.x + 18, c.y)])
	taper(ci, pts, 2.0, 0.8, col)
	pts = PackedVector2Array([c + Vector2(14, 0), Vector2(to.x - 18, c.y)])
	taper(ci, pts, 2.0, 0.8, col)
	taper(ci, spiral(Vector2(from.x + 12, c.y - 5), 7.0, 1.2, PI * 0.5, 1.0), 1.4, 0.7, col)
	taper(ci, spiral(Vector2(to.x - 12, c.y - 5), 7.0, 1.2, PI * 0.5, -1.0), 1.4, 0.7, col)
	ci.draw_line(c + Vector2(-half * 0.45, 5), c + Vector2(half * 0.45, 5), Color(col, col.a * 0.45), 1.0, true)
	gem(ci, c, 6.0, gem_col, 0.6)
