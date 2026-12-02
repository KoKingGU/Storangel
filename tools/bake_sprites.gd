extends SceneTree
## Запекает модули в картинки с ракурса игровой камеры (основа для рисованных спрайтов).
## Запуск (нужен экран или xvfb, рендерер как в игре):
##   godot --rendering-driver opengl3 -s res://tools/bake_sprites.gd
## Результат: art_source/sprite_bakes/<модуль>_lit.png, _flat.png, _normal.png и .json (якорь, масштаб).
## Потом tools/paint_sprites.py превращает их в рисованные спрайты assets/sprites/.

const MODULES := [
	"column_ivy", "column_broken", "ruin_pillar",
	"tree_oak_A", "tree_oak_B", "tree_canopy_big", "tree_cypress", "tree_blossom", "tree_golden",
]
const PPM := 96.0  # пикселей на метр в запекании
const PAD := 0.6   # поля вокруг модуля, м
const OUT_DIR := "res://art_source/sprite_bakes/"

const TOON := preload("res://shaders/toon_material.tres")

var _vp: SubViewport
var _cam: Camera3D
var _holder: Node3D
var _queue := []
var _step := 0
var _current := {}
var _flat_mat: ShaderMaterial
var _normal_mat: ShaderMaterial


func _init() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT_DIR))
	var main := (load("res://scenes/main.tscn") as PackedScene).instantiate()
	var rig := main.get_node("Game/Viewport/World/CameraRig") as Node3D
	var gcam := rig.get_node("Camera3D") as Camera3D
	var cam_basis := (rig.transform.basis * gcam.transform.basis).orthonormalized()
	var sun := (main.get_node("Game/Viewport/World/Sun") as DirectionalLight3D).duplicate() as DirectionalLight3D
	main.free()

	_flat_mat = ShaderMaterial.new()
	_flat_mat.shader = Shader.new()
	_flat_mat.shader.code = "shader_type spatial; render_mode unshaded, cull_back;\nvoid fragment(){ ALBEDO = pow(COLOR.rgb, vec3(1.0/2.2)); }"

	_normal_mat = ShaderMaterial.new()
	_normal_mat.shader = Shader.new()
	# Нормали в осях камеры (x вправо, y вверх, z к зрителю) -> RGB.
	_normal_mat.shader.code = "shader_type spatial; render_mode unshaded, cull_back;\nvoid fragment(){ ALBEDO = pow(NORMAL * 0.5 + 0.5, vec3(2.2)); }"

	_vp = SubViewport.new()
	_vp.transparent_bg = true
	_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_vp.own_world_3d = true
	_vp.msaa_3d = Viewport.MSAA_4X
	root.add_child(_vp)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_CLEAR_COLOR
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.81, 0.9, 0.66)
	env.environment.ambient_light_energy = 0.2
	_vp.add_child(env)
	sun.shadow_enabled = true
	_vp.add_child(sun)
	_cam = Camera3D.new()
	_cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	_cam.basis = cam_basis
	_vp.add_child(_cam)
	_holder = Node3D.new()
	_vp.add_child(_holder)

	for m in MODULES:
		_queue.append([m, "lit"])
		_queue.append([m, "flat"])
		_queue.append([m, "normal"])


func _process(_delta: float) -> bool:
	if _step == 0:
		if _queue.is_empty():
			quit()
			return true
		var job = _queue.pop_front()
		_setup(job[0], job[1])
	_step += 1
	if _step == 4:  # пара кадров, чтобы отрисовалось
		var img := _vp.get_texture().get_image()
		var name: String = _current.name
		img.save_png(OUT_DIR + name + "_" + _current.pass + ".png")
		if _current.pass == "lit":
			var f := FileAccess.open(OUT_DIR + name + ".json", FileAccess.WRITE)
			f.store_string(JSON.stringify(_current.meta, "\t"))
		print("baked ", name, " ", _current.pass, " ", img.get_size())
		_step = 0
	return false


func _setup(name: String, pass_name: String) -> void:
	for c in _holder.get_children():
		c.free()
	var inst := (load("res://assets/start_zone/modules/%s.glb" % name) as PackedScene).instantiate() as Node3D
	_holder.add_child(inst)
	var aabb := AABB()
	var first := true
	for node in inst.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			mi.set_surface_override_material(i, {"lit": TOON, "flat": _flat_mat, "normal": _normal_mat}[pass_name])
		var a: AABB = mi.transform * mi.mesh.get_aabb()
		aabb = a if first else aabb.merge(a)
		first = false

	# Границы модуля в осях камеры.
	var right := _cam.basis.x
	var up := _cam.basis.y
	var minx := INF; var maxx := -INF; var miny := INF; var maxy := -INF
	for i in 8:
		var p := aabb.get_endpoint(i)
		minx = min(minx, p.dot(right)); maxx = max(maxx, p.dot(right))
		miny = min(miny, p.dot(up)); maxy = max(maxy, p.dot(up))
	minx -= PAD; maxx += PAD; miny -= PAD; maxy += PAD
	var w := int(ceil((maxx - minx) * PPM)); var h := int(ceil((maxy - miny) * PPM))
	_vp.size = Vector2i(w, h)
	_cam.keep_aspect = Camera3D.KEEP_HEIGHT
	_cam.size = h / PPM
	var cx := (minx + maxx) * 0.5; var cy := (miny + maxy) * 0.5
	_cam.position = right * cx + up * cy - _cam.basis.z * -40.0
	_cam.near = 1.0
	_cam.far = 100.0
	# Где на картинке оказывается точка (0,0,0) модуля — основание.
	var u0 := (0.0 - minx) * PPM
	var v0 := (maxy - 0.0) * PPM
	_current = {
		"name": name, "pass": pass_name,
		"meta": {"ppm": PPM, "width": w, "height": h, "origin_px": [u0, v0],
			"camera_pitch_cos": up.y, "camera_pitch_sin": -_cam.basis.z.y * -1.0},
	}
