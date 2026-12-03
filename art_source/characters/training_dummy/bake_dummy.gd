extends SceneTree
var sk: Skeleton3D
func rotw(bn: String, axis: Vector3, deg: float):
	var b := sk.find_bone("mixamorig1_" + bn)
	var g := sk.get_bone_global_pose(b)
	var ng := Basis(axis, deg_to_rad(deg)) * g.basis
	var p := sk.get_bone_parent(b)
	var pg := sk.get_bone_global_pose(p).basis if p >= 0 else Basis()
	sk.set_bone_pose_rotation(b, (pg.inverse() * ng).get_rotation_quaternion())
	sk.force_update_all_bone_transforms()
var t := 0
func _process(_d):
	t += 1
	if t == 3: work()
	if t == 8: work2()
	return false
func _init():
	pass
func work():
	var n = load("res://dummy/Ch36_nonPBR.fbx").instantiate(); root.add_child(n)
	sk = n.get_node("Skeleton3D")
	var mi: MeshInstance3D = n.find_child("Ch36", true, false)
	rotw("LeftArm", Vector3.BACK, -68); rotw("RightArm", Vector3.BACK, 68)
	rotw("LeftArm", Vector3.UP, -8); rotw("RightArm", Vector3.UP, 8)
	rotw("LeftForeArm", Vector3.RIGHT, -12); rotw("RightForeArm", Vector3.RIGHT, -12)
	print('posed')
	set_meta('mi', mi)
func work2():
	var mi: MeshInstance3D = get_meta('mi')
	var baked: ArrayMesh = mi.bake_mesh_from_current_skeleton_pose()
	var mat := StandardMaterial3D.new(); mat.resource_name = "DummyBody"; mat.albedo_color = Color(0.86, 0.72, 0.52)
	print('baked')
	baked.surface_set_material(0, mat)
	var out := Node3D.new(); out.name = "TrainingDummy"
	var m := MeshInstance3D.new(); m.name = "DummyBody"; m.mesh = baked; out.add_child(m); m.owner = out
	var doc := GLTFDocument.new(); var st := GLTFState.new()
	print(doc.append_from_scene(out, st)); print(doc.write_to_filesystem(st, "res://dummy/TrainingDummy.glb"))
	print(baked.get_aabb())
	quit()
