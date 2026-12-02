class_name Atmosphere
extends RefCounted
## Атмосфера как на рендере HadesArena (Art): остров парит над сиреневой бездной,
## внизу плывут облака, сквозь листву падают лучи света, в воздухе летают искры.
## Всё строится кодом при запуске, без новых моделей: облака — один MultiMesh
## (1 вызов отрисовки), лучи — несколько полупрозрачных полос, искры — CPUParticles3D.

const TOON := preload("res://shaders/toon_material.tres")
const SHAFT_SHADER := preload("res://shaders/light_shaft.gdshader")
const ABYSS_SHADER := preload("res://shaders/abyss.gdshader")

## Цвет облаков из HadesArena.blend (материал Cloud), в sRGB.
const CLOUD_COLOR := Color(0.74, 0.72, 0.94)
const SEED := 4242


## world_aabb — границы острова (стартовая зона + арена) в мировых координатах.
## sun — направление, куда светит солнце (для лучей), camera — игровая камера.
static func build(parent: Node3D, world_aabb: AABB, sun_dir: Vector3, camera: Camera3D, shaft_spots: Array) -> Node3D:
	var root := Node3D.new()
	root.name = "Atmosphere"
	parent.add_child(root)
	_add_abyss(root, world_aabb)
	_add_clouds(root, world_aabb)
	_add_shafts(root, sun_dir, camera, shaft_spots)
	return root


## Искры-светлячки: летают вокруг цели (игрока), поэтому всегда в кадре.
static func add_motes(target: Node3D) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.name = "Motes"
	p.amount = 70
	p.lifetime = 7.0
	p.preprocess = 7.0
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(18, 2.5, 18)
	p.direction = Vector3.UP
	p.spread = 60.0
	p.gravity = Vector3(0, 0.05, 0)
	p.initial_velocity_min = 0.1
	p.initial_velocity_max = 0.35
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.2
	var curve := Curve.new()
	curve.add_point(Vector2(0, 0))
	curve.add_point(Vector2(0.2, 1))
	curve.add_point(Vector2(0.8, 1))
	curve.add_point(Vector2(1, 0))
	p.scale_amount_curve = curve
	var quad := QuadMesh.new()
	quad.size = Vector2(0.14, 0.14)
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.vertex_color_use_as_albedo = true
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1))
	g.set_color(1, Color(1, 1, 1, 0))
	var tex := GradientTexture2D.new()
	tex.gradient = g
	tex.fill = GradientTexture2D.FILL_RADIAL
	tex.fill_from = Vector2(0.5, 0.5)
	tex.fill_to = Vector2(1.0, 0.5)
	tex.width = 32
	tex.height = 32
	mat.albedo_texture = tex
	quad.material = mat
	p.mesh = quad
	var colors := Gradient.new()
	colors.set_color(0, Color(1.0, 0.98, 0.85))
	colors.set_color(1, Color(1.0, 0.75, 0.85))
	p.color_initial_ramp = colors
	p.position = Vector3(0, 1.5, 0)
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	target.add_child(p)
	return p


static func _add_abyss(root: Node3D, aabb: AABB) -> void:
	var plane := MeshInstance3D.new()
	plane.name = "Abyss"
	var pm := PlaneMesh.new()
	pm.size = Vector2(600, 600)
	plane.mesh = pm
	var mat := ShaderMaterial.new()
	mat.shader = ABYSS_SHADER
	mat.set_shader_parameter("center", Vector2(aabb.get_center().x, aabb.get_center().z))
	mat.set_shader_parameter("radius", maxf(aabb.size.x, aabb.size.z) * 0.75)
	plane.material_override = mat
	plane.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	plane.position = Vector3(aabb.get_center().x, aabb.position.y - 40.0, aabb.get_center().z)
	root.add_child(plane)


static func _add_clouds(root: Node3D, aabb: AABB) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = SEED
	var sphere := SphereMesh.new()
	sphere.radial_segments = 16
	sphere.rings = 8
	var mat := (TOON as ShaderMaterial).duplicate() as ShaderMaterial
	mat.set_shader_parameter("use_base_color", true)
	mat.set_shader_parameter("base_color", CLOUD_COLOR)
	mat.set_shader_parameter("shadow_tint_stone", Vector3(0.5, 0.47, 0.82))
	mat.set_shader_parameter("lit_tint", Vector3(1.05, 1.0, 0.95))
	mat.set_shader_parameter("mottle_dark", Vector3(0.94, 0.94, 0.968))
	mat.set_shader_parameter("mottle_light", Vector3(1.06, 1.049, 0.996))
	sphere.material = mat

	var c := aabb.get_center()
	var half := Vector2(aabb.size.x, aabb.size.z) * 0.5
	var xforms: Array[Transform3D] = []
	# Облака кольцом вокруг острова и немного под ним, на разной глубине.
	var clusters := 64
	for i in clusters:
		var ang := TAU * float(i) / clusters + rng.randf_range(-0.05, 0.05)
		var ring := rng.randf_range(0.95, 1.35)
		# Облака чуть ниже уровня земли острова (0 м): иначе их закрывают обрывы.
		var pos := Vector3(c.x + cos(ang) * half.x * ring, rng.randf_range(-9.0, -2.5),
			c.z + sin(ang) * half.y * ring)
		var size := rng.randf_range(4.0, 8.0)
		for j in rng.randi_range(3, 6):
			var off := Vector3(rng.randf_range(-1, 1), rng.randf_range(-0.15, 0.25), rng.randf_range(-1, 1)) * size
			var s := size * rng.randf_range(0.5, 0.85)
			var b := Basis.from_euler(Vector3(0, rng.randf_range(0, TAU), 0)).scaled(Vector3(s, s * 0.42, s))
			xforms.append(Transform3D(b, pos + off))
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = sphere
	mm.instance_count = xforms.size()
	for i in xforms.size():
		mm.set_instance_transform(i, xforms[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "Clouds"
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(mmi)


static func _add_shafts(root: Node3D, sun_dir: Vector3, camera: Camera3D, spots: Array) -> void:
	var up := -sun_dir.normalized()  # вдоль луча, к солнцу
	var to_cam := camera.global_basis.z
	var face := (to_cam - up * to_cam.dot(up)).normalized()
	var side := up.cross(face).normalized()
	var mat := ShaderMaterial.new()
	mat.shader = SHAFT_SHADER
	var rng := RandomNumberGenerator.new()
	rng.seed = SEED + 1
	for spot in spots:
		var length := rng.randf_range(12.0, 16.0)
		var width := rng.randf_range(2.5, 4.5)
		var q := QuadMesh.new()
		q.size = Vector2(width, length)
		var mi := MeshInstance3D.new()
		mi.name = "LightShaft"
		mi.mesh = q
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		# Нижний конец луча — на земле в точке spot.
		var center: Vector3 = spot + up * (length * 0.5)
		mi.transform = Transform3D(Basis(side, up, face), center)
		root.add_child(mi)
