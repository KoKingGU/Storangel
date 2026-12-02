extends Control
## Корень игры: мир рисуется в SubViewport в пониженном разрешении и растягивается
## «по пикселям» (лёгкий пиксель-арт и сильная экономия видеокарты в браузере).
##
## Клавиши:
##   1 / 2 / 3 — размер пикселя (1 = чёткая картинка, 2 = лёгкий пиксель, 3 = крупный пиксель)
##   P         — рисованные спрайты колонн и деревьев вкл/выкл (сравнить с 3D)
##   F3        — показать/скрыть FPS и статистику
## Камера (см. camera_rig.gd): Q/E поворот, R/F наклон, колесо или +/- зум,
##   правая кнопка мыши — тянуть, C — стандартный вид.
## Если FPS долго ниже 30, размер пикселя сам увеличивается (до 3).

@export_range(1, 3) var pixel_size := 2
@export var auto_quality := true

@onready var _container: SubViewportContainer = $Game
@onready var _viewport: SubViewport = $Game/Viewport
@onready var _world = $Game/Viewport/World
@onready var _rig = $Game/Viewport/World/CameraRig
@onready var _stats: Label = $UI/Stats
## Временно: показывает настройки камеры, чтобы выбрать вид. Уберём вместе с ручным управлением.
@onready var _camera_info: Label = $UI/CameraInfo
@onready var _outline: ShaderMaterial = preload("res://shaders/outline_material.tres")

var _low_fps_time := 0.0
var _warmup := 5.0  # первые секунды FPS низкий из-за загрузки шейдеров — не считаем
var _fps_smooth := 60.0


func _ready() -> void:
	_apply_pixel_size()
	_world.hint = $UI/Hint
	($UI/Version as Label).text = "версия " + BuildInfo.VERSION


func _input(event: InputEvent) -> void:
	# Мышь для камеры ловим здесь: до того, как её заберут элементы интерфейса.
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_rig.zoom_by(0.9)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_rig.zoom_by(1.1)
	elif event is InputEventMouseMotion and (event.button_mask & MOUSE_BUTTON_MASK_RIGHT):
		_rig.orbit(event.relative.x * 0.3, event.relative.y * 0.2)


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
	_camera_info.text = "Камера: поворот %d°  ·  наклон %d°  ·  зум %.1f%s" % [
		roundi(wrapf(_rig.yaw, 0.0, 360.0)), roundi(_rig.pitch), _rig.zoom,
		"  (стандартный вид)" if _rig.is_default_angle() and is_equal_approx(snappedf(_rig.zoom, 0.1), _rig.default_zoom) else "",
	]
	if _stats.visible:
		_stats.text = "FPS %d  |  пиксель %d (%dx%d)  |  вызовов отрисовки %d  |  спрайты %s\n1/2/3 — пиксель, P — спрайты, F3 — скрыть" % [
			fps, pixel_size, _viewport.size.x, _viewport.size.y,
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
			("вкл" if _world.is_painted_visible() else "выкл (камера не в стандартном виде, C — вернуть)") if _world.is_painted() else "выкл",
		]


func _apply_pixel_size() -> void:
	_container.stretch_shrink = pixel_size
	# Сглаживание краёв нужно только для чёткой картинки; в пиксельной оно лишнее.
	_viewport.msaa_3d = Viewport.MSAA_2X if pixel_size == 1 else Viewport.MSAA_DISABLED
	# Контур в пикселях низкого разрешения: при крупном пикселе тоньше, чтобы не «жирнел».
	_outline.set_shader_parameter("thickness", 1.5 if pixel_size == 1 else 1.0)
