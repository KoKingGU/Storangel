class_name EnemyFx
extends RefCounted
## Эффекты боя с врагами: области атак на земле, цифры урона, брызги/пыль, вспышки.
## Всё строится кодом (без новых текстур), шейдеры — shaders/danger_zone.gdshader и fireball_glow.gdshader.

const ZONE_SHADER := preload("res://shaders/danger_zone.gdshader")
const GLOW_SHADER := preload("res://shaders/fireball_glow.gdshader")
const HEALTH_BAR := preload("res://shaders/health_bar.gdshader")


## Круг на земле радиусом radius (м). mode 0 — область удара, 1 — портал нырка.
static func zone(parent: Node, radius: float, mode := 0, color := Color(1.0, 0.32, 0.12)) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(radius * 2.0, radius * 2.0)
	mi.mesh = plane
	var m := ShaderMaterial.new()
	m.shader = ZONE_SHADER
	m.set_shader_parameter("mode", mode)
	m.set_shader_parameter("color", color)
	m.render_priority = 4
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.top_level = true
	parent.add_child(mi)
	return mi


static func zone_param(z: MeshInstance3D, param: String, v: Variant) -> void:
	if is_instance_valid(z):
		(z.material_override as ShaderMaterial).set_shader_parameter(param, v)


## Полоска здоровья над врагом (тот же шейдер, что у манекена).
static func health_bar(parent: Node3D, height: float, width := 1.0) -> MeshInstance3D:
	var bar := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(width, 0.12)
	bar.mesh = quad
	var m := ShaderMaterial.new()
	m.shader = HEALTH_BAR
	m.render_priority = 10
	m.set_shader_parameter("size", Vector2(width, 0.12))
	bar.material_override = m
	bar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	bar.position.y = height
	parent.add_child(bar)
	return bar


## Всплывающая цифра урона. color — цвет цифры (жёлтая — по врагу, красная — по герою).
static func number(world: Node, pos: Vector3, amount: float, heavy := false,
		color := Color(1.0, 0.9, 0.55)) -> Label3D:
	var l := Label3D.new()
	l.text = str(int(round(amount)))
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.render_priority = 20
	l.outline_render_priority = 19
	l.font_size = 132 if heavy else 72
	l.outline_size = 24 if heavy else 18
	l.pixel_size = 0.008
	l.modulate = Color(1.0, 0.5, 0.2) if heavy else color
	l.outline_modulate = Color(0.35, 0.02, 0.08)
	world.add_child(l)
	l.global_position = pos + Vector3(randf_range(-0.3, 0.3), 0.0, randf_range(-0.3, 0.3))
	var tw := l.create_tween().set_parallel(true)
	l.scale = Vector3.ONE * 1.5
	tw.tween_property(l, "scale", Vector3.ONE, 0.15).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_property(l, "global_position", l.global_position + Vector3.UP * 0.9, 0.8) \
		.set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(l, "modulate:a", 0.0, 0.3).set_delay(0.5)
	tw.tween_property(l, "outline_modulate:a", 0.0, 0.3).set_delay(0.5)
	tw.chain().tween_callback(l.queue_free)
	return l


## Короткая надпись над головой (например «Оглушён», «Вырвался!»).
static func popup(world: Node, pos: Vector3, text: String, color := Color(1.0, 0.95, 0.7), size := 64) -> void:
	var l := Label3D.new()
	l.text = text
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.render_priority = 21
	l.outline_render_priority = 20
	l.font_size = size
	l.outline_size = 16
	l.pixel_size = 0.008
	l.modulate = color
	l.outline_modulate = Color(0.1, 0.05, 0.1)
	world.add_child(l)
	l.global_position = pos
	var tw := l.create_tween().set_parallel(true)
	tw.tween_property(l, "global_position", pos + Vector3.UP * 0.6, 1.0).set_ease(Tween.EASE_OUT)
	tw.tween_property(l, "modulate:a", 0.0, 0.35).set_delay(0.75)
	tw.tween_property(l, "outline_modulate:a", 0.0, 0.35).set_delay(0.75)
	tw.chain().tween_callback(l.queue_free)


## Брызги/обломки из земли (выскок босса, приземление): частицы-осколки и кольцо-волна.
static func burst(world: Node, pos: Vector3, radius: float, color := Color(0.55, 0.35, 1.0),
		chunks := Color(0.42, 0.36, 0.33)) -> void:
	var root := Node3D.new()
	world.add_child(root)
	root.global_position = pos + Vector3.UP * 0.08
	var p := CPUParticles3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(0.16, 0.12, 0.14)
	p.mesh = box
	var bm := StandardMaterial3D.new()
	bm.albedo_color = chunks
	p.material_override = bm
	p.amount = int(10 + radius * 6)
	p.lifetime = 0.8
	p.one_shot = true
	p.explosiveness = 1.0
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = radius * 0.5
	p.direction = Vector3.UP
	p.spread = 40.0
	p.initial_velocity_min = 4.0
	p.initial_velocity_max = 8.0
	p.angular_velocity_min = -400.0
	p.angular_velocity_max = 400.0
	p.gravity = Vector3(0, -20, 0)
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.6
	root.add_child(p)
	p.emitting = true
	var ring := MeshInstance3D.new()
	var torus := TorusMesh.new()
	torus.inner_radius = 0.9
	torus.outer_radius = 1.0
	torus.rings = 40
	torus.ring_segments = 6
	ring.mesh = torus
	var gm := ShaderMaterial.new()
	gm.shader = GLOW_SHADER
	gm.set_shader_parameter("mode", 1)
	gm.set_shader_parameter("color", color)
	gm.set_shader_parameter("intensity", 1.3)
	ring.material_override = gm
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ring.scale = Vector3(0.3, 0.05, 0.3)
	root.add_child(ring)
	var tw := root.create_tween().set_parallel(true)
	tw.tween_property(ring, "scale", Vector3(radius * 1.2, 0.05, radius * 1.2), 0.4) \
		.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tw.tween_method(func(v: float): gm.set_shader_parameter("fade", v), 1.0, 0.0, 0.45)
	tw.chain().tween_interval(0.5)
	tw.chain().tween_callback(root.queue_free)


## Тряска камеры (если у родителя камеры есть shake()).
static func shake(node: Node, strength: float) -> void:
	var cam := node.get_viewport().get_camera_3d()
	if cam and cam.get_parent() and cam.get_parent().has_method("shake"):
		cam.get_parent().shake(strength)
