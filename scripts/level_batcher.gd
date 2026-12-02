class_name LevelBatcher
extends RefCounted
## Оптимизация локации для веба: одинаковые модули (деревья, кусты, трава…)
## собираются в MultiMeshInstance3D — по одному вызову отрисовки на тип модуля
## в каждом квадрате карты вместо сотни отдельных объектов.
## Мелочь (трава, цветы, грибы, камешки) не отбрасывает тени.

## Размер квадрата (в метрах), на которые бьётся карта. Квадраты вне камеры не рисуются.
const CHUNK_SIZE := 24.0
## Модули без тени: на глаз разницы нет, а проход теней дешевле.
const NO_SHADOW_PREFIXES := [
	"grass_tuft", "flowers_", "mushrooms", "rock_small", "log", "stump",
]


## Заменяет повторяющиеся MeshInstance3D внутри root на MultiMesh.
## material_for(mi, surface) -> Material: какой материал ставить поверхности (или null = как в меше).
## Возвращает число объектов, которые были собраны в пачки.
static func batch(root: Node3D, material_for: Callable) -> int:
	var groups := {}  # [mesh, chunk] -> Array[MeshInstance3D]
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi.mesh == null or mi.get_child_count() > 0 or not mi.visible:
			continue
		var p := mi.global_position
		var chunk := Vector2i(floori(p.x / CHUNK_SIZE), floori(p.z / CHUNK_SIZE))
		var key := [mi.mesh, chunk]
		if not groups.has(key):
			groups[key] = []
		groups[key].append(mi)

	# Меши, которых в уровне всего один экземпляр, не трогаем.
	var mesh_counts := {}
	for key in groups:
		mesh_counts[key[0]] = mesh_counts.get(key[0], 0) + groups[key].size()

	var batched_meshes := {}  # исходный меш -> меш с подставленными материалами
	var batched := 0
	for key in groups:
		var mesh: Mesh = key[0]
		if mesh_counts[mesh] < 2:
			continue
		var list: Array = groups[key]
		var first := list[0] as MeshInstance3D
		if not batched_meshes.has(mesh):
			batched_meshes[mesh] = _mesh_with_materials(first, material_for)

		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = batched_meshes[mesh]
		mm.instance_count = list.size()
		for i in list.size():
			mm.set_instance_transform(i, root.global_transform.affine_inverse() * (list[i] as MeshInstance3D).global_transform)

		var mmi := MultiMeshInstance3D.new()
		mmi.name = "MM_%s_%d_%d" % [_module_name(first), key[1].x, key[1].y]
		mmi.multimesh = mm
		mmi.set_meta("module", _module_name(first))
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if _no_shadow(first) \
			else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		root.add_child(mmi)
		for mi in list:
			mi.get_parent().remove_child(mi)
			mi.queue_free()
		batched += list.size()
	return batched


## Имя модуля по имени узла: "tree_oak_A_012" -> "tree_oak_A".
static func _module_name(mi: Node) -> String:
	if mi.has_meta("module"):
		return mi.get_meta("module")
	var n := String(mi.name)
	var i := n.rfind("_")
	if i > 0 and n.substr(i + 1).is_valid_int():
		return n.substr(0, i)
	return n


static func _no_shadow(mi: Node) -> bool:
	var n := _module_name(mi)
	for prefix in NO_SHADOW_PREFIXES:
		if n.begins_with(prefix):
			return true
	return false


static func _mesh_with_materials(mi: MeshInstance3D, material_for: Callable) -> Mesh:
	var mesh := mi.mesh.duplicate() as Mesh
	for i in mesh.get_surface_count():
		var mat: Material = material_for.call(mi, i)
		if mat:
			mesh.surface_set_material(i, mat)
	return mesh
