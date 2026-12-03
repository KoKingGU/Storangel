extends Control
## Корень игры: мир всегда рисуется в SubViewport в полном разрешении экрана (чёткая картинка, без «мыла»).
## Качество не меняется ни клавишами, ни автоматически.
##
## Клавиши:
##   F3  — показать/скрыть FPS и статистику
##   C   — меню выбора персонажа (character_select.gd)
##   Esc — пауза (ui/main_menu.gd)
##
## Порядок экранов: главное меню (живой фон — облёт острова) → «Играть» → выбор героя → игра.
## Из главного меню и паузы открываются настройки (ui/settings_menu.gd).

## Защита только для очень больших экранов (больше 2560×1600, например 4K): там мир рисуется
## в 2560×1600 и растягивается, иначе видеокарта не справится. Обычные экраны — всегда 1:1.
const MAX_PIXELS := 2560 * 1600

@onready var _container: SubViewportContainer = $Game
@onready var _viewport: SubViewport = $Game/Viewport
@onready var _world = $Game/Viewport/World
@onready var _stats: Label = $UI/Stats
@onready var _select: Control = $UI/CharacterSelect
@onready var _player: CharacterBody3D = $Game/Viewport/World/Player
@onready var _outline: ShaderMaterial = preload("res://shaders/outline_material.tres")
@onready var _controls_label: Label = $UI/Controls
@onready var _game_camera: Camera3D = $Game/Viewport/World/CameraRig/Camera3D
@onready var _sun: DirectionalLight3D = $Game/Viewport/World/Sun

const MainMenu := preload("res://scripts/ui/main_menu.gd")
const SettingsMenu := preload("res://scripts/ui/settings_menu.gd")
const MenuCamera := preload("res://scripts/ui/menu_camera.gd")

enum Screen { MAIN, SELECT, GAME, PAUSE, SETTINGS }

var _screen := Screen.MAIN
var _menu: MainMenu
var _settings: SettingsMenu
var _menu_camera: Camera3D
var _select_from := Screen.MAIN    # куда вернуться из выбора героя по «Назад»
var _settings_from := Screen.MAIN  # куда вернуться из настроек


func _ready() -> void:
	_apply_resolution()
	get_viewport().size_changed.connect(_apply_resolution)
	_world.hint = $UI/Hint
	_world.ui = $UI
	($UI/Version as Label).text = "версия " + BuildInfo.VERSION
	# За меню уже стоит последний выбранный персонаж; пока открыто любое меню, игрок не ходит.
	_player.set_character(Characters.index_of(Characters.load_choice()))
	_select.chosen.connect(_on_hero_chosen)
	_select.back_requested.connect(func(): _go(_select_from))

	_menu_camera = MenuCamera.new()
	_menu_camera.name = "MenuCamera"
	_world.add_child(_menu_camera)

	_menu = MainMenu.new()
	_menu.name = "MainMenu"
	$UI.add_child(_menu)
	_menu.play_pressed.connect(func(): _open_select(Screen.MAIN))
	_menu.settings_pressed.connect(_open_settings)
	_menu.resume_pressed.connect(func(): _go(Screen.GAME))
	_menu.change_hero_pressed.connect(func(): _open_select(Screen.GAME))
	_menu.main_menu_pressed.connect(_to_main_menu)

	_settings = SettingsMenu.new()
	_settings.name = "SettingsMenu"
	$UI.add_child(_settings)
	_settings.closed.connect(func(): _go(_settings_from))

	Settings.changed.connect(_apply_settings)
	_apply_settings()
	_go(Screen.MAIN)


## Переключает экран: показывает нужное меню, прячет остальные, включает управление только в игре.
func _go(screen: Screen) -> void:
	_screen = screen
	if screen != Screen.SELECT and _select.visible:
		_select.close()
	if screen != Screen.SETTINGS:
		_settings.visible = false
	match screen:
		Screen.MAIN:
			_menu.open(MainMenu.Mode.MAIN)
		Screen.PAUSE:
			_menu.open(MainMenu.Mode.PAUSE)
		_:
			_menu.visible = false
	# Облёт острова — только за главным меню (и за экранами, открытыми из него).
	var cinematic := screen == Screen.MAIN \
		or (screen == Screen.SETTINGS and _settings_from == Screen.MAIN) \
		or (screen == Screen.SELECT and _select_from == Screen.MAIN)
	if cinematic and not _menu_camera.current:
		_menu_camera.activate(_game_camera, _sun)
	elif not cinematic and _menu_camera.current:
		_menu_camera.deactivate()
	# В игре управление включается, только если мир не занят переходом (портал, гибель героини).
	_player.controls_enabled = screen == Screen.GAME and not _world_busy()
	_apply_settings()


