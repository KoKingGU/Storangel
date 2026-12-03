extends Node3D
## Гримуар — оружие демоницы (assets/weapons/grimoire). Висит на кости руки (BoneAttachment3D).
## cast(): книга раскрывается, перед героиней вспыхивает руна, через полсекунды книга снова закрыта.

const CLOSED := preload("res://assets/weapons/grimoire/Grimoire_Closed.glb")
const OPEN := preload("res://assets/weapons/grimoire/Grimoire_Open.glb")
const FLASH_SHADER := preload("res://shaders/rune_flash.gdshader")

## Сколько книга остаётся раскрытой после удара (с).
@export var open_time := 0.45
@export var flash_time := 0.4

var _closed: Node3D
var _open: Node3D
var _timer := 0.0


func _ready() -> void:
	_closed = CLOSED.instantiate()
	_open = OPEN.instantiate()
	add_child(_closed)
	add_child(_open)
	_open.visible = false


func _process(delta: float) -> void:
	if _timer > 0.0:
		_timer -= delta
		if _timer <= 0.0:
			_open.visible = false
			_closed.visible = true


## Удар: раскрыть книгу и выпустить вспышку руны в точке `at` (мировые координаты) лицом к `facing`.
func cast(world: Node3D, at: Vector3, facing: Vector3) -> void:
	_closed.visible = false
	_open.visible = true
	_timer = open_time
	_spawn_flash(world, at, facing)


func _spawn_flash(world: Node3D, at: Vector3, facing: Vector3) -> void:
	var quad := QuadMesh.new()
	quad.size = Vector2(1.6, 1.6)
	var mat := ShaderMaterial.new()
	mat.shader = FLASH_SHADER
	var mi := MeshInstance3D.new()
	mi.mesh = quad
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	world.add_child(mi)
	# Руна лежит на земле перед героиней (как круг заклинания).
	mi.global_position = at
	mi.rotation = Vector3(-PI / 2.0, atan2(facing.x, facing.z), 0.0)
	mi.scale = Vector3.ONE * 0.4
	var tw := mi.create_tween()
	tw.set_parallel(true)
	tw.tween_property(mi, "scale", Vector3.ONE * 1.25, flash_time).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_method(func(v: float) -> void: mat.set_shader_parameter("fade", v), 1.0, 0.0, flash_time)
	tw.tween_method(func(v: float) -> void: mat.set_shader_parameter("spin", v), 0.0, 1.2, flash_time)
	tw.chain().tween_callback(mi.queue_free)
