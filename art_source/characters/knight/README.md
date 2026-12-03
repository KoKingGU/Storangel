# Рыцарь — второй персонаж игрока

Сделан в Blender по листу персонажа от Art (`reference.png`): серебристые волосы, латы с золотой отделкой,
жёлтый плащ с крестом, синий табард, коричневые ремни с сумками, меч в ножнах на левом бедре.

![Рыцарь](preview.png)

- `KnightCharacter.blend` — модель (Blender 5.3), `build_knight.py` — скрипт, который её строит
  (модель процедурная: поменять цвета, пропорции или детали можно в скрипте и пересобрать).
- В игре: `assets/characters/knight/KnightCharacter.glb`, подключение — `scripts/characters.gd`.
- ~4 200 треугольников, один меш, 13 материалов (цвет без текстур), как у демоницы.
- **Скелет и анимации — те же, что у демоницы** (`art_source/characters/demon`): кости с именами
  `SkeletonProfileHumanoid`, анимации `Idle-loop`, `Walk-loop`, `Run-loop` (бег — тот же Mixamo Running).
  Кости крыльев и хвоста убраны, добавлены `Cape1-3` (плащ) и `TabardF` (табард спереди).
  Плащ на бегу поднимается ветром и колышется в такт шагам, табард уходит вперёд вместе с бедром.
- Веса костей у каждой детали доспеха взяты от ближайшей точки тела демоницы, поэтому доспех гнётся так же, как её тело.
- Голова и глаза — из тела демоницы (`Body`), остальное тело закрыто доспехом.

Как пересобрать:

```bash
blender -b --python art_source/characters/knight/build_knight.py
# или без Blender: pip install bpy==5.3.0 && python3 art_source/characters/knight/build_knight.py
```

Скрипт перезапишет `KnightCharacter.blend` и `assets/characters/knight/KnightCharacter.glb`.
