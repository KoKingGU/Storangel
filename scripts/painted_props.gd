class_name PaintedProps
extends RefCounted
## Прототип «рисованного» стиля: модули из списка заменяются плоскими спрайтами-картонками
## (assets/sprites/<модуль>.png + .json), повёрнутыми к камере. Камера всегда смотрит
## с одного ракурса, поэтому картинка выглядит как объёмный объект, но рисуется
## одним вызовом отрисовки на тип и может быть нарисована художником вручную.
##
## Картонка стоит вертикально (как настоящий предмет): игрок правильно заходит
## «за» дерево и «перед» ним, а тень на землю падает от силуэта спрайта.

const SHADER := preload("res://shaders/painted_sprite.gdshader")
const SPRITE_DIR := "res://assets/sprites/"


## Модули, у которых есть рисованный спрайт.
static func available_modules() -> PackedStringArray:
	var out := PackedStringArray()
	for f in DirAccess.get_files_at(SPRITE_DIR):
		if f.ends_with(".json"):
			out.append(f.get_basename())
	return out


## Строит спрайты для всех MeshInstance3D модулей из списка внутри root.
## Возвращает узел-контейнер со спрайтами (его можно прятать/показывать),
## а сами 3D-модули (обычные или уже собранные LevelBatcher-ом) прячет (visible = false),
## чтобы можно было переключаться обратно.
static func build(root: Node3D, camera: Camera3D) -> Node3D:
	var holder := Node3D.new()
	holder.name = "PaintedProps"
	root.add_child(holder)
	var modules := available_modules()
	var cam_basis := camera.global_basis
	# Поворот картонки: «вперёд» картонки смотрит на камеру по горизонтали.
	var to_cam := cam_basis.z
	var yaw := atan2(to_cam.x, to_cam.z)
	var pitch_cos := cam_basis.y.y        # насколько укорачивается вертикаль на экране
	var pitch_sin := cam_basis.z.y        # насколько земля «уезжает» вниз на экране

	var found := {}  # модуль -> Array[Transform3D] (в мировых координатах)
	var hide := []
	for node in root.find_children("*", "GeometryInstance3D", true, false):
		var mod := LevelBatcher._module_name(node)
		if not mod in modules:
			continue
		if not found.has(mod):
			found[mod] = []
		if node is MultiMeshInstance3D:
			var mm := (node as MultiMeshInstance3D).multimesh
			for i in mm.instance_count:
				found[mod].append(node.global_transform * mm.get_instance_transform(i))
		elif node is MeshInstance3D:
			found[mod].append(node.global_transform)
		else:
			continue
		hide.append(node)
	for node in hide:
		node.visible = false

	for mod in found:
		var meta: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(SPRITE_DIR + mod + ".json"))
		var tex := load(SPRITE_DIR + mod + ".png") as Texture2D
		var ppm: float = meta.ppm
		var w: float = meta.width / ppm
		var h_screen: float = meta.height / ppm
		var u0: float = meta.origin_px[0] / ppm
		var below: float = h_screen - meta.origin_px[1] / ppm  # сколько картинки ниже основания
		# Плоскость картонки сдвинута к камере так, чтобы вся картинка оказалась над землёй.
		var d: float = below / maxf(pitch_sin, 0.01)

		var quad := QuadMesh.new()
		quad.size = Vector2(w, h_screen / maxf(pitch_cos, 0.01))
		quad.center_offset = Vector3(w * 0.5 - u0, quad.size.y * 0.5, d)
		var mat := ShaderMaterial.new()
		mat.shader = SHADER
		mat.set_shader_parameter("sprite", tex)
		quad.material = mat

		var list: Array = found[mod]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = quad
		mm.instance_count = list.size()
		for i in list.size():
			var t: Transform3D = list[i]
			var s := t.basis.get_scale().x
			var sy := t.basis.get_scale().y  # деревья могут быть вытянуты по высоте
			# Зеркалим часть экземпляров для разнообразия (как случайный поворот у 3D).
			var flip := -1.0 if (hash(t.origin) % 2) == 1 else 1.0
			var b := Basis(Vector3.UP, yaw) * Basis.from_scale(Vector3(s * flip, sy, s))
			mm.set_instance_transform(i, root.global_transform.affine_inverse() * Transform3D(b, t.origin))
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "Sprites_" + mod
		mmi.multimesh = mm
		holder.add_child(mmi)
	return holder


## Переключение: true — рисованные спрайты, false — исходные 3D-модели.
static func set_enabled(root: Node3D, holder: Node3D, enabled: bool) -> void:
	holder.visible = enabled
	var modules := available_modules()
	for node in root.find_children("*", "GeometryInstance3D", true, false):
		if holder.is_ancestor_of(node):
			continue
		if LevelBatcher._module_name(node) in modules:
			node.visible = not enabled
