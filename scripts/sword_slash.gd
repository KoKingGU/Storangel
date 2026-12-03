class_name SwordSlash
extends Node3D
## След удара мечом (как в видео-референсе): синяя светящаяся дуга прорисовывается вслед за клинком,
## в точке удара — оранжевая вспышка-звезда и искры, затем всё гаснет и удаляется.
## Дуга лежит в локальной плоскости XZ узла: угол 0° — вперёд (+Z), 90° — влево (+X).
## Для вертикального удара узел поворачивают (см. player.gd).

const SLASH_SHADER := preload("res://shaders/sword_slash.gdshader")
const GLOW_SHADER := preload("res://shaders/fireball_glow.gdshader")
const SEGMENTS := 28

var from_deg := -100.0
var to_deg := 90.0
var inner := 0.45
var outer := 1.5
## За сколько секунд дуга прорисовывается (длительность взмаха).
var sweep_time := 0.12
## Где на дуге вспышка (0..1).
var spark_at := 0.6

var _mat: ShaderMaterial


## Создаёт след в мире. xform — положение и поворот плоскости дуги (обычно от тела героя).
static func spawn(world: Node, xform: Transform3D, from_angle: float, to_angle: float,
		r_in: float, r_out: float, time: float, spark := 0.6) -> SwordSlash:
	var s := SwordSlash.new()
	s.from_deg = from_angle
	s.to_deg = to_angle
	s.inner = r_in
	s.outer = r_out
	s.sweep_time = time
	s.spark_at = spark
	world.add_child(s)
	s.global_transform = xform
	return s


## Невидимые образцы материалов: main.gd при загрузке прогревает все материалы сцены,
## и шейдеры следа компилируются заранее (иначе в браузере первый удар «замирает»).
static func make_prewarm_holder() -> Node3D:
	var holder := Node3D.new()
	holder.name = "SlashPrewarm"
	holder.visible = false
	var quad := QuadMesh.new()
	quad.size = Vector2(0.01, 0.01)
	for m in [_slash_material(), _glow_material(2, Color(1.0, 0.55, 0.15), 2.2, true),
			_glow_material(1, Color(1.0, 0.7, 0.3), 1.6, false)]:
		var mi := MeshInstance3D.new()
		mi.mesh = quad
		mi.material_override = m
		holder.add_child(mi)
	return holder


func _ready() -> void:
	_mat = _slash_material()
	var mi := MeshInstance3D.new()
	mi.mesh = _build_arc()
	mi.material_override = _mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	_mat.set_shader_parameter("reveal", 0.0)
	var tw := create_tween()
	tw.tween_method(func(v: float): _mat.set_shader_parameter("reveal", v), 0.0, 1.0, sweep_time)
	tw.tween_method(func(v: float): _mat.set_shader_parameter("fade", v), 0.0, 1.0, 0.28)
	tw.tween_interval(0.2)  # даём искрам долететь
	tw.tween_callback(queue_free)
	get_tree().create_timer(sweep_time * spark_at).timeout.connect(_spark)


func _build_arc() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var prev_in := Vector3.ZERO
	var prev_out := Vector3.ZERO
	for i in SEGMENTS + 1:
		var t := float(i) / SEGMENTS
		var a := deg_to_rad(lerpf(from_deg, to_deg, t))
		var d := Vector3(sin(a), 0.0, cos(a))
		# Дуга чуть шире в середине взмаха — как мазок.
		var w := 1.0 + 0.12 * sin(t * PI)
		var p_in := d * inner
		var p_out := d * outer * w
		if i > 0:
			var t0 := float(i - 1) / SEGMENTS
			for v in [[prev_in, t0, 0.0], [prev_out, t0, 1.0], [p_out, t, 1.0],
					[prev_in, t0, 0.0], [p_out, t, 1.0], [p_in, t, 0.0]]:
				st.set_uv(Vector2(v[1], v[2]))
				st.add_vertex(v[0])
		prev_in = p_in
		prev_out = p_out
	return st.commit()


func _spark() -> void:
	if not is_inside_tree():
		return
	var a := deg_to_rad(lerpf(from_deg, to_deg, spark_at))
	var p := Vector3(sin(a), 0.0, cos(a)) * outer
	var full_ring := absf(to_deg - from_deg) >= 359.0
	if full_ring:
		p = Vector3.ZERO  # волна по земле: вспышка и искры из центра, вверх
	# Вспышка-звезда, лицом к камере
	var quad := QuadMesh.new()
	quad.size = Vector2(1.3, 1.3)
	var star_mat := _glow_material(2, Color(1.0, 0.55, 0.15), 2.2, true)
	var star := MeshInstance3D.new()
	star.mesh = quad
	star.material_override = star_mat
	star.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	star.position = p
	star.scale = Vector3.ONE * 0.5
	add_child(star)
	var tw := create_tween().set_parallel()
	tw.tween_property(star, "scale", Vector3.ONE * 1.3, 0.18).set_ease(Tween.EASE_OUT)
	tw.tween_method(func(v: float): star_mat.set_shader_parameter("fade", v), 1.0, 0.0, 0.22)
	# Искры
	var sparks := CPUParticles3D.new()
	var shard := PrismMesh.new()
	shard.size = Vector3(0.03, 0.1, 0.03)
	sparks.mesh = shard
	sparks.material_override = _glow_material(1, Color(1.0, 0.7, 0.3), 1.6, false)
	sparks.amount = 14
	sparks.lifetime = 0.4
	sparks.one_shot = true
	sparks.explosiveness = 1.0
	sparks.direction = Vector3(0, 1, 0) if full_ring else Vector3(sin(a), 0.6, cos(a))
	sparks.spread = 55.0
	sparks.initial_velocity_min = 2.5
	sparks.initial_velocity_max = 5.0
	sparks.gravity = Vector3(0, -9.0, 0)
	sparks.particle_flag_align_y = true
	sparks.scale_amount_min = 0.6
	sparks.scale_amount_max = 1.2
	sparks.position = p
	add_child(sparks)
	sparks.emitting = true


static func _slash_material() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SLASH_SHADER
	return m


static func _glow_material(mode: int, c: Color, intensity: float, billboard: bool) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = GLOW_SHADER
	m.set_shader_parameter("mode", mode)
	m.set_shader_parameter("color", c)
	m.set_shader_parameter("intensity", intensity)
	m.set_shader_parameter("billboard", billboard)
	return m
