# Гримуар — оружие демоницы

Сделан Art в Blender (`Grimoire.blend`) по референсу: малиновая кожа, золотые уголки и кольца на корешке,
на обложке глаз в цветке из красных лепестков с золотыми лучами, рваные страницы, лента-закладка.

- `assets/weapons/grimoire/Grimoire_Closed.glb` — закрытый, ~1.3k треугольников, 26×35×8 см (в игре ×0.75).
- `assets/weapons/grimoire/Grimoire_Open.glb` — раскрытый с рунами, ~5.3k треугольников.
- Цвет — материалами без текстур; в игре они переводятся на `shaders/toon_character.gdshader`.
- Центр модели — середина книги; корешок по −X, высота книги по оси Z (Godot).

В игре: `scripts/grimoire.gd` висит на кости `LeftHand` (`BoneAttachment3D`, положение — `grimoire_offset`
в `scripts/player.gd`). Удар (J / ЛКМ) раскрывает книгу на 0.45 с и рисует круг руны на земле
(`shaders/rune_flash.gdshader`).
