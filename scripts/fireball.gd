extends Node3D
## Кристальный огненный шар из гримуара (по референсу: гранёное красное ядро, светящаяся оболочка,
## закрученные ленты и осколки вокруг; в конце — вспышка-звезда и разлёт осколков).
## Летит прямо (или доворачивает к захваченной цели), взрывается при попадании во что-то твёрдое
## или через max_distance. Если у задетого объекта есть take_hit(урон, направление) — наносит урон.

const CORE_SHADER := preload("res://shaders/fireball_core.gdshader")
const GLOW_SHADER := preload("res://shaders/fireball_glow.gdshader")

@export var speed := 14.0
@export var max_distance := 12.0
@export var radius := 0.28
## Урон по цели: случайно от damage_min до damage_max.
@export var damage_min := 9.0
@export var damage_max := 14.0
## Как быстро шар доворачивает к захваченной цели (рад/с).
@export var homing := 5.0

var direction := Vector3.FORWARD
var exclude: Array[RID] = []
## Захваченная цель (узел с aim_point()), может быть null.
var target: Node3D
## Тяжёлый шар (добивание комбо): крупная цифра урона и сильнее качает цель.
var heavy := false

var _traveled := 0.0
var _t := 0.0
var _exploded := false
var _core: MeshInstance3D
var _shell: MeshInstance3D
var _rings: Array[MeshInstance3D] = []
var _shards: Node3D
var _light: OmniLight3D
var _glow_mats: Array[ShaderMaterial] = []


func _ready() -> void:
	# Гранёное ядро
	var sphere := SphereMesh.new()
	sphere.radius = radius
	sphere.height = radius * 2.0
	sphere.radial_segments = 9
	sphere.rings = 5
	var core_mat := ShaderMaterial.new()
	core_mat.shader = CORE_SHADER
	_core = _mesh(sphere, core_mat)
	# Светящаяся оболочка (ярче по краю)
	var shell := SphereMesh.new()
	shell.radius = radius * 1.3
	shell.height = radius * 2.6
	_shell = _mesh(shell, _glow(0, Color(1.0, 0.1, 0.25), 0.9))
	# Две закрученные ленты
	for i in 2:
		var torus := TorusMesh.new()
		torus.inner_radius = radius * 1.35
		torus.outer_radius = radius * 1.5
		torus.rings = 24
		torus.ring_segments = 4
		var ring := _mesh(torus, _glow(1, Color(1.0, 0.18, 0.32), 1.0))
		ring.rotation = Vector3(deg_to_rad(70.0 + i * 35.0), i * 1.2, deg_to_rad(20.0))
		_rings.append(ring)
	# Осколки по орбите
	_shards = Node3D.new()
	add_child(_shards)
	var shard_mesh := PrismMesh.new()
	shard_mesh.size = Vector3(0.06, 0.16, 0.06)
	var shard_mat := _glow(1, Color(1.0, 0.22, 0.38), 1.3)
	for i in 8:
		var s := MeshInstance3D.new()
		s.mesh = shard_mesh
		s.material_override = shard_mat
		s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var a := TAU * i / 8.0
		var r := radius * (1.6 + 0.25 * sin(i * 2.3))
		s.position = Vector3(cos(a) * r, sin(i * 1.7) * radius * 0.6, sin(a) * r)
		s.rotation = Vector3(randf() * TAU, randf() * TAU, randf() * TAU)
		_shards.add_child(s)
	# Красный свет на земле вокруг шара
	_light = OmniLight3D.new()
	_light.light_color = Color(1.0, 0.2, 0.3)
	_light.light_energy = 1.6 * (2.0 if heavy else 1.0)
	_light.omni_range = 3.0 * (2.0 if heavy else 1.0)
	add_child(_light)
	# Шар «рождается» из книги: быстро вырастает
	scale = Vector3.ONE * 0.25
	create_tween().tween_property(self, "scale", Vector3.ONE, 0.14).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


