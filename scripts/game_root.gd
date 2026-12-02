extends Control
## Корень игры: мир рисуется в SubViewport в родном разрешении экрана (чёткая картинка, без «мыла»).
## Размер пикселя 2/3 — пиксель-арт и экономия видеокарты на слабых компьютерах.
##
## Клавиши:
##   1 / 2 / 3 — размер пикселя (1 = чёткая картинка, по умолчанию; 2 = лёгкий пиксель; 3 = крупный пиксель)
##   P         — рисованные спрайты колонн и деревьев вкл/выкл (сравнить с 3D)
##   F3        — показать/скрыть FPS и статистику
## Если FPS долго ниже 30, размер пикселя сам увеличивается (до 3).

@export_range(1, 3) var pixel_size := 1
@export var auto_quality := true
## Больше этого числа пикселей мир не рисуется (огромные экраны): дальше картинка растягивается.
const MAX_PIXELS := 1920 * 1200

@onready var _container: SubViewportContainer = $Game
@onready var _viewport: SubViewport = $Game/Viewport
@onready var _world = $Game/Viewport/World
@onready var _stats: Label = $UI/Stats
@onready var _outline: ShaderMaterial = preload("res://shaders/outline_material.tres")

var _low_fps_time := 0.0
var _warmup := 5.0  # первые секунды FPS низкий из-за загрузки шейдеров — не считаем
var _fps_smooth := 60.0


func _ready() -> void:
	_apply_pixel_size()
	get_viewport().size_changed.connect(_apply_pixel_size)
	_world.hint = $UI/Hint
	($UI/Version as Label).text = "версия " + BuildInfo.VERSION


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	match event.physical_keycode:
		KEY_1, KEY_2, KEY_3:
			pixel_size = event.physical_keycode - KEY_0
			auto_quality = false  # игрок выбрал сам — не трогаем
			_apply_pixel_size()
		KEY_P:
			_world.set_painted(not _world.is_painted())
		KEY_F3:
			_stats.visible = not _stats.visible


func _process(delta: float) -> void:
	var fps := Engine.get_frames_per_second()
	_fps_smooth = lerpf(_fps_smooth, fps, clampf(delta * 2.0, 0.0, 1.0))
	_warmup -= delta
	if auto_quality and pixel_size < 3 and _warmup <= 0.0:
		_low_fps_time = _low_fps_time + delta if fps < 30 else 0.0
		if _low_fps_time > 3.0:
			pixel_size += 1
			_low_fps_time = 0.0
			_apply_pixel_size()
	if _stats.visible:
		_stats.text = "FPS %d  |  пиксель %d (мир %dx%d)  |  вызовов отрисовки %d  |  спрайты %s\n1/2/3 — пиксель, P — спрайты, F3 — скрыть" % [
			fps, pixel_size, _viewport.size.x, _viewport.size.y,
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
			"вкл" if _world.is_painted() else "выкл",
		]


func _apply_pixel_size() -> void:
	# Раньше мир рисовался в разрешении от 1280×720 и растягивался на экран — отсюда «мыло».
	# Теперь размер считается в настоящих пикселях окна (с учётом Retina/масштаба браузера).
	var logical := get_viewport_rect().size
	var phys := Vector2(get_window().size)
	if logical.x < 1.0 or phys.x < 1.0:
		return
	var target := phys / float(pixel_size)
	var k := minf(1.0, sqrt(float(MAX_PIXELS) / maxf(1.0, target.x * target.y)))
	target = (target * k).floor()
	_container.stretch = false
	_container.set_anchors_preset(Control.PRESET_TOP_LEFT)
	_viewport.size = Vector2i(target)
	_container.size = target
	_container.scale = logical / target
	# Пиксель-арт — без сглаживания при растягивании; чёткая картинка 1:1 — фильтр не важен.
	_container.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST if pixel_size > 1 else CanvasItem.TEXTURE_FILTER_LINEAR
	# Сглаживание краёв нужно только для чёткой картинки; в пиксельной оно лишнее.
	_viewport.msaa_3d = Viewport.MSAA_2X if pixel_size == 1 else Viewport.MSAA_DISABLED
	# Толщина контура в пикселях растёт с разрешением, чтобы на большом экране линия не была ниточкой.
	_outline.set_shader_parameter("thickness", clampf(target.y / 720.0 * 1.6, 1.0, 3.0))
