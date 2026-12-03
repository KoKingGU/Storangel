# Демоница — персонаж игрока

Сделана Art в Blender (`DemonCharacter.blend`, Blender 5.3), low-poly с плоской заливкой.
В игре: `assets/characters/demon/DemonCharacter.glb`, подключена в `scenes/main.tscn`
(узел `Player/Body/Model`), управление и анимации — `scripts/player.gd`.

- Рост около 1.7 м, ~8 600 треугольников, один меш, 10 материалов (цвет без текстур).
- Скелет 30 костей, имена по стандарту Godot `SkeletonProfileHumanoid` (Hips, Spine, Chest, Neck, Head,
  LeftUpperArm, LeftLowerArm, LeftHand, LeftUpperLeg …) + `Root`, крылья `LeftWing1/2`, `RightWing1/2`,
  хвост `Tail1…Tail6`. Чужие гуманоидные анимации (например, Mixamo) переносятся через Retarget → BoneMap.
- Анимации: `Idle-loop`, `Walk-loop`, `Run-loop`, `Cast` (жест удара, 17 кадров: замах — выброс рук на кадре 9 — возврат;
  в игре играет только для корпуса, рук и крыльев через `scripts/cast_gesture.gd`) (Godot при импорте убирает `-loop` и включает повтор).
  Бег — анимация Running с Mixamo (`Mixamo_Running.fbx`, In Place, 30 fps), перенесена на скелет демоницы
  в Blender (поворот каждой кости относительно T-позы); крылья прижаты назад и подрагивают, хвост поднят — добавлено поверх.
  Цикл 38 кадров (два шага по ~0.63 с), шаг ног совпадает со скоростью ~5.6 м/с (`RUN_ANIM_SPEED` в `scripts/player.gd`).
- Модель смотрит вдоль +Z.
- В игре материалы заменяются на `shaders/toon_character.gdshader` (тот же свет, что у локации),
  контуры рисует общий post-process.
- `BaseMesh.glb` — базовая фигура-манекен с тем же скелетом (без одежды, крыльев и хвоста)
  для будущих персонажей.

Как обновить модель: в Blender экспортировать коллекцию `Character` в glTF (.glb) с анимациями
(режим Actions) и заменить `assets/characters/demon/DemonCharacter.glb`.
