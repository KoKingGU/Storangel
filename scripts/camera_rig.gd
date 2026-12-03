extends Node3D
## Камера сверху под углом (как в Hades): плавно следует за целью.
## Ракурс зафиксирован (его выбрал Art): поворот 51°, наклон 42°, зум 15.
## Рисованные спрайты (assets/sprites) запечены именно под этот ракурс —
## если менять числа, нужно заново запустить tools/bake_sprites.gd и tools/paint_sprites.py.

@export var target: Node3D
@export var follow_speed := 6.0
@export var distance := 40.0  # расстояние камеры до игрока (в орто-проекции на картинку не влияет)
@export var yaw_deg := 51.0    # поворот вокруг вертикали
@export var pitch_deg := 42.0  # градусов вниз от горизонта
@export var zoom := 15.0       # размер орто-камеры по высоте, м

@onready var _camera: Camera3D = $Camera3D
var _shake := 0.0


func _ready() -> void:
	apply_view()
	if target:
		global_position = target.global_position


## Ставит камеру по yaw_deg / pitch_deg / zoom.
func apply_view() -> void:
	rotation = Vector3(0.0, deg_to_rad(yaw_deg), 0.0)
	var p := deg_to_rad(pitch_deg)
	_camera.position = Vector3(0.0, sin(p) * distance, cos(p) * distance)
	_camera.rotation = Vector3(-p, 0.0, 0.0)
	_camera.size = zoom


## Тряска камеры (например, от взрыва добивания): сила в метрах, затухает за ~0,3 с.
func shake(strength: float) -> void:
	if not Settings.camera_shake:  # выключается в настройках
		return
	_shake = maxf(_shake, strength)


func _process(delta: float) -> void:
	if _shake > 0.0:
		_shake = maxf(0.0, _shake - delta * 1.2)
		_camera.h_offset = randf_range(-1.0, 1.0) * _shake
		_camera.v_offset = randf_range(-1.0, 1.0) * _shake
		if _shake == 0.0:
			_camera.h_offset = 0.0
			_camera.v_offset = 0.0
	if target:
		global_position = global_position.lerp(target.global_position, clamp(follow_speed * delta, 0.0, 1.0))