func _world_busy() -> bool:
	return bool(_world.get("_busy"))


## «Главное меню» из паузы: если героиня в подземелье, забег заканчивается и она возвращается на остров
## (за главным меню камера облетает именно остров).
func _to_main_menu() -> void:
	if bool(_world.get("_in_dungeon")) and not _world_busy() and _world.has_method("_return_home"):
		_world._return_home(_world._spawn_transform())
	_go(Screen.MAIN)


func _open_select(from: Screen) -> void:
	_select_from = from
	_menu.visible = false
	_select.open()
	_go(Screen.SELECT)


func _open_settings(tab: int) -> void:
	_settings_from = _screen
	_menu.visible = false
	_settings.open(tab)
	_go(Screen.SETTINGS)


func _on_hero_chosen(index: int) -> void:
	_player.set_character(index)
	_go(Screen.GAME)


func _apply_settings() -> void:
	_controls_label.visible = Settings.show_controls and _screen == Screen.GAME
	# Полоска здоровья, золото и подсказки не просвечивают сквозь меню (прячем прозрачностью,
	# чтобы не спорить с main.gd, который сам включает и выключает их видимость).
	for n in ["HealthBar", "Gold", "Hint"]:
		var c := get_node_or_null("UI/" + n) as CanvasItem
		if c:
			c.modulate.a = 1.0 if _screen == Screen.GAME else 0.0
	_stats.visible = Settings.show_fps
	_controls_label.text = "%s — ходьба   ·   %s / ЛКМ — удар   ·   %s / ПКМ — захват цели   ·   %s — действие   ·   C — сменить героя   ·   Esc — меню" % [
		"".join([Settings.key_name(Settings.primary_key("move_forward")), Settings.key_name(Settings.primary_key("move_left")),
			Settings.key_name(Settings.primary_key("move_back")), Settings.key_name(Settings.primary_key("move_right"))]) + " / стрелки",
		Settings.key_name(Settings.primary_key("attack")),
		Settings.key_name(Settings.primary_key("lock_target")),
		Settings.key_name(Settings.primary_key("interact")),
	]


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	match event.physical_keycode:
		KEY_F3:
			Settings.set_value("show_fps", not Settings.show_fps)
		KEY_ESCAPE:
			if _screen == Screen.GAME:
				Settings.play_ui(&"back")
				_go(Screen.PAUSE)
			else:
				return
		KEY_C:
			if _screen == Screen.GAME:
				_open_select(Screen.GAME)
			else:
				return
		_:
			return
	get_viewport().set_input_as_handled()


func _process(_delta: float) -> void:
	# Переходы в мире (портал, гибель) сами включают управление по окончании — пока открыто меню, держим его выключенным.
	if _screen != Screen.GAME and _player.controls_enabled:
		_player.controls_enabled = false
	if _stats.visible:
		_stats.text = "FPS %d  |  мир %dx%d  |  вызовов отрисовки %d\nF3 — скрыть" % [
			Engine.get_frames_per_second(), _viewport.size.x, _viewport.size.y,
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),
		]


func _apply_resolution() -> void:
	# Раньше мир рисовался в разрешении от 1280×720 и растягивался на экран — отсюда «мыло».
	# Теперь размер считается в настоящих пикселях окна (с учётом Retina/масштаба браузера).
	var logical := get_viewport_rect().size
	var phys := Vector2(get_window().size)
	if logical.x < 1.0 or phys.x < 1.0:
		return
	var target := phys
	var k := minf(1.0, sqrt(float(MAX_PIXELS) / maxf(1.0, target.x * target.y)))
	target = (target * k).floor()
	_container.stretch = false
	_container.set_anchors_preset(Control.PRESET_TOP_LEFT)
	_viewport.size = Vector2i(target)
	_container.size = target
	_container.scale = logical / target
	_container.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_viewport.msaa_3d = Viewport.MSAA_2X  # сглаживание краёв
	# Толщина контура в пикселях растёт с разрешением, чтобы на большом экране линия не была ниточкой.
	_outline.set_shader_parameter("thickness", clampf(target.y / 720.0 * 1.6, 1.0, 3.0))
