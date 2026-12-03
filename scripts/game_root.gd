extends Control
## Корень игры: мир всегда рисуется в SubViewport в полном разрешении экрана (чёткая картинка, без «мыла»).
## Качество не меняется ни клавишами, ни автоматически.
##
## Клавиши:
##   F3 — показать/скрыть FPS и статистику
##   C  — меню выбора персонажа (оно же открыто при запуске, см. character_select.gd)

## Защита только для очень больших экранов (больше 2560×1600, например 4K): там мир рисуется
## в 2560×1600 и растягивается, иначе видеокарта не справится. Обычные экраны — всегда 1:1.
const MAX_PIXELS := 2560 * 1600

@onready var _container: SubViewportContainer = $Game
@onready var _viewport: SubViewport = $Game/Viewport
@onready var _world = $Game/Viewport/World
@onready var _stats: Label = $UI/Stats
@onready var _select: Control = $UI/CharacterSelect
@onready var _player: CharacterBody3D = $Game/Viewport/World/Player
@onready var _outline: ShaderMaterial = preload("res://shaders/outline_material.tres")


func _ready() -> void:
	_apply_resolution()
	get_viewport().size_changed.connect(_apply_resolution)
	_world.hint = $UI/Hint
	var arena := _world.get_node_or_null("EnemyTestArena")
	if arena:
		arena.panel = $UI/ArenaPanel   # подсказка с клавишами испытательной площадки
	($UI/Version as Label).text = "версия " + BuildInfo.VERSION
	# За меню выбора уже стоит последний выбранный персонаж; пока меню открыто, игрок не ходит.
	_player.set_character(Characters.index_of(Characters.load_choice()))
	_select.chosen.connect(_player.set_character)
	_select.visibility_changed.connect(_on_select_visibility)
	_on_select_visibility()


func _on_select_visibility() -> void:
	_player.controls_enabled = not _select.visible


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	match event.physical_keycode:
		KEY_F3:
			_stats.visible = not _stats.visible


func _process(_delta: float) -> void:
	if _stats.visible:
		_stats.text = "FPS %d  |  мир %dx%d  |  вызовов отрисовки %d\nF3 — скрыть" % [
			Engine.get_frames_per_second(), _viewport.size.x, _viewport.size.y,
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
		]


func _apply_resolution() -> void:
	# Раньше мир рисовался в разрешении от 1280×720 и растягивался на экран — отсюда «мыло».
	# Теперь размер считается в настоящих пикселях окна (с учётом Retina/масштаба браузера).
	var logical := get_viewport_rect().size
	var phys := Vector2(get_window().size)
	if logical.x < 1.0 or phys.x < 1.0:
		return
	var target := phys
	var k := minf(1.0, sqrt(float(MAX_PIXELS) / maxf(1.0, target.x * target.y)))
	target = (target * k).floor()
	_container.stretch = false
	_container.set_anchors_preset(Control.PRESET_TOP_LEFT)
	_viewport.size = Vector2i(target)
	_container.size = target
	_container.scale = logical / target
	_container.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_viewport.msaa_3d = Viewport.MSAA_2X  # сглаживание краёв
	# Толщина контура в пикселях растёт с разрешением, чтобы на большом экране линия не была ниточкой.
	_outline.set_shader_parameter("thickness", clampf(target.y / 720.0 * 1.6, 1.0, 3.0))
