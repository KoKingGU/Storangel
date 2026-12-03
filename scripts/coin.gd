extends Node3D
## Золотая монета: выпадает из разбитых горшков и сундуков, подпрыгивает, крутится,
## притягивается к героине и добавляет золото (player.add_gold).

var target: Node3D
var mesh: Mesh
var material: Material
var _vel := Vector3.ZERO
var _t := 0.0
var _landed := false
var _ground_y := 0.0
var _model: MeshInstance3D


func _ready() -> void:
	_model = MeshInstance3D.new()
	_model.mesh = mesh
	_model.material_override = material
	_model.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_model)
	_ground_y = global_position.y
	var a := randf() * TAU
	_vel = Vector3(cos(a), 0, sin(a)) * randf_range(1.2, 2.8) + Vector3.UP * randf_range(3.5, 5.5)


func _process(delta: float) -> void:
	_t += delta
	_model.rotate_y(delta * 6.0)
	if not _landed:
		_vel.y -= 14.0 * delta
		global_position += _vel * delta
		if global_position.y <= _ground_y + 0.15 and _vel.y < 0.0:
			global_position.y = _ground_y + 0.15
			_landed = true
		return
	_model.position.y = 0.08 * sin(_t * 4.0)
	if target == null or not is_instance_valid(target) or _t < 0.45:
		return
	var to: Vector3 = target.global_position + Vector3.UP * 0.8 - global_position
	var d := to.length()
	if d < 3.2:
		global_position += to.normalized() * minf(d, (4.0 + (3.2 - d) * 5.0) * delta)
	if d < 0.45:
		if target.has_method("add_gold"):
			target.add_gold(1)
		queue_free()
	elif _t > 30.0:
		queue_free()
