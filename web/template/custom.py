# Урезанный шаблон веб-экспорта Storangel (Godot без потоков, wasm32).
# Его собирает .github/workflows/web-template.yml и выкладывает в GitHub Release
# «web-template-<версия Godot>-<хэш этого файла>». Сборки игры (main и превью PR) берут его оттуда;
# если его ещё нет — используется обычный шаблон Godot (игра работает, просто файл движка больше).
#
# Если в игру добавится что-то из выключенного ниже (2D-физика, навигация,
# звук .ogg/.mp3, загрузка .glb/.jpg во время игры, сеть, VR) — включи нужный модуль/опцию здесь:
# после пуша шаблон пересоберётся сам (~1 час), а до этого сборки возьмут обычный шаблон.
# platform=web target=template_release lto=full задаются в командной строке (web-template.yml).
threads = "no"
arch = "wasm32"
production = "yes"
optimize = "size"
debug_symbols = "no"

# Ненужные игре части движка.
disable_physics_2d = "yes"
disable_navigation_2d = "yes"
disable_navigation_3d = "yes"
disable_xr = "yes"
# disable_advanced_gui не ставим: он убирает SubViewportContainer, через который рисуется игра.

# Модули: выключаем все, включаем только нужные игре.
modules_enabled_by_default = "no"
module_gdscript_enabled = "yes"         # скрипты
module_freetype_enabled = "yes"         # шрифты (надписи)
module_text_server_fb_enabled = "yes"   # простой вывод текста (кириллица работает)
module_godot_physics_3d_enabled = "yes" # 3D-физика (персонаж, мостик, границы карты)
module_noise_enabled = "yes"            # FastNoiseLite / NoiseTexture2D (облака, туман)
module_webp_enabled = "yes"             # текстуры без потерь
module_bcdec_enabled = "yes"            # распаковка сжатых текстур на телефонах без S3TC
module_svg_enabled = "yes"              # иконки стандартной темы интерфейса
