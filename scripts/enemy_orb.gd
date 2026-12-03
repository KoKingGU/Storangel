extends Node3D
## Зелёный сгусток огня из чаши Хранителя. Летит медленно и чуть доворачивает к героине,
## так что от него можно уйти шагом в сторону. Попадание — урон героине (take_damage),
## столкновение с миром — гаснет.

const GLOW_SHADER := preload("res://shaders/fireball_glow.gdshader")
const CORE_SHADER := preload("res://shaders/fireball_core.gdshader")

var direction := Vector3.FORWARD
var target: Node3D
var damage := 8.0
var speed := 7.5
var homing := 0.9            # рад/с — слабое доворачивание
var max_distance := 16.0
var radius := 0.24

var _traveled := 0.0
var _done := false
var _t := 0.0
var _core: MeshInstance3D
var _light: OmniLight3D
var _mats: Array[ShaderMaterial] = []


func _ready() -> void:
	var sphere := SphereMesh.new()
	sphere.radius = radius
	sphere.height = radius * 2.0
	sphere.radial_segments = 8
	sphere.rings = 4
	var core := ShaderMaterial.new()
	core.shader = CORE_SHADER
	core.set_shader_parameter("deep", Vector3(0.02, 0.35, 0.18))
	core.set_shader_parameter("mid", Vector3(0.15, 0.85, 0.5))
	core.set_shader_parameter("hot", Vector3(0.75, 1.0, 0.85))
	_core = _mesh(sphere, core)
	var shell := SphereMesh.new()
	shell.radius = radius * 1.5
	shell.height = radius * 3.0
	_mesh(shell, _glow(0, Color(0.2, 1.0, 0.55), 1.0))
	_light = OmniLight3D.new()
	_light.light_color = Color(0.3, 1.0, 0.6)
	_light.light_energy = 1.4
	_light.omni_range = 2.6
	add_child(_light)
	scale = Vector3.ONE * 0.3
	create_tween().tween_property(self, "scale", Vector3.ONE, 0.15)


func _physics_process(delta: float) -> void:
	if _done:
		return
	_t += delta
	if target and is_instance_valid(target):
		var want := (target.global_position + Vector3.UP * 1.0 - global_position)
		want.y *= 0.5
		if want.length() > 0.1:
			want = want.normalized()
			var ang := direction.angle_to(want)
			if ang > 0.0001:
				direction = direction.slerp(want, minf(1.0, homing * delta / ang)).normalized()
		# попадание в героиню: расстояние до её капсулы
		var p := target.global_position
		var closest := Vector3(p.x, clampf(global_position.y, p.y + 0.4, p.y + 1.4), p.z)
		if global_position.distance_to(closest) < radius + 0.42 and target.has_method("take_damage"):
			target.take_damage(damage, global_position - direction)
			_pop()
			return
	var step := direction * speed * delta
	var q := PhysicsRayQueryParameters3D.create(global_position, global_position + step + direction * radius)
	q.collision_mask = 1  # только мир (стены-границы на слое 2 и враги на слое 3 не мешают)
	if target:
		q.exclude = [target.get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if not hit.is_empty():
		global_position = hit.position - direction * radius
		_pop()
		return
	global_position += step
	_traveled += step.length()
	if _traveled > max_distance:
		_pop()


func _process(delta: float) -> void:
	if not _done:
		_core.rotate_y(delta * 4.0)
		_light.light_energy = 1.4 + sin(_t * 25.0) * 0.2


func _pop() -> void:
	_done = true
	var tw := create_tween().set_parallel(true)
	tw.tween_property(self, "scale", Vector3.ONE * 2.0, 0.2).set_ease(Tween.EASE_OUT)
	tw.tween_method(func(v: float) -> void:
		for m in _mats:
			m.set_shader_parameter("fade", v), 1.0, 0.0, 0.2)
	tw.tween_property(_light, "light_energy", 0.0, 0.2)
	tw.chain().tween_callback(queue_free)
	_core.visible = false


func _mesh(mesh: Mesh, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	return mi


func _glow(mode: int, color: Color, intensity: float) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = GLOW_SHADER
	m.set_shader_parameter("mode", mode)
	m.set_shader_parameter("color", color)
	m.set_shader_parameter("intensity", intensity)
	_mats.append(m)
	return m
