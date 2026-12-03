extends StaticBody3D
## Сундук (модель из Props.glb, Blender): подойди и нажми E. Крышка откидывается, золотая вспышка,
## из сундука вылетают монеты, героиня восстанавливает часть здоровья.

const COIN := preload("res://scripts/coin.gd")
const COINS := Vector2i(14, 20)
const HEAL := 30.0

var model: Node3D          # копия узла Chest из Props.glb (крышка — дочерний ChestLid)
var coin_mesh: Mesh
var coin_material: Material
var player: Node3D
var opened := false

var _lid: Node3D


func _ready() -> void:
	collision_layer = 1
	collision_mask = 0
	var cs := CollisionShape3D.new()
	var b := BoxShape3D.new()
	b.size = Vector3(1.35, 0.95, 0.9)
	cs.shape = b
	cs.position.y = 0.47
	add_child(cs)
	add_child(model)
	model.transform = Transform3D.IDENTITY
	_lid = model.find_child("ChestLid", true, false) as Node3D


func open() -> void:
	if opened:
		return
	opened = true
	if _lid:
		var tw := _lid.create_tween()
		tw.tween_property(_lid, "rotation:x", _lid.rotation.x - deg_to_rad(105.0), 0.45) \
			.set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_flash()
	if player and player.has_method("heal"):
		player.heal(HEAL)
	for i in randi_range(COINS.x, COINS.y):
		get_tree().create_timer(0.15 + i * 0.03).timeout.connect(_coin)


func _coin() -> void:
	if not is_inside_tree():
		return
	var c: Node3D = COIN.new()
	c.mesh = coin_mesh
	c.material = coin_material
	c.target = player
	get_parent().add_child(c)
	c.global_position = global_position + Vector3.UP * 0.7


## Золотой столб света из сундука.
func _flash() -> void:
	var beam := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.5
	cyl.bottom_radius = 0.7
	cyl.height = 3.0
	beam.mesh = cyl
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.albedo_color = Color(1.0, 0.8, 0.35, 0.6)
	beam.material_override = m
	beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(beam)
	beam.position.y = 2.0
	beam.scale = Vector3(0.2, 0.2, 0.2)
	var tw := beam.create_tween()
	tw.tween_property(beam, "scale", Vector3.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_property(m, "albedo_color:a", 0.0, 1.0)
	tw.tween_callback(beam.queue_free)
