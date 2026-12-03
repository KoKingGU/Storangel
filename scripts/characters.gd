class_name Characters
## Список персонажей игрока и общие функции для их моделей (игрок и превью в меню выбора).
## Оба персонажа на одном скелете (art_source/characters/demon) с одинаковыми анимациями Idle / Walk / Run.

const TOON_CHARACTER := preload("res://shaders/toon_character.gdshader")
const SETTINGS_PATH := "user://settings.cfg"

const LIST := [
	{
		"id": "demon",
		"name": "Демоница",
		"desc": "Гримуар и огненные шары",
		"scene": preload("res://assets/characters/demon/DemonCharacter.glb"),
		"scale": 1.08,
		"weapon": "grimoire",
	},
	{
		"id": "knight",
		"name": "Рыцарь",
		"desc": "Меч: комбо из трёх ударов",
		"scene": preload("res://assets/characters/knight/KnightCharacter.glb"),
		"scale": 1.08,
		"weapon": "sword",
	},
]


static func index_of(id: String) -> int:
	for i in LIST.size():
		if LIST[i].id == id:
			return i
	return 0


## Последний выбранный персонаж (хранится в браузере между запусками).
static func load_choice() -> String:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS_PATH) == OK:
		return str(cfg.get_value("player", "character", LIST[0].id))
	return LIST[0].id


static func save_choice(id: String) -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS_PATH)
	cfg.set_value("player", "character", id)
	cfg.save(SETTINGS_PATH)


## Создаёт модель персонажа: масштаб, toon-материалы, зацикленные анимации.
static func instantiate(index: int) -> Node3D:
	var info: Dictionary = LIST[index]
	var model := (info.scene as PackedScene).instantiate() as Node3D
	model.name = "Model"
	model.scale = Vector3.ONE * float(info.scale)
	apply_toon(model)
	var anim := find_anim_player(model)
	if anim:
		# Анимации зациклены (суффикс -loop в .glb), но на всякий случай включаем повтор явно.
		for n in ["Idle", "Walk", "Run"]:
			var a := anim_name(anim, n)
			if a != "":
				anim.get_animation(a).loop_mode = Animation.LOOP_LINEAR
	return model


static func find_anim_player(root: Node) -> AnimationPlayer:
	return root.find_child("AnimationPlayer", true, false) as AnimationPlayer


## Имя анимации в AnimationPlayer: Godot убирает суффикс -loop при импорте, но поддерживаем оба варианта.
static func anim_name(anim: AnimationPlayer, base: String) -> String:
	if anim == null:
		return ""
	if anim.has_animation(base):
		return base
	if anim.has_animation(base + "-loop"):
		return base + "-loop"
	return ""


## Материалы модели (StandardMaterial3D из .glb) -> toon-шейдер с тем же цветом.
static func apply_toon(root: Node) -> void:
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi.mesh == null:
			continue
		for i in mi.mesh.get_surface_count():
			var src := mi.get_active_material(i)
			var mat := ShaderMaterial.new()
			mat.shader = TOON_CHARACTER
			if src is BaseMaterial3D:
				mat.set_shader_parameter("albedo", (src as BaseMaterial3D).albedo_color)
			mi.set_surface_override_material(i, mat)
