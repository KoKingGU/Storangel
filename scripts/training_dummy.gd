extends StaticBody3D
## Тренировочный манекен: стоит на деревянной подставке, получает урон от огненного шара,
## качается от удара, мигает, показывает цифры урона и полоску здоровья.
## Не умирает: через REGEN_DELAY секунд без ударов здоровье восстанавливается.
## Состоит в группе "targetable" — его можно захватить в цель (Tab / ПКМ).

const MODEL := preload("res://assets/characters/training_dummy/TrainingDummy.glb")
const TOON_CHARACTER := preload("res://shaders/toon_character.gdshader")
const HEALTH_BAR := preload("res://shaders/health_bar.gdshader")

@export var max_hp := 100.0
## Через сколько секунд без ударов здоровье восстанавливается.
@export var regen_delay := 3.0
## Высота подставки (м).
const BASE_H := 0.14
const BODY_COLOR := Color(0.86, 0.72, 0.52)
const WOOD_COLOR := Color(0.45, 0.29, 0.18)
## Наибольший наклон от удара (рад).
const MAX_TILT := 0.4

var hp := 100.0
var _lag := 1.0
var _since_hit := 99.0
var _wobble: Node3D
var _tilt := Vector2.ZERO        # наклон (рад) вокруг X и Z
var _tilt_vel := Vector2.ZERO
var _flash := 0.0
var _body_mats: Array[ShaderMaterial] = []
var _bar: MeshInstance3D
var _bar_mat: ShaderMaterial
var _stack := 0          # сколько цифр появилось почти одновременно — следующую ставим выше
var _stack_time := 0.0
## Попадания почти в один момент (веер добивания) складываются в одну цифру.
const MERGE_TIME := 0.15
var _merge_label: Label3D
var _merge_amount := 0.0
var _merge_time := 0.0
var _merge_heavy := false


func _ready() -> void:
	add_to_group("targetable")
	hp = max_hp
	# Подставка
	var base := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.42
	cyl.bottom_radius = 0.48
	cyl.height = BASE_H
	cyl.radial_segments = 20
	base.mesh = cyl
	base.position.y = BASE_H * 0.5
	base.material_override = _toon(WOOD_COLOR)
	add_child(base)
	# Качающаяся часть: шарнир на верхней грани подставки
	_wobble = Node3D.new()
	_wobble.position.y = BASE_H
	add_child(_wobble)
	var model := MODEL.instantiate()
	_wobble.add_child(model)
	for node in model.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		var m := _toon(BODY_COLOR)
		_body_mats.append(m)
		mi.material_override = m
	# Столкновения: тело и подставка
	var body_shape := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.32
	cap.height = 1.75
	body_shape.shape = cap
	body_shape.position.y = BASE_H + 0.875
	add_child(body_shape)
	var base_shape := CollisionShape3D.new()
	var cs := CylinderShape3D.new()
	cs.radius = 0.48
	cs.height = BASE_H
	base_shape.shape = cs
	base_shape.position.y = BASE_H * 0.5
	add_child(base_shape)
	# Полоска здоровья над головой
	_bar = MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(1.0, 0.12)
	_bar.mesh = quad
	_bar_mat = ShaderMaterial.new()
	_bar_mat.shader = HEALTH_BAR
	_bar_mat.render_priority = 10
	_bar.material_override = _bar_mat
	_bar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_bar.position.y = BASE_H + 2.05
	add_child(_bar)


## Точка, куда целиться (грудь).
func aim_point() -> Vector3:
	return global_position + Vector3.UP * (BASE_H + 1.25)


