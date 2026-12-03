extends RefCounted
## Этажи подземелья. Новый этаж: собрать его в Blender (art_source/dungeon/build_dungeon_floor.py,
## своя запись в LAYOUTS с FLOOR = N), положить floor_N.glb в assets/dungeon/ и добавить строку сюда.
## Игра читает только маркеры этажа (комнаты, двери, сундуки, ломаемые предметы, свет, вход и спуск),
## поэтому больше ничего менять не нужно: спуск с последнего этажа откроется сам, когда появится следующий.
##
##   name        — название для заставки при входе;
##   scene       — модель этажа (.glb из Blender);
##   brightness  — общая яркость камня (мрачность этажа), 1.0 — как на поверхности;
##   tint        — оттенок камня;
##   light_color — цвет пятен света от факелов и жаровен.

const FLOORS := [
	{
		"name": "Этаж 1 — Нижние залы",
		"scene": "res://assets/dungeon/floor_1.glb",
		"brightness": 0.78,
		"tint": Color(0.84, 0.86, 1.0),
		"light_color": Color(1.0, 0.62, 0.28),
	},
]


static func count() -> int:
	return FLOORS.size()


static func get_floor(i: int) -> Dictionary:
	return FLOORS[clampi(i, 0, FLOORS.size() - 1)]
