extends Camera3D
## Камера фона главного меню: медленно облетает остров (живая сцена мира за меню).
## Включается только пока открыто главное меню; игровая камера (CameraRig) при этом не трогается
## и снова становится текущей, когда начинается игра.

const OUTLINE := preload("res://shaders/outline_material.tres")

@export var center := Vector3(4.0, 0.0, -6.0)  # вокруг чего летаем
@export var radius := 54.0
@export var height := 46.0
@export var look_height := -2.0
@export var speed_deg := 2.2  # градусов в секунду
@export var start_deg := 205.0

var _angle := 0.0
var _game_camera: Camera3D
var _sun: DirectionalLight3D
var _sun_shadow_distance := 0.0


func _ready() -> void:
	fov = 38.0
	near = 0.5
	far = 400.0
	# Сдвиг камеры влево: остров оказывается правее, а слева остаётся место под меню.
	h_offset = -14.0
	_angle = deg_to_rad(start_deg)
	# Те же контуры по силуэтам, что и у игровой камеры.
	var outline := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(2, 2)
	quad.material = OUTLINE
	outline.mesh = quad
	outline.extra_cull_margin = 16384.0
	outline.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(outline)
	_place()


func activate(game_camera: Camera3D, sun: DirectionalLight3D) -> void:
	_game_camera = game_camera
	_sun = sun
	if _sun and _sun_shadow_distance == 0.0:
		_sun_shadow_distance = _sun.directional_shadow_max_distance
	if _sun:
		# Издалека тени нужны на большем расстоянии; в игре вернётся прежнее значение.
		_sun.directional_shadow_max_distance = 130.0
	make_current()
	set_process(true)


func deactivate() -> void:
	set_process(false)
	if _sun and _sun_shadow_distance > 0.0:
		_sun.directional_shadow_max_distance = _sun_shadow_distance
	if _game_camera:
		_game_camera.make_current()


func _process(delta: float) -> void:
	_angle += deg_to_rad(speed_deg) * delta
	_place()


func _place() -> void:
	# Лёгкое «дыхание» высоты и радиуса, чтобы облёт не казался механическим.
	var r := radius + sin(_angle * 1.7) * 3.0
	var h := height + sin(_angle * 1.3 + 0.8) * 2.0
	global_position = center + Vector3(cos(_angle) * r, h, sin(_angle) * r)
	look_at(center + Vector3(0, look_height, 0), Vector3.UP)
