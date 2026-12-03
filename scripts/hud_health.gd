extends Control
## Полоска здоровья героини в углу экрана (рисуется кодом): рамка, светлый «след» урона,
## красная заливка и цифры. set_health() вызывает мир (main.gd) по сигналу героини.

var value := 1.0
var lag := 1.0
var hp := 100.0
var max_hp := 100.0
var _hold := 0.0


func set_health(new_hp: float, new_max: float) -> void:
	hp = new_hp
	max_hp = new_max
	value = clampf(hp / maxf(1.0, max_hp), 0.0, 1.0)
	if value >= lag:
		lag = value
	else:
		_hold = 0.4
	queue_redraw()


func _process(delta: float) -> void:
	if lag > value:
		_hold -= delta
		if _hold <= 0.0:
			lag = move_toward(lag, value, delta * 0.6)
		queue_redraw()


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	draw_rect(r.grow(2.0), Color(0.95, 0.78, 0.45))
	draw_rect(r, Color(0.08, 0.05, 0.1, 0.9))
	var inner := r.grow(-3.0)
	draw_rect(Rect2(inner.position, Vector2(inner.size.x * lag, inner.size.y)), Color(1.0, 0.85, 0.6))
	draw_rect(Rect2(inner.position, Vector2(inner.size.x * value, inner.size.y)), Color(0.86, 0.12, 0.22))
	draw_rect(Rect2(inner.position, Vector2(inner.size.x * value, inner.size.y * 0.35)), Color(1.0, 0.4, 0.45, 0.6))
	var font := get_theme_default_font()
	var txt := "%d / %d" % [roundi(hp), roundi(max_hp)]
	var fs := 16
	var tw := font.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
	var pos := Vector2((size.x - tw) * 0.5, size.y * 0.5 + fs * 0.35)
	draw_string_outline(font, pos, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, 4, Color(0.1, 0.02, 0.05))
	draw_string(font, pos, txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(1, 0.97, 0.9))
