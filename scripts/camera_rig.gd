extends Node3D
## Камера сверху под углом (как в превью): плавно следует за целью.
## Наклон и поворот задаются rotation самого CameraRig и дочерней Camera3D.

@export var target: Node3D
@export var follow_speed := 6.0


func _ready() -> void:
	if target:
		global_position = target.global_position


func _process(delta: float) -> void:
	if target:
		global_position = global_position.lerp(target.global_position, clamp(follow_speed * delta, 0.0, 1.0))
