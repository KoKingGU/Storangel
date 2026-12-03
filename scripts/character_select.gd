extends Control
## Меню выбора персонажа: открывается при запуске игры и по клавише C.
## Две карточки с живыми 3D-превью (выбранный персонаж бежит на месте, другой стоит),
## выбор мышью/касанием или стрелками (A/D), Enter/Пробел — играть. Выбор запоминается в браузере.

signal chosen(index: int)

const GOLD := Color(0.85, 0.64, 0.26)
const CARD_BG := Color(0.12, 0.11, 0.2, 0.92)
const PREVIEW_SIZE := Vector2i(300, 360)

var _selected := 0
var _cards: Array[PanelContainer] = []
var _models: Array[Node3D] = []
var _viewports: Array[SubViewport] = []
var _hint: Label


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_build()
	_selected = Characters.index_of(Characters.load_choice())
	_refresh()


func open() -> void:
	visible = true
	for vp in _viewports:
		vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_refresh()


func close() -> void:
	visible = false
	# Превью не рисуем, пока меню закрыто (экономия для браузера).
	for vp in _viewports:
		vp.render_target_update_mode = SubViewport.UPDATE_DISABLED


func _build() -> void:
	var dim := ColorRect.new()
	dim.color = Color(0.07, 0.06, 0.13, 0.72)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(dim)

	var center := CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(center)

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 18)
	col.alignment = BoxContainer.ALIGNMENT_CENTER
	center.add_child(col)

	var title := _label("Выбери героя", 40, Color(1, 0.95, 0.8))
	col.add_child(title)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 28)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	col.add_child(row)
	for i in Characters.LIST.size():
		row.add_child(_make_card(i))

	var play := Button.new()
	play.text = "Играть"
	play.custom_minimum_size = Vector2(220, 52)
	play.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	play.add_theme_font_size_override("font_size", 24)
	play.add_theme_color_override("font_color", Color(0.15, 0.1, 0.05))
	play.add_theme_color_override("font_hover_color", Color(0.1, 0.06, 0.02))
	play.add_theme_color_override("font_pressed_color", Color(0.1, 0.06, 0.02))
	play.add_theme_stylebox_override("normal", _box(GOLD, GOLD.lightened(0.3), 2, 10))
	play.add_theme_stylebox_override("hover", _box(GOLD.lightened(0.15), Color(1, 0.95, 0.8), 2, 10))
	play.add_theme_stylebox_override("pressed", _box(GOLD.darkened(0.1), GOLD, 2, 10))
	play.add_theme_stylebox_override("focus", StyleBoxEmpty.new())
	play.focus_mode = Control.FOCUS_NONE
	play.pressed.connect(_confirm)
	col.add_child(play)

	_hint = _label("A / D или стрелки — выбрать   ·   Enter — играть   ·   C — сменить героя в игре", 16, Color(1, 1, 0.9, 0.75))
	col.add_child(_hint)


func _make_card(i: int) -> PanelContainer:
	var info: Dictionary = Characters.LIST[i]
	var card := PanelContainer.new()
	card.mouse_filter = Control.MOUSE_FILTER_STOP
	card.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	card.gui_input.connect(_on_card_input.bind(i))
	_cards.append(card)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 4)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	card.add_child(v)

	var svc := SubViewportContainer.new()
	svc.custom_minimum_size = Vector2(PREVIEW_SIZE)
	svc.stretch = true
	svc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.add_child(svc)
	var vp := SubViewport.new()
	vp.size = PREVIEW_SIZE
	vp.own_world_3d = true
	vp.transparent_bg = true
	vp.msaa_3d = Viewport.MSAA_4X
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	svc.add_child(vp)
	_viewports.append(vp)

	var stage := Node3D.new()
	vp.add_child(stage)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, 35, 0)
	sun.light_energy = 0.65
	sun.light_color = Color(1, 0.93, 0.8)
	stage.add_child(sun)
	var cam := Camera3D.new()
	cam.fov = 28.0
	cam.position = Vector3(0, 1.45, 4.6)
	cam.rotation_degrees = Vector3(-8, 0, 0)
	stage.add_child(cam)
	var turntable := Node3D.new()
	turntable.rotation_degrees = Vector3(0, 28, 0)
	stage.add_child(turntable)
	var model := Characters.instantiate(i)
	turntable.add_child(model)
	_models.append(turntable)

	v.add_child(_label(str(info.name), 28, Color(1, 0.95, 0.8)))
	v.add_child(_label(str(info.desc), 16, Color(0.9, 0.88, 1.0, 0.8)))
	return card


func _process(delta: float) -> void:
	if not visible:
		return
	for i in _models.size():
		if i == _selected:
			_models[i].rotation.y += delta * 0.6
		else:
			_models[i].rotation.y = lerp_angle(_models[i].rotation.y, deg_to_rad(28.0), delta * 3.0)


func _unhandled_input(event: InputEvent) -> void:
	if not visible:
		if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_C:
			open()
			get_viewport().set_input_as_handled()
		return
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	match event.physical_keycode:
		KEY_LEFT, KEY_A:
			_select(posmod(_selected - 1, Characters.LIST.size()))
		KEY_RIGHT, KEY_D:
			_select(posmod(_selected + 1, Characters.LIST.size()))
		KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
			_confirm()
		KEY_ESCAPE, KEY_C:
			_confirm()
		_:
			return
	get_viewport().set_input_as_handled()


func _on_card_input(event: InputEvent, i: int) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		if event.double_click and i == _selected:
			_confirm()
		else:
			_select(i)


func _select(i: int) -> void:
	if i == _selected:
		return
	_selected = i
	_refresh()


func _confirm() -> void:
	Characters.save_choice(Characters.LIST[_selected].id)
	close()
	chosen.emit(_selected)


func _refresh() -> void:
	for i in _cards.size():
		var on := i == _selected
		_cards[i].add_theme_stylebox_override("panel",
			_box(CARD_BG, GOLD if on else Color(0.45, 0.42, 0.6, 0.6), 4 if on else 2, 14))
		_cards[i].modulate = Color(1, 1, 1) if on else Color(0.78, 0.78, 0.85)
		var anim := Characters.find_anim_player(_models[i])
		var a := Characters.anim_name(anim, "Run" if on else "Idle")
		if anim and a != "" and anim.current_animation != a:
			anim.play(a, 0.2)


func _label(text: String, size: int, color: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_outline_color", Color(0.08, 0.06, 0.12))
	l.add_theme_constant_override("outline_size", 6)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _box(bg: Color, border: Color, width: int, radius: int) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(width)
	sb.set_corner_radius_all(radius)
	sb.set_content_margin_all(12)
	return sb
