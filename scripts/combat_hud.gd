extends Control
## Интерфейс боя: здоровье героя (внизу слева), полоска босса (сверху), подсказка «жми атаку»
## в захвате босса, надписи «Герой пал» и «Босс повержен».
## Героя ищет в группе "player", босса — в группе "boss".

var _player: Node
var _boss: Node
var _boss_seen := false
var _lag := 1.0
var _boss_lag := 1.0
var _hp_label: Label
var _boss_label: Label
var _center: Label
var _sub: Label
var _banner_t := 0.0
var _boss_dead_name := ""


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_hp_label = _label(18, Color(1.0, 0.95, 0.85))
	_boss_label = _label(22, Color(1.0, 0.9, 0.7))
	_boss_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_center = _label(40, Color(1.0, 0.92, 0.7))
	_center.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_sub = _label(22, Color(1.0, 0.95, 0.85))
	_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER


func _label(size: int, color: Color) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0.1, 0.05, 0.1))
	l.add_theme_constant_override("outline_size", 8)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(l)
	return l


func _process(delta: float) -> void:
	if _player == null or not is_instance_valid(_player):
		_player = get_tree().get_first_node_in_group("player")
	if _player == null:
		return
	var v := float(_player.hp) / float(_player.max_hp)
	_lag = v if v >= _lag else move_toward(_lag, v, delta * 0.6)
	# босс: показываем полоску, как только он вступил в бой
	var b := get_tree().get_first_node_in_group("boss")
	if b != _boss:
		_boss = b
		_boss_seen = false
		_boss_lag = 1.0
	if _boss and is_instance_valid(_boss):
		if str(_boss.state) != "idle":
			_boss_seen = true
		if _boss.dead and _boss_seen and _boss_dead_name == "":
			_boss_dead_name = str(_boss.display_name)
			_banner_t = 4.0
		var bv := float(_boss.hp) / float(_boss.max_hp)
		_boss_lag = bv if bv >= _boss_lag else move_toward(_boss_lag, bv, delta * 0.4)
	else:
		_boss_seen = false
		_boss_dead_name = ""
	_banner_t = maxf(0.0, _banner_t - delta)
	_update_texts()
	queue_redraw()


func _boss_visible() -> bool:
	return _boss != null and is_instance_valid(_boss) and _boss_seen and not _boss.dead


func _update_texts() -> void:
	var sz := size
	_hp_label.text = "Здоровье  %d / %d" % [int(ceil(float(_player.hp))), int(_player.max_hp)]
	_hp_label.position = Vector2(20, sz.y - 112)
	_boss_label.visible = _boss_visible()
	if _boss_label.visible:
		var ph := int(_boss.phase)
		_boss_label.text = str(_boss.display_name) + ("   ·   фаза 2: защита" if ph == 2 else "")
		_boss_label.size = Vector2(sz.x, 30)
		_boss_label.position = Vector2(0, 52)
	var grabbed: bool = _player.has_method("is_grabbed") and _player.is_grabbed()
	_center.visible = true
	_sub.visible = true
	if grabbed:
		_center.text = "ЖМИ АТАКУ!  (J / ЛКМ)"
		_center.add_theme_color_override("font_color", Color(1.0, 0.75, 0.35))
		_sub.text = "быстро нажимай, чтобы вырваться из захвата"
	elif bool(_player.is_dead):
		_center.text = "Герой пал"
		_center.add_theme_color_override("font_color", Color(1.0, 0.45, 0.4))
		_sub.text = "сейчас встанет…"
	elif _banner_t > 0.0:
		_center.text = _boss_dead_name + " повержен!"
		_center.add_theme_color_override("font_color", Color(1.0, 0.85, 0.4))
		_sub.text = ""
	else:
		_center.visible = false
		_sub.visible = false
	_center.size = Vector2(sz.x, 50)
	_center.position = Vector2(0, sz.y * 0.64)
	_sub.size = Vector2(sz.x, 30)
	_sub.position = Vector2(0, sz.y * 0.64 + 52)


func _draw() -> void:
	if _player == null:
		return
	var sz := size
	# здоровье героя
	var r := Rect2(20, sz.y - 84, 320, 20)
	_bar(r, float(_player.hp) / float(_player.max_hp), _lag, Color(0.85, 0.15, 0.22))
	# босс
	if _boss_visible():
		var w := minf(sz.x * 0.6, 760.0)
		var br := Rect2((sz.x - w) * 0.5, 86, w, 18)
		var col := Color(0.95, 0.45, 0.15) if int(_boss.phase) == 1 else Color(0.85, 0.2, 0.35)
		_bar(br, float(_boss.hp) / float(_boss.max_hp), _boss_lag, col)
		# засечка — начало 2-й фазы
		var x := br.position.x + br.size.x * 0.5
		draw_line(Vector2(x, br.position.y - 3), Vector2(x, br.end.y + 3), Color(1, 0.95, 0.8), 2.0)
		if int(_boss.phase) == 2:
			draw_rect(br.grow(3), Color(0.45, 0.7, 1.0, 0.8), false, 2.0)
	# захват: сколько нажатий и сколько времени осталось
	if _player.has_method("is_grabbed") and _player.is_grabbed() and _boss and is_instance_valid(_boss):
		var w2 := 420.0
		var gr := Rect2((sz.x - w2) * 0.5, sz.y * 0.64 + 92, w2, 22)
		var need := maxf(1.0, float(_boss.grab_need))
		_bar(gr, float(_boss.grab_presses) / need, 0.0, Color(0.45, 0.95, 0.5))
		var tr := Rect2(gr.position + Vector2(0, 30), Vector2(w2 * clampf(float(_boss.grab_left) / 2.6, 0.0, 1.0), 6))
		draw_rect(tr, Color(1.0, 0.4, 0.3))


func _bar(r: Rect2, v: float, lag: float, col: Color) -> void:
	draw_rect(r.grow(2), Color(0.95, 0.78, 0.45))
	draw_rect(r, Color(0.08, 0.05, 0.1, 0.9))
	if lag > v:
		draw_rect(Rect2(r.position, Vector2(r.size.x * clampf(lag, 0.0, 1.0), r.size.y)), Color(1.0, 0.85, 0.6))
	draw_rect(Rect2(r.position, Vector2(r.size.x * clampf(v, 0.0, 1.0), r.size.y)), col)
	draw_rect(Rect2(r.position, Vector2(r.size.x * clampf(v, 0.0, 1.0), r.size.y * 0.4)), Color(1, 1, 1, 0.15))