## Получить удар: amount — урон, from_dir — направление полёта снаряда.
## heavy — тяжёлый удар (добивание комбо): крупнее цифра, сильнее качнётся.
func take_hit(amount: float, from_dir: Vector3 = Vector3.ZERO, heavy := false) -> void:
	hp = maxf(0.0, hp - amount)
	_since_hit = 0.0
	_flash = 1.0
	var d := Vector3(from_dir.x, 0.0, from_dir.z)
	if d.length() > 0.01:
		d = d.normalized()
		# Наклон «от удара»: вокруг оси, перпендикулярной направлению
		var axis := Vector3.UP.cross(d)
		_tilt_vel += Vector2(axis.x, axis.z) * (4.5 if heavy else 2.6)
	_spawn_number(amount, heavy)
	if hp <= 0.0:
		# «Сломали» — сильнее качнётся и сразу начнёт восстанавливаться
		_tilt_vel *= 1.6
		_since_hit = regen_delay


func _process(delta: float) -> void:
	_since_hit += delta
	_stack_time -= delta
	_merge_time -= delta
	if _stack_time <= 0.0:
		_stack = 0
	if _since_hit >= regen_delay and hp < max_hp:
		hp = minf(max_hp, hp + max_hp * delta * 1.5)
	var v := hp / max_hp
	if v >= _lag:
		_lag = v
	elif _since_hit > 0.35:
		_lag = move_toward(_lag, v, delta * 0.8)   # светлый след догоняет полоску
	_bar_mat.set_shader_parameter("value", hp / max_hp)
	_bar_mat.set_shader_parameter("lag", _lag)
	# Пружина наклона (мелкими шагами, чтобы не «разносило» при просадке FPS)
	var left := minf(delta, 0.1)
	while left > 0.0:
		var h := minf(left, 1.0 / 120.0)
		_tilt_vel += (-_tilt * 140.0 - _tilt_vel * 7.0) * h
		_tilt += _tilt_vel * h
		left -= h
	_tilt = _tilt.limit_length(MAX_TILT)
	_wobble.rotation = Vector3(_tilt.x, 0.0, _tilt.y)
	# Вспышка при ударе
	if _flash > 0.0:
		_flash = maxf(0.0, _flash - delta * 5.0)
		for m in _body_mats:
			m.set_shader_parameter("brightness", 1.0 + _flash * 0.9)
			m.set_shader_parameter("tint", Color(1.0, 1.0 - _flash * 0.45, 1.0 - _flash * 0.4))


func _toon(c: Color) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = TOON_CHARACTER
	m.set_shader_parameter("albedo", c)
	return m


## Всплывающая цифра урона.
func _spawn_number(amount: float, heavy := false) -> void:
	# Складываем только однотипные: тяжёлый удар добивания всегда своей крупной цифрой
	if _merge_time > 0.0 and heavy == _merge_heavy and is_instance_valid(_merge_label):
		_merge_amount += amount
		_merge_label.text = str(int(round(_merge_amount)))
		return
	var l := Label3D.new()
	l.text = str(int(round(amount)))
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.render_priority = 20
	l.outline_render_priority = 19
	l.font_size = 72
	l.outline_size = 18
	l.pixel_size = 0.008
	l.modulate = Color(1.0, 0.9, 0.55)
	if heavy:
		l.font_size = 132
		l.outline_size = 24
		l.modulate = Color(1.0, 0.5, 0.2)
	l.outline_modulate = Color(0.35, 0.02, 0.08)
	l.top_level = true
	add_child(l)
	# Одновременные попадания (веер добивания) — цифры лесенкой, чтобы не налезали друг на друга
	l.global_position = aim_point() + Vector3(randf_range(-0.35, 0.35), 0.5 + _stack * 0.42, randf_range(-0.35, 0.35))
	_stack += 1
	_stack_time = 0.25
	_merge_label = l
	_merge_amount = amount
	_merge_heavy = heavy
	_merge_time = MERGE_TIME
	var tw := l.create_tween().set_parallel(true)
	l.scale = Vector3.ONE * 1.5
	tw.tween_property(l, "scale", Vector3.ONE, 0.15).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.tween_property(l, "global_position", l.global_position + Vector3.UP * 0.9, 0.8).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(l, "modulate:a", 0.0, 0.3).set_delay(0.5)
	tw.tween_property(l, "outline_modulate:a", 0.0, 0.3).set_delay(0.5)
	tw.chain().tween_callback(l.queue_free)
