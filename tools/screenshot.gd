extends SceneTree
## Скриншот игры в заданной точке (для сравнений до/после).
## xvfb-run godot --rendering-driver opengl3 --resolution 1600x900 -s res://tools/screenshot.gd -- out.png <x> <z> [пиксель]
var frames := 0
var scene
var a
func _init():
	a = OS.get_cmdline_user_args()
	scene = load("res://scenes/main.tscn").instantiate()
	scene.auto_quality = false
	if a.size() > 3: scene.pixel_size = int(a[3])
	root.add_child(scene)
func _process(d):
	frames += 1
	var p = scene.get_node("Game/Viewport/World/Player")
	if frames == 3:
		p.global_position = Vector3(float(a[1]), p.global_position.y + 3.0, float(a[2]))
	if frames == 90:
		root.get_texture().get_image().save_png(a[0])
		print("FPS?", Engine.get_frames_per_second())
		quit()
	return false