func _physics_process(delta: float) -> void:
	if _exploded:
		return
	if target and is_instance_valid(target) and target.has_method("aim_point"):
		var want: Vector3 = (target.aim_point() - global_position)
		if want.length() > 0.05:
			want = want.normalized()
			var ang := direction.angle_to(want)
			if ang > 0.0001:
				direction = direction.slerp(want, minf(1.0, homing * delta / ang)).normalized()
	var step := direction * speed * delta
	var from := global_position
	# Низкие предметы (горшки, ящики подземелья): шар летит на высоте груди и прошёл бы над ними,
	# а вылетает из книги сбоку от героини — поэтому задеваем всё ломаемое в метре от пути шара.
	var a2 := Vector2(from.x, from.z)
	var ab := Vector2(step.x, step.z)
	for n in get_tree().get_nodes_in_group("breakable"):
		var bp: Vector3 = (n as Node3D).global_position
		var dy := from.y - bp.y
		if dy < -0.3 or dy > 2.2:
			continue
		var p2 := Vector2(bp.x, bp.z)
		var k := clampf((p2 - a2).dot(ab) / maxf(ab.length_squared(), 1e-6), 0.0, 1.0)
		if (a2 + ab * k).distance_to(p2) < radius + 0.8:
			n.take_hit(randf_range(damage_min, damage_max), direction, heavy)
			global_position = from + step * k
			_explode()
			return
	var query := PhysicsRayQueryParameters3D.create(from, from + step + direction * radius * 0.6)
	query.exclude = exclude
	query.collision_mask = 1 | 4   # мир и враги; невидимые стены подземелья (слой 2) не мешают
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if not hit.is_empty():
		global_position = hit.position - direction * radius * 0.6
		var c: Object = hit.collider
		if c and c.has_method("take_hit"):
			c.take_hit(randf_range(damage_min, damage_max), direction, heavy)
		_explode()
		return
	global_position = from + step
	_traveled += step.length()
	if _traveled >= max_distance:
		_explode()


func _process(delta: float) -> void:
	_t += delta
	if _exploded:
		return
	_core.rotate_y(delta * 3.0)
	_core.rotate_x(delta * 1.7)
	_shards.rotate_y(delta * 6.0)
	for i in _rings.size():
		_rings[i].rotate_object_local(Vector3.UP, delta * (7.0 + i * 3.0))
	_light.light_energy = (1.6 + sin(_t * 30.0) * 0.25) * (2.0 if heavy else 1.0)


func _explode() -> void:
	_exploded = true
	_core.visible = false
	_shell.visible = false
	for r in _rings:
		r.visible = false
	# Вспышка-звезда, всегда лицом к камере
	var quad := QuadMesh.new()
	quad.size = Vector2(radius * 6.0, radius * 6.0)
	var star_mat := _glow(2, Color(1.0, 0.25, 0.4), 2.2)
	star_mat.set_shader_parameter("billboard", true)
	var star := _mesh(quad, star_mat)
	star.scale = Vector3.ONE * 0.4
	var tw := create_tween().set_parallel(true)
	tw.tween_property(star, "scale", Vector3.ONE * 1.3, 0.3).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	# Осколки разлетаются
	for s in _shards.get_children():
		var n := s as Node3D
		var out_dir := n.position.normalized()
		if out_dir.length() < 0.1:
			out_dir = Vector3.UP
		tw.tween_property(n, "position", n.position + out_dir * radius * 5.0, 0.35).set_ease(Tween.EASE_OUT)
	tw.tween_property(_light, "light_energy", 10.0 if heavy else 4.0, 0.06)
	if heavy:
		_heavy_blast(tw)
	tw.tween_method(_set_fade, 1.0, 0.0, 0.35).set_delay(0.05)
	tw.chain().tween_property(_light, "light_energy", 0.0, 0.1)
	tw.chain().tween_callback(queue_free)


## Взрыв тяжёлого шара (добивание комбо): вторая, повёрнутая звезда, ударная волна
## по земле и тряска камеры.
func _heavy_blast(tw: Tween) -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2(radius * 9.0, radius * 9.0)
	var m := _glow(2, Color(1.0, 0.45, 0.3), 2.6)
	m.set_shader_parameter("billboard", true)
	var star2 := _mesh(quad, m)
	star2.rotation.z = PI / 4.0
	star2.scale = Vector3.ONE * 0.3
	tw.tween_property(star2, "scale", Vector3.ONE * 1.2, 0.4).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	# Ударная волна — плоское кольцо у земли, расходится и гаснет
	var ring := TorusMesh.new()
	ring.inner_radius = 0.9
	ring.outer_radius = 1.0
	ring.rings = 48
	ring.ring_segments = 6
	var wave := MeshInstance3D.new()
	wave.mesh = ring
	wave.material_override = _glow(1, Color(1.0, 0.3, 0.35), 1.4)
	wave.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	wave.top_level = true
	add_child(wave)
	var ground := global_position
	var hit := get_world_3d().direct_space_state.intersect_ray(
			PhysicsRayQueryParameters3D.create(global_position, global_position + Vector3.DOWN * 4.0))
	if not hit.is_empty():
		ground = hit.position
	wave.global_position = ground + Vector3.UP * 0.08
	wave.scale = Vector3(0.3, 0.05, 0.3)
	tw.tween_property(wave, "scale", Vector3(3.6, 0.05, 3.6), 0.45).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	var cam := get_viewport().get_camera_3d()
	if cam and cam.get_parent() and cam.get_parent().has_method("shake"):
		cam.get_parent().shake(0.35)


func _set_fade(v: float) -> void:
	for m in _glow_mats:
		m.set_shader_parameter("fade", v)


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
	_glow_mats.append(m)
	return m
