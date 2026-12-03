extends StaticBody3D
## Ломаемый предмет подземелья (горшок, урна, ящик, бочка — модели из Props.glb, Blender).
## Разбивается огненным шаром или мечом (take_hit), рассыпается осколками и иногда роняет монеты.
## В группе "breakable" (не "targetable": захват цели на горшки не наводится).

const COIN := preload("res://scripts/coin.gd")

## Размеры коллизии по виду: [радиус, высота, ящик?]
const SHAPES := {
	"pot": [0.3, 0.66, false], "urn": [0.34, 1.05, false],
	"crate": [0.4, 0.8, true], "barrel": [0.38, 1.0, false],
}
## Цвет осколков (sRGB).
const SHARD_COLORS := {
	"pot": Color(0.72, 0.4, 0.25), "urn": Color(0.22, 0.28, 0.6),
	"crate": Color(0.5, 0.35, 0.22), "barrel": Color(0.45, 0.31, 0.2),
}
const COIN_CHANCE := 0.4

var kind := "pot"
var mesh: Mesh
var coin_mesh: Mesh
var coin_material: Material
var player: Node3D
var material: Material

var _broken := false


func _ready() -> void:
	add_to_group("breakable")
	collision_layer = 1
	collision_mask = 0
	var info: Array = SHAPES.get(kind, SHAPES["pot"])
	var cs := CollisionShape3D.new()
	if info[2]:
		var b := BoxShape3D.new()
		b.size = Vector3(info[0] * 2.0, info[1], info[0] * 2.0)
		cs.shape = b
	else:
		var c := CylinderShape3D.new()
		c.radius = info[0]
		c.height = info[1]
		cs.shape = c
	cs.position.y = info[1] * 0.5
	add_child(cs)
	var mi := MeshInstance3D.new()
	mi.name = "Model"
	mi.mesh = mesh
	if material:
		mi.material_override = material
	add_child(mi)


## Удар (огненный шар, меч) — сразу разбивается.
func take_hit(_amount: float = 0.0, from_dir: Vector3 = Vector3.ZERO, _heavy := false) -> void:
	if _broken:
		return
	_broken = true
	collision_layer = 0
	var info: Array = SHAPES.get(kind, SHAPES["pot"])
	_shards(info[1], from_dir)
	if randf() < COIN_CHANCE and coin_mesh:
		for i in randi_range(1, 3):
			_drop_coin()
	queue_free()


func _shards(h: float, from_dir: Vector3) -> void:
	var world := get_parent()
	var base := global_position
	var col: Color = SHARD_COLORS.get(kind, Color(0.6, 0.5, 0.4))
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_VERTEX
	var push := Vector3(from_dir.x, 0, from_dir.z).normalized() if from_dir.length() > 0.01 else Vector3.ZERO
	for i in 9:
		var s := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(randf_range(0.08, 0.2), randf_range(0.06, 0.16), randf_range(0.08, 0.2))
		s.mesh = bm
		s.material_override = mat
		s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		world.add_child(s)
		s.global_position = base + Vector3(randf_range(-0.2, 0.2), randf_range(0.1, h), randf_range(-0.2, 0.2))
		s.rotation = Vector3(randf() * TAU, randf() * TAU, randf() * TAU)
		var a := randf() * TAU
		var out := (Vector3(cos(a), 0, sin(a)) + push * 0.8).normalized() * randf_range(0.6, 1.6)
		var land := Vector3(s.global_position.x + out.x, base.y + 0.03, s.global_position.z + out.z)
		var peak := (s.global_position + land) * 0.5 + Vector3.UP * randf_range(0.3, 0.8)
		var p0 := s.global_position
		var spin := Vector3(randf_range(-9, 9), randf_range(-9, 9), randf_range(-9, 9))
		var r0 := s.rotation
		var tw := s.create_tween()
		# дуга осколка: квадратичная кривая p0 → вершина → земля, с вращением
		tw.tween_method(func(t: float) -> void:
			s.global_position = p0.lerp(peak, t).lerp(peak.lerp(land, t), t)
			s.rotation = r0 + spin * t * 0.45, 0.0, 1.0, 0.45)
		tw.tween_interval(randf_range(0.8, 1.6))
		tw.tween_property(s, "scale", Vector3.ZERO, 0.4)
		tw.tween_callback(s.queue_free)
	# облачко пыли
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.9
	p.amount = 12
	p.lifetime = 0.7
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.3
	p.direction = Vector3.UP
	p.spread = 80.0
	p.initial_velocity_min = 0.6
	p.initial_velocity_max = 1.6
	p.gravity = Vector3(0, -0.5, 0)
	var quad := QuadMesh.new()
	quad.size = Vector2(0.35, 0.35)
	var dm := StandardMaterial3D.new()
	dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dm.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	dm.albedo_color = Color(0.55, 0.52, 0.6, 0.45)
	quad.material = dm
	p.mesh = quad
	var curve := Curve.new()
	curve.add_point(Vector2(0, 0.6))
	curve.add_point(Vector2(1, 1.4))
	p.scale_amount_curve = curve
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	world.add_child(p)
	p.global_position = base + Vector3.UP * h * 0.5
	p.emitting = true
	p.get_tree().create_timer(1.2).timeout.connect(p.queue_free)


func _drop_coin() -> void:
	var c: Node3D = COIN.new()
	c.mesh = coin_mesh
	c.material = coin_material
	c.target = player
	get_parent().add_child(c)
	c.global_position = global_position + Vector3.UP * 0.3
