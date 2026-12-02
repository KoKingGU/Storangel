extends Node3D
## Камера сверху под углом (как в Hades): плавно следует за целью.
## Игрок может менять вид:
##   Q / E                — поворот вокруг игрока
##   R / F                — наклон (выше / ниже)
##   колесо мыши, + / -   — приблизить / отдалить
##   правая кнопка мыши   — тянуть: поворот и наклон
##   C                    — вернуть стандартный вид
## Рисованные спрайты нарисованы под стандартный ракурс, поэтому при другом
## повороте/наклоне сигнал view_changed(false) просит мир показать 3D-модели.

signal view_changed(is_default: bool)

@export var target: Node3D
@export var follow_speed := 6.0
@export var distance := 40.0          # расстояние камеры до игрока (на картинку в орто почти не влияет)
@export var default_yaw_deg := 45.0
@export var default_pitch_deg := 52.0  # градусов вниз от горизонта
@export var default_zoom := 30.0       # размер орто-камеры по высоте, м
@export var min_pitch_deg := 25.0
@export var max_pitch_deg := 85.0
@export var min_zoom := 12.0
@export var max_zoom := 55.0
@export var rotate_speed_deg := 90.0   # градусов в секунду для клавиш
@export var smooth := 10.0

@onready var _camera: Camera3D = $Camera3D

var yaw := 0.0
var pitch := 0.0
var zoom := 0.0
var _yaw_t := 0.0
var _pitch_t := 0.0
var _zoom_t := 0.0
var _was_default := true


func _ready() -> void:
	reset_view(true)
	if target:
		global_position = target.global_position


func reset_view(instant := false) -> void:
	_yaw_t = default_yaw_deg
	_pitch_t = default_pitch_deg
	_zoom_t = default_zoom
	if instant:
		yaw = _yaw_t
		pitch = _pitch_t
		zoom = _zoom_t
		_apply()


## Повернуть/наклонить на заданные градусы (мышь вызывает это из game_root).
func orbit(d_yaw_deg: float, d_pitch_deg: float) -> void:
	_yaw_t += d_yaw_deg
	_pitch_t = clampf(_pitch_t + d_pitch_deg, min_pitch_deg, max_pitch_deg)


func zoom_by(factor: float) -> void:
	_zoom_t = clampf(_zoom_t * factor, min_zoom, max_zoom)


func is_default_angle() -> bool:
	return absf(wrapf(_yaw_t - default_yaw_deg, -180.0, 180.0)) < 0.5 and absf(_pitch_t - default_pitch_deg) < 0.5


func _process(delta: float) -> void:
	if target:
		global_position = global_position.lerp(target.global_position, clamp(follow_speed * delta, 0.0, 1.0))

	var step := rotate_speed_deg * delta
	if Input.is_physical_key_pressed(KEY_Q):
		orbit(-step, 0.0)
	if Input.is_physical_key_pressed(KEY_E):
		orbit(step, 0.0)
	if Input.is_physical_key_pressed(KEY_R):
		orbit(0.0, step * 0.5)
	if Input.is_physical_key_pressed(KEY_F):
		orbit(0.0, -step * 0.5)
	if Input.is_physical_key_pressed(KEY_EQUAL) or Input.is_physical_key_pressed(KEY_KP_ADD):
		zoom_by(1.0 - delta * 1.5)
	if Input.is_physical_key_pressed(KEY_MINUS) or Input.is_physical_key_pressed(KEY_KP_SUBTRACT):
		zoom_by(1.0 + delta * 1.5)

	var k := clampf(smooth * delta, 0.0, 1.0)
	yaw = lerpf(yaw, _yaw_t, k)
	pitch = lerpf(pitch, _pitch_t, k)
	zoom = lerpf(zoom, _zoom_t, k)
	_apply()

	var now_default := is_default_angle()
	if now_default != _was_default:
		_was_default = now_default
		view_changed.emit(now_default)


func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.physical_keycode == KEY_C:
		reset_view()


func _apply() -> void:
	rotation = Vector3(0.0, deg_to_rad(yaw), 0.0)
	var p := deg_to_rad(pitch)
	_camera.position = Vector3(0.0, sin(p) * distance, cos(p) * distance)
	_camera.rotation = Vector3(-p, 0.0, 0.0)
	_camera.size = zoom
