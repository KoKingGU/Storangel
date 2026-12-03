"""
Storangel — подземелье, этаж 1 «Нижние залы»: большое мрачное подземелье из 11 комнат и коридоров.
Сборка в Blender 5.x тем же стилем, что и остальные локации: цвет в вершинах по ролям палитры, один
материал M_Stylized + материалы свечения (огонь, кристаллы, руны), фасетные формы.

Запуск в открытом Blender (пустая сцена — скрипт удаляет все объекты):
    exec(open(r"<папка>/build_dungeon_floor.py", encoding="utf-8").read(), {"OUT_DIR": r"<папка>", "FLOOR": 1})
Результат: <папка>/Godot/floor_1.glb, <папка>/Godot/Props.glb, <папка>/DungeonFloor_1.blend.

Новый этаж = новая запись в LAYOUTS (комнаты, коридоры) и, при желании, своя палитра в PALETTES.
Игра (scripts/dungeon.gd, scripts/dungeon_floors.gd) читает только маркеры, поэтому код не меняется.

Оси: X — вправо по экрану игры, Y — вверх по экрану (в Godot узел этажа повёрнут на 51°, как камера).
Клетка сетки = 1 м. Пол на высоте 0, стены — 3,5 м. Камера смотрит «вверх по карте» под 42°, поэтому
скала к югу от комнат (внизу экрана) ступенями опускается до 0,7 м и не закрывает героиню.

Маркеры (пустышки) для игры:
  PlayerSpawn, Ascent (круг возврата наверх), Descent (спуск на следующий этаж),
  Room_<nn>_<вид>[_<волны>] — центр комнаты, масштаб = половина размера (вид: start, fight, treasure, storage, exit),
  Door_<nn> — середина прохода между коридором и комнатой, масштаб X = половина ширины,
  Chest_<n>, Break_<pot|urn|crate|barrel>_<nnn>, Light_<nnn> (пятно света от огня, z — высота огня).
"""
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, Euler, noise

try:
    OUT = OUT_DIR  # noqa: F821
except NameError:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("dungeon_out")
try:
    FLOOR_N = FLOOR  # noqa: F821
except NameError:
    FLOOR_N = 1
os.makedirs(os.path.join(OUT, "Godot"), exist_ok=True)

rng = random.Random(9000 + FLOOR_N)

# ================================================================ LAYOUTS
# Комнаты: (номер, вид, x0, y0, x1, y1, волн). Коридоры: (x0, y0, x1, y1). Метры, целые.
LAYOUTS = {
    1: {
        "name": "Нижние залы",
        "rooms": [
            (0, "start", -6, -6, 6, 6, 0),
            (1, "fight", -8, 12, 8, 24, 1),
            (2, "fight", 14, 10, 26, 22, 2),
            (3, "treasure", 15, 28, 25, 36, 0),
            (4, "fight", -10, 30, 10, 46, 2),
            (5, "fight", -28, 32, -16, 44, 2),
            (6, "treasure", -27, 16, -17, 24, 0),
            (7, "fight", -9, 52, 9, 62, 2),
            (8, "fight", 16, 50, 28, 64, 2),
            (9, "exit", 14, 70, 30, 82, 2),
            (10, "storage", -20, 54, -12, 62, 0),
        ],
        "corridors": [
            (-2, 6, 2, 12), (8, 16, 14, 20), (18, 22, 22, 28), (-2, 24, 2, 30), (-16, 36, -10, 40),
            (-24, 24, -20, 32), (-2, 46, 2, 52), (9, 55, 16, 59), (20, 64, 24, 70), (-12, 55, -9, 59),
        ],
        "hall": 4,       # большой зал с колоннами
    },
}
L = LAYOUTS[FLOOR_N]
WALL_H = 3.5
MARGIN = 7

PALETTES = {
    1: {
        "floor_0": "#2b2d3a", "floor_1": "#34364a", "floor_2": "#3d3f55", "floor_3": "#24252f",
        "corr_0": "#3a3430", "corr_1": "#443c36", "corr_2": "#2f2a27",
        "wall_0": "#3a3d55", "wall_1": "#444a66", "wall_2": "#2f3247", "wall_dark": "#1f2030", "wall_cap": "#4d5270",
        "top_0": "#121218", "top_1": "#18181f", "top_rim": "#2a2a38",
        "moss": "#2d3f2c", "puddle": "#1d2a44", "puddle_l": "#34507a",
        "wood_d": "#4a3222", "wood": "#6b4a30", "wood_l": "#8a6440", "iron": "#3d3f47", "iron_l": "#6b6e78",
        "clay_d": "#6e3b2a", "clay": "#9a5536", "clay_l": "#c47a4a", "urn_d": "#22306a", "urn": "#2f3d7a",
        "gold_d": "#9a6418", "gold_l": "#f5c851", "bone": "#d9d2bd", "bone_d": "#a59d86",
        "cloth_d": "#4a121a", "cloth": "#6e1a24", "cloth_l": "#9e2a32",
        "stone_d": "#4b4f66", "stone": "#5e6380", "stone_l": "#7d83a3",
        "fire": "#ffb347", "fire_hot": "#ffe39a", "crystal": "#b98cff", "rune": "#7fd8ff", "seal": "#ff4d6d",
        "coal": "#2a1a14",
    },
}
PALETTE = PALETTES.get(FLOOR_N, PALETTES[1])


def lin(h):
    h = PALETTE.get(h, h).lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def mul(c, k):
    return tuple(max(0.0, x * k) for x in c)


def jit(c, amt=0.06):
    return mul(c, 1 + rng.uniform(-amt, amt))


def grad(c0, c1, z0, z1, amt=0.05, top=0.12):
    c0, c1 = lin(c0), lin(c1)
    return lambda cen, n: jit(mul(mix(c0, c1, (cen.z - z0) / max(1e-6, z1 - z0)), 1 + top * max(0.0, n.z) - 0.08 * max(0.0, -n.z)), amt)


def solid(h, amt=0.05):
    c = lin(h)
    return lambda cen, n: jit(mul(c, 1 + 0.1 * max(0.0, n.z) - 0.1 * max(0.0, -n.z)), amt)


# ---------------------------------------------------------------- materials
MATS = {}


def make_mat(name, emit=None, strength=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if hasattr(m, "use_nodes") and not m.node_tree:
        m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    p = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if p is None:
        p = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None) or nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(p.outputs[0], out.inputs["Surface"])
    p.inputs["Roughness"].default_value = 0.9
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Col"
    nt.links.new(a.outputs["Color"], p.inputs["Base Color"])
    if emit:
        p.inputs["Emission Color"].default_value = (*lin(emit), 1)
        p.inputs["Emission Strength"].default_value = strength
    MATS[name] = m
    return m


# ---------------------------------------------------------------- mesh builder
def M(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))


class MB:
    def __init__(self):
        self.v, self.f, self.c, self.m = [], [], [], []

    def add(self, bm, colfn, mat="M_Stylized"):
        bm.verts.index_update(); bm.normal_update()
        off = len(self.v)
        self.v += [v.co.copy() for v in bm.verts]
        for fc in bm.faces:
            self.f.append([v.index + off for v in fc.verts])
            self.c.append(colfn(fc.calc_center_median(), fc.normal))
            self.m.append(mat)
        bm.free()
        return self

    def quad(self, pts, col, mat="M_Stylized"):
        """Четырёхугольник по 4 точкам (против часовой, если смотреть с лицевой стороны) и готовому цвету."""
        off = len(self.v)
        self.v += [Vector(p) for p in pts]
        self.f.append([off, off + 1, off + 2, off + 3])
        self.c.append(col)
        self.m.append(mat)

    def build(self, name, coll):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.v], [], self.f)
        names = list(dict.fromkeys(self.m))
        for n in names:
            me.materials.append(MATS[n])
        me.polygons.foreach_set("material_index", [names.index(n) for n in self.m])
        attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        cols = []
        for p in me.polygons:
            c = self.c[p.index]
            cols += [c[0], c[1], c[2], 1.0] * p.loop_total
        attr.data.foreach_set("color", cols)
        me.color_attributes.active_color = attr
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob


def box(size, loc=(0, 0, 0), rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=M(loc, rot, size))
    return bm


def cyl(r1, r2, h, segs=8, loc=(0, 0, 0), rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=h,
                          matrix=M(loc, rot) @ Matrix.Translation((0, 0, h / 2)))
    return bm


def ico(r, loc=(0, 0, 0), scale=(1, 1, 1), sub=1, jitter=0.0, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0, matrix=Matrix())
    for v in bm.verts:
        v.co *= 1 + rng.uniform(-jitter, jitter)
    bmesh.ops.transform(bm, matrix=M(loc, rot, (r * scale[0], r * scale[1], r * scale[2])), verts=bm.verts)
    return bm


def spike(base, tip, r=0.05, segs=4):
    base, tip = Vector(base), Vector(tip)
    d = tip - base
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=segs, radius1=r, radius2=0.0, depth=d.length,
                          matrix=Matrix.Translation(base) @ q.to_matrix().to_4x4() @ Matrix.Translation((0, 0, d.length / 2)))
    return bm


def lathe(profile, segs=10, loc=(0, 0, 0)):
    """Тело вращения по профилю [(z, r), ...] — горшки, урны, жаровни."""
    bm = bmesh.new()
    rings = []
    for z, r in profile:
        rings.append([bm.verts.new((loc[0] + math.cos(6.283 * i / segs) * r, loc[1] + math.sin(6.283 * i / segs) * r, loc[2] + z))
                      for i in range(segs)])
    for a, b in zip(rings, rings[1:]):
        for i in range(segs):
            bm.faces.new([a[i], a[(i + 1) % segs], b[(i + 1) % segs], b[i]])
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def flames(mb, x, y, z, r=0.12, n=5, h=0.45):
    for i in range(n):
        a = i * 6.283 / n + rng.uniform(-0.3, 0.3)
        d = rng.uniform(0.0, r)
        hh = h * rng.uniform(0.6, 1.0)
        mb.add(spike((x + math.cos(a) * d, y + math.sin(a) * d, z), (x + math.cos(a) * d * 0.4, y + math.sin(a) * d * 0.4, z + hh), r * 0.7),
               solid("fire", 0), "M_Glow_Fire")
    mb.add(spike((x, y, z), (x, y, z + h * 1.2), r * 0.45), solid("fire_hot", 0), "M_Glow_Fire")


# ---------------------------------------------------------------- scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene
COL_MOD = bpy.data.collections.new("Modules"); scene.collection.children.link(COL_MOD)
COL_ZONE = bpy.data.collections.new(f"Floor_{FLOOR_N}"); scene.collection.children.link(COL_ZONE)
COL_COLL = bpy.data.collections.new("Colliders"); COL_ZONE.children.link(COL_COLL)
COL_DECOR = bpy.data.collections.new("Decor"); COL_ZONE.children.link(COL_DECOR)
COL_MARK = bpy.data.collections.new("Markers"); COL_ZONE.children.link(COL_MARK)
COL_PROPS = bpy.data.collections.new("Props"); scene.collection.children.link(COL_PROPS)

make_mat("M_Stylized")
make_mat("M_Glow_Fire", "#ff9a3c", 6.0)
make_mat("M_Glow_Crystal", "#b98cff", 5.0)
make_mat("M_Glow_Rune", "#7fd8ff", 5.0)
make_mat("M_Glow_Seal", "#ff4d6d", 5.0)

# ================================================================ GRID
FLOOR = {}   # (i, j) -> "room" | "corr"
ROOM_OF = {}  # (i, j) -> номер комнаты
for (rid, kind, x0, y0, x1, y1, waves) in L["rooms"]:
    for i in range(x0, x1):
        for j in range(y0, y1):
            FLOOR[i, j] = "room"
            ROOM_OF[i, j] = rid
for (x0, y0, x1, y1) in L["corridors"]:
    for i in range(x0, x1):
        for j in range(y0, y1):
            FLOOR.setdefault((i, j), "corr")
XS = [k[0] for k in FLOOR]; YS = [k[1] for k in FLOOR]
# Спуск на следующий этаж — колодец 4×4 м у северной стены комнаты-выхода (вход в колодец с юга).
_exit = next((r for r in L["rooms"] if r[1] == "exit"), None)
DESC = (int((_exit[2] + _exit[4]) // 2), _exit[5] - 4) if _exit else None   # центр колодца (целые метры)
PIT = set()
if DESC:
    for i in range(DESC[0] - 2, DESC[0] + 2):
        for j in range(DESC[1] - 2, DESC[1] + 2):
            PIT.add((i, j))
GX0, GX1, GY0, GY1 = min(XS) - MARGIN, max(XS) + MARGIN + 1, min(YS) - MARGIN, max(YS) + MARGIN + 1


def is_floor(i, j):
    return (i, j) in FLOOR


def rock_h(i, j):
    """Высота скалы в клетке: обычная стена 3,5 м; к югу от пола (внизу экрана) — ступени 0,7 / 1,6 / 2,5 м,
    чтобы скала не закрывала пол и героиню (камера смотрит вверх по карте под 42°)."""
    if is_floor(i, j):
        return 0.0
    for k in range(1, 5):
        if is_floor(i, j + k):
            return min(WALL_H, 0.7 + 0.9 * (k - 1))
    return WALL_H


H = {}
for i in range(GX0, GX1):
    for j in range(GY0, GY1):
        H[i, j] = rock_h(i, j)


def hgt(i, j):
    return H.get((i, j), WALL_H)


# ================================================================ FLOOR + ROCK MESH (кусками 16×16 — для отсечения камерой)
CH = 16
chunks = {}


def chunk(i, j):
    key = (i // CH, j // CH)
    if key not in chunks:
        chunks[key] = MB()
    return chunks[key]


FL = [lin(h) for h in ("floor_0", "floor_1", "floor_2", "floor_3")]
CR = [lin(h) for h in ("corr_0", "corr_1", "corr_2")]
WALL = [lin(h) for h in ("wall_0", "wall_1", "wall_2")]
TOPS = [lin(h) for h in ("top_0", "top_1")]

for (i, j), kind in FLOOR.items():
    if (i, j) in PIT:
        continue
    mb = chunk(i, j)
    # плиты 2×2 м с «швом»: клетка у края плиты чуть темнее
    slab = (i // 2 * 7 + j // 2 * 13) % 4
    if kind == "corr":
        c = CR[(i // 2 + j // 3) % 3]
    else:
        c = FL[slab]
    if (i + j) % 2 == 0:
        c = mul(c, 0.94)
    n = noise.noise(Vector((i * 0.21, j * 0.21, FLOOR_N)))
    if n > 0.35:
        c = mix(c, lin("moss"), 0.45)        # сырость и мох
    near_wall = any(not is_floor(i + di, j + dj) for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    if near_wall:
        c = mul(c, 0.8)                       # грязь у стен
    mb.quad([(i, j, 0), (i + 1, j, 0), (i + 1, j + 1, 0), (i, j + 1, 0)], jit(c, 0.05))

for i in range(GX0, GX1):
    for j in range(GY0, GY1):
        h = hgt(i, j)
        if h <= 0:
            continue
        # скалу далеко от пола не строим — её закрывает «крышка» (Cap) той же высоты
        if h >= WALL_H and not any(is_floor(i + di, j + dj) for di in range(-4, 5) for dj in range(-4, 5)):
            continue
        mb = chunk(i, j)
        rim = any(hgt(i + di, j + dj) < h - 0.01 for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        tc = lin("top_rim") if rim else mix(TOPS[0], TOPS[1], 0.5 + 0.5 * noise.noise(Vector((i * 0.3, j * 0.3, 7.0))))
        mb.quad([(i, j, h), (i + 1, j, h), (i + 1, j + 1, h), (i, j + 1, h)], jit(tc, 0.05))
        # боковые грани к более низким соседям: кладка рядами по 0,6 м, по 2 камня на клетку со сдвигом
        for di, dj, a, b in ((0, -1, (i, j), (i + 1, j)), (1, 0, (i + 1, j), (i + 1, j + 1)),
                             (0, 1, (i + 1, j + 1), (i, j + 1)), (-1, 0, (i, j + 1), (i, j))):
            hn = hgt(i + di, j + dj)
            if hn >= h - 0.01:
                continue
            z = hn
            row = 0
            while z < h - 0.01:
                z2 = min(h, z + 0.6)
                off = 0.25 if row % 2 else 0.0
                cuts = sorted({0.0, 1.0, *(t for t in (off, off + 0.5) if 0.0 < t < 1.0)})
                for t0, t1 in zip(cuts, cuts[1:]):
                    p0 = (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0)
                    p1 = (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)
                    if z < 0.3:
                        col = lin("wall_dark")
                    elif z2 >= h - 0.01 and h >= WALL_H - 0.01:
                        col = lin("wall_cap")
                    else:
                        col = WALL[(i * 5 + j * 3 + row + int(t0 * 2)) % 3]
                    mb.quad([(p0[0], p0[1], z), (p1[0], p1[1], z), (p1[0], p1[1], z2), (p0[0], p0[1], z2)], jit(col, 0.06))
                z = z2
                row += 1

for (cx, cy), mb in chunks.items():
    mb.build(f"Dungeon_{cx}_{cy}", COL_ZONE)

# «крышка» вокруг: тёмная скала до края кадра (4 полосы вокруг сетки)
cap = MB()
ct = jit(lin("top_0"), 0.0)
B = 120
for (x0, y0, x1, y1) in ((GX0 - B, GY0 - B, GX1 + B, GY0), (GX0 - B, GY1, GX1 + B, GY1 + B),
                         (GX0 - B, GY0, GX0, GY1), (GX1, GY0, GX1 + B, GY1)):
    cap.quad([(x0, y0, WALL_H), (x1, y0, WALL_H), (x1, y1, WALL_H), (x0, y1, WALL_H)], ct)
# внутри сетки — далёкие от пола клетки
for i in range(GX0, GX1):
    for j in range(GY0, GY1):
        if hgt(i, j) >= WALL_H and not any(is_floor(i + di, j + dj) for di in range(-4, 5) for dj in range(-4, 5)):
            cap.quad([(i, j, WALL_H), (i + 1, j, WALL_H), (i + 1, j + 1, WALL_H), (i, j + 1, WALL_H)], ct)
cap.build("Cap", COL_ZONE)


# ================================================================ COLLISION
def col_mesh(name, boxes):
    """boxes: [(x0, y0, z0, x1, y1, z1)] → один невидимый объект-коллизия."""
    bm = bmesh.new()
    for (x0, y0, z0, x1, y1, z1) in boxes:
        bmesh.ops.create_cube(bm, size=1.0, matrix=M(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (0, 0, 0), (x1 - x0, y1 - y0, z1 - z0)))
    me = bpy.data.meshes.new(name + "_col"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name + "-colonly", me)
    COL_COLL.objects.link(o)
    return o


# пол — одна плита под всей сеткой
col_mesh("FloorCol", [(GX0, GY0, -0.5, GX1, GY1, 0.0)])
# стены — клетки скалы рядом с полом, слитые в полосы по строкам
wall_boxes = []
for j in range(GY0, GY1):
    run = None
    for i in range(GX0, GX1 + 1):
        edge = (not is_floor(i, j)) and any(is_floor(i + di, j + dj) for di in (-1, 0, 1) for dj in (-1, 0, 1))
        if edge and run is None:
            run = i
        if not edge and run is not None:
            wall_boxes.append((run, j, 0.0, i, j + 1, 4.0))
            run = None
col_mesh("WallsCol", wall_boxes)

# ================================================================ MODULES (декор)
MODULES = {}


def module(name):
    def deco(fn):
        def wrap():
            mb = MB()
            fn(mb)
            ob = mb.build(name, COL_MOD)
            MODULES[name] = ob
            return ob
        wrap.is_module = True
        return wrap
    return deco


@module("torch_wall")
def torch_wall(mb):
    """Факел на стене: смотрит вдоль −Y (от стены в комнату), крепление на y = 0."""
    mb.add(box((0.3, 0.06, 0.4), (0, 0.0, 0)), solid("iron"))
    mb.add(box((0.06, 0.32, 0.06), (0, -0.16, -0.05)), solid("iron"))
    mb.add(cyl(0.05, 0.07, 0.42, 6, (0, -0.32, -0.25)), solid("wood_d"))
    mb.add(cyl(0.11, 0.09, 0.08, 8, (0, -0.32, 0.15)), solid("iron_l"))
    flames(mb, 0, -0.32, 0.2, 0.09, 4, 0.38)


@module("brazier")
def brazier(mb):
    for k in range(3):
        a = k * 2.094
        mb.add(box((0.07, 0.07, 0.95), (math.cos(a) * 0.28, math.sin(a) * 0.28, 0.45), (math.sin(a) * 0.25, -math.cos(a) * 0.25, 0)), solid("iron"))
    mb.add(lathe([(0.0, 0.12), (0.12, 0.42), (0.28, 0.5), (0.3, 0.46)], 10, (0, 0, 0.85)), grad("iron", "iron_l", 0.85, 1.2))
    mb.add(ico(0.38, (0, 0, 1.12), (1, 1, 0.25), 1, 0.1), solid("coal"))
    flames(mb, 0, 0, 1.12, 0.26, 7, 0.75)


@module("pillar")
def pillar(mb):
    mb.add(box((1.2, 1.2, 0.35), (0, 0, 0.175)), grad("stone_d", "stone", 0, 0.35))
    mb.add(box((0.8, 0.8, WALL_H - 0.7), (0, 0, 0.35 + (WALL_H - 0.7) / 2)), grad("stone_d", "stone_l", 0.35, WALL_H))
    mb.add(box((1.15, 1.15, 0.35), (0, 0, WALL_H - 0.175)), solid("stone"))
    for k in range(3):
        z = 0.9 + k * 0.8
        mb.add(box((0.84, 0.84, 0.06), (0, 0, z)), solid("stone_d"))


@module("pillar_broken")
def pillar_broken(mb):
    mb.add(box((1.2, 1.2, 0.35), (0, 0, 0.175)), grad("stone_d", "stone", 0, 0.35))
    bm = box((0.8, 0.8, 1.6), (0, 0, 1.15))
    for v in bm.verts:
        if v.co.z > 1.8:
            v.co.z += rng.uniform(-0.5, 0.2)
    mb.add(bm, grad("stone_d", "stone_l", 0.35, 2.0))
    for k in range(4):
        mb.add(ico(rng.uniform(0.15, 0.3), (rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9), 0.08), (1.2, 1, 0.6), 0, 0.2), solid("stone"))


@module("bones")
def bones(mb):
    for k in range(6):
        a = rng.uniform(0, 6.28)
        mb.add(cyl(0.035, 0.035, rng.uniform(0.3, 0.5), 5, (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 0.04), (math.pi / 2, 0, a)), solid("bone"))
    mb.add(ico(0.13, (0.1, -0.05, 0.12), (1, 1.15, 0.95), 1, 0.05), solid("bone"))
    mb.add(box((0.05, 0.03, 0.04), (0.06, -0.19, 0.13)), solid("#1a1414"))
    mb.add(box((0.05, 0.03, 0.04), (0.15, -0.19, 0.13)), solid("#1a1414"))


@module("rubble")
def rubble(mb):
    for k in range(7):
        r = rng.uniform(0.12, 0.35)
        mb.add(ico(r, (rng.uniform(-0.6, 0.6), rng.uniform(-0.5, 0.5), r * 0.4), (1.2, 1, 0.7), 0, 0.25), grad("stone_d", "stone", 0, 0.5))


@module("puddle")
def puddle(mb):
    for k in range(3):
        mb.add(cyl(rng.uniform(0.4, 0.8), rng.uniform(0.4, 0.8), 0.02, 9, (rng.uniform(-0.5, 0.5), rng.uniform(-0.4, 0.4), 0.0)),
               lambda c, n: jit(mix(lin("puddle"), lin("puddle_l"), 0.3), 0.05))


@module("crystals")
def crystals(mb):
    for k in range(5):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(0.0, 0.3)
        h = rng.uniform(0.4, 1.0)
        base = (math.cos(a) * d, math.sin(a) * d, 0)
        tip = (base[0] + math.cos(a) * h * 0.3, base[1] + math.sin(a) * h * 0.3, h)
        mb.add(spike(base, tip, rng.uniform(0.08, 0.15), 5), solid("crystal", 0), "M_Glow_Crystal")
    mb.add(ico(0.3, (0, 0, 0.05), (1.2, 1, 0.4), 0, 0.2), solid("stone_d"))


@module("chains")
def chains(mb):
    """Цепи на стене: висят от верха стены, крепление на y = 0, смотрят вдоль −Y."""
    for sx in (-0.3, 0.3):
        for k in range(10):
            z = WALL_H - 0.3 - k * 0.16
            mb.add(box((0.05, 0.03, 0.12), (sx, -0.06, z), (0, 0, (k % 2) * 1.57)), solid("iron_l"))
    mb.add(box((0.8, 0.06, 0.08), (0, -0.04, WALL_H - 0.25)), solid("iron"))


@module("banner_torn")
def banner_torn(mb):
    mb.add(box((1.2, 0.08, 0.08), (0, -0.08, WALL_H - 0.3)), solid("wood_d"))
    pts = [(-0.5, WALL_H - 0.3), (0.5, WALL_H - 0.3), (0.5, 1.4), (0.25, 1.1), (0.05, 1.45), (-0.2, 1.0), (-0.5, 1.35)]
    n = len(pts)
    verts = [(x, -0.1, z) for x, z in pts] + [(x, -0.14, z) for x, z in pts]
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    bm.faces.new(vs[:n]); bm.faces.new(vs[n:][::-1])
    for k in range(n):
        bm.faces.new([vs[k], vs[(k + 1) % n], vs[n + (k + 1) % n], vs[n + k]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mb.add(bm, grad("cloth_d", "cloth_l", 1.0, WALL_H))
    mb.add(box((0.3, 0.05, 0.3), (0, -0.15, 2.4), (0, math.pi / 4, 0)), solid("gold_l"))


@module("statue_knight")
def statue_knight(mb):
    mb.add(box((1.2, 1.2, 0.6), (0, 0, 0.3)), grad("stone_d", "stone", 0, 0.6))
    S = ("stone_d", "stone_l")
    mb.add(cyl(0.38, 0.3, 1.0, 8, (0, 0, 0.6)), grad(*S, 0.6, 2.8))
    mb.add(box((0.8, 0.45, 0.6), (0, 0, 1.85)), grad(*S, 0.6, 2.8))
    mb.add(ico(0.22, (0, 0, 2.38), (1, 1, 1.15), 1), grad(*S, 0.6, 2.8))
    mb.add(box((0.3, 0.1, 0.12), (0, -0.2, 2.38)), solid("#15151c"))
    mb.add(box((0.12, 0.12, 1.7), (0, -0.4, 1.5)), solid("stone_l"))       # меч остриём вниз
    mb.add(box((0.5, 0.12, 0.1), (0, -0.4, 2.1)), solid("stone"))
    for sx in (-1, 1):
        mb.add(box((0.2, 0.2, 0.6), (sx * 0.28, -0.22, 1.85), (0.5, 0, 0)), grad(*S, 0.6, 2.8))


@module("sarcophagus")
def sarcophagus(mb):
    mb.add(box((1.1, 2.2, 0.7), (0, 0, 0.35)), grad("stone_d", "stone", 0, 0.7))
    mb.add(box((1.2, 2.3, 0.18), (0, 0, 0.79)), solid("stone_l"))
    mb.add(box((0.5, 1.6, 0.12), (0, 0, 0.94)), solid("stone"))
    mb.add(ico(0.2, (0, 0.75, 1.0), (1, 1, 0.6), 1), solid("stone"))


@module("altar_candles")
def altar_candles(mb):
    mb.add(box((1.6, 0.8, 0.9), (0, 0, 0.45)), grad("stone_d", "stone", 0, 0.9))
    mb.add(box((1.8, 0.95, 0.12), (0, 0, 0.96)), solid("stone_l"))
    mb.add(box((1.0, 0.5, 0.02), (0, 0, 1.03)), solid("cloth"))
    for k in range(5):
        x = -0.65 + k * 0.32
        h = rng.uniform(0.15, 0.35)
        mb.add(cyl(0.04, 0.04, h, 6, (x, rng.uniform(-0.25, 0.25), 1.02)), solid("bone"))
        mb.add(spike((x, 0, 1.02 + h), (x, 0, 1.02 + h + 0.12), 0.03), solid("fire_hot", 0), "M_Glow_Fire")


@module("doorframe")
def doorframe(mb):
    """Каменная рама прохода шириной 4 м (вдоль X), стоит на линии стены; столбы по краям."""
    for sx in (-1, 1):
        mb.add(box((0.7, 0.7, WALL_H), (sx * 2.25, 0, WALL_H / 2)), grad("stone_d", "stone", 0, WALL_H))
        mb.add(box((0.9, 0.9, 0.3), (sx * 2.25, 0, 0.15)), solid("stone"))
    mb.add(box((5.3, 0.8, 0.5), (0, 0, WALL_H - 0.25)), solid("stone_l"))
    mb.add(box((0.5, 0.85, 0.6), (0, 0, WALL_H - 0.3)), solid("seal", 0), "M_Glow_Seal")


@module("doorposts")
def doorposts(mb):
    """Низкие столбики прохода в «срезанной» южной стене (без перемычки — не закрывает обзор)."""
    for sx in (-1, 1):
        mb.add(box((0.7, 0.7, 0.9), (sx * 2.25, 0, 0.45)), grad("stone_d", "stone", 0, 0.9))
        mb.add(box((0.85, 0.85, 0.15), (sx * 2.25, 0, 0.95)), solid("stone_l"))


for fn in list(globals().values()):
    if callable(fn) and getattr(fn, "is_module", False):
        fn()

# ================================================================ PLACEMENT
OCC = []
COUNT = {}
NO_COL = {"bones", "rubble", "puddle", "torch_wall", "chains", "banner_torn", "crystals"}


def free(x, y, r):
    return all(math.hypot(x - ox, y - oy) > r + orr for ox, oy, orr in OCC)


def collider_box(name, dims, loc, rot_z=0.0):
    bm = box(dims, (0, 0, dims[2] / 2))
    me = bpy.data.meshes.new(name + "_col"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name + "-convcolonly", me)
    o.location = loc; o.rotation_euler = (0, 0, rot_z)
    COL_COLL.objects.link(o)


def place(mod, x, y, z=0.0, rot=0.0, scale=1.0, r=0.8, col=None):
    COUNT[mod] = COUNT.get(mod, 0) + 1
    o = bpy.data.objects.new(f"{mod}_{COUNT[mod]:03d}", MODULES[mod].data)
    o.location = (x, y, z)
    o.rotation_euler = (0, 0, rot)
    o.scale = (scale,) * 3
    (COL_DECOR if mod in NO_COL else COL_ZONE).objects.link(o)
    OCC.append((x, y, r * scale))
    if col:
        collider_box(o.name, tuple(c * scale for c in col), (x, y, z), rot)
    return o


def marker(name, x, y, z=0.0, scale=(1, 1, 1), rot=0.0, kind="ARROWS"):
    e = bpy.data.objects.new(name, None)
    e.location = (x, y, z)
    e.scale = scale
    e.rotation_euler = (0, 0, rot)
    e.empty_display_type = kind
    COL_MARK.objects.link(e)
    return e


LIGHTS = []


def light(x, y, z, kind="torch"):
    LIGHTS.append((x, y, z, kind))


# --- двери (стыки коридоров с комнатами)
ROOMS = {r[0]: r for r in L["rooms"]}
DOORS = []   # (x, y, ширина, вдоль_X, номер комнаты, сторона комнаты)
for (x0, y0, x1, y1) in L["corridors"]:
    for rid, (_, kind, rx0, ry0, rx1, ry1, _w) in ROOMS.items():
        if rx0 <= x0 and x1 <= rx1:
            if ry1 == y0:
                DOORS.append(((x0 + x1) / 2, y0, x1 - x0, True, rid, "N"))
            if ry0 == y1:
                DOORS.append(((x0 + x1) / 2, y1, x1 - x0, True, rid, "S"))
        if ry0 <= y0 and y1 <= ry1:
            if rx1 == x0:
                DOORS.append((x0, (y0 + y1) / 2, y1 - y0, False, rid, "E"))
            if rx0 == x1:
                DOORS.append((x1, (y0 + y1) / 2, y1 - y0, False, rid, "W"))
for k, (x, y, w, along_x, rid, side) in enumerate(DOORS):
    marker(f"Door_{k:02d}", x, y, 0.0, (w / 2, 0.2, 1.0), 0.0 if along_x else math.pi / 2, "CUBE")
    OCC.append((x, y, 2.6))
    if side == "N":      # проход в высокой (северной) стене — каменная рама
        place("doorframe", x, y, 0, 0.0, 1.0, 0.1)
    elif side == "S":    # проход в «срезанной» южной стене — низкие столбики
        place("doorposts", x, y, 0, 0.0, 1.0, 0.1)
    else:
        place("doorframe", x, y, 0, math.pi / 2, 1.0, 0.1)


start = ROOMS[0]
AX, AY = start[2] + 2.5, start[3] + 2.5
OCC.append((AX, AY, 2.0))
if DESC:
    OCC.append((DESC[0], DESC[1], 3.4))


def door_spans(rid, side):
    return [(d[0], d[1], d[2]) for d in DOORS if d[4] == rid and d[5] == side]


def blocked_by_door(rid, side, t):
    for (x, y, w) in door_spans(rid, side):
        c = x if side in "NS" else y
        if abs(t - c) < w / 2 + 0.9:
            return True
    return False


# --- комнаты: маркер, факелы по северной/боковым стенам, декор по виду
BREAK_N = [0]


def breakable(kind, x, y):
    BREAK_N[0] += 1
    marker(f"Break_{kind}_{BREAK_N[0]:03d}", x, y, 0.0, (1, 1, 1), rng.uniform(0, 6.28), "SPHERE")
    OCC.append((x, y, 0.45))


def cluster(x, y, n, kinds):
    for k in range(n):
        for _ in range(20):
            px, py = x + rng.uniform(-1.0, 1.0), y + rng.uniform(-1.0, 1.0)
            if free(px, py, 0.4):
                breakable(rng.choice(kinds), px, py)
                break


def wall_spots(rid, inset=1.0, step=3.5):
    """Точки вдоль стен комнаты (внутри), кроме проходов: [(x, y, сторона)]."""
    _, kind, x0, y0, x1, y1, _w = ROOMS[rid]
    pts = []
    t = x0 + 1.5
    while t < x1 - 1.4:
        if not blocked_by_door(rid, "N", t):
            pts.append((t, y1 - inset, "N"))
        if not blocked_by_door(rid, "S", t):
            pts.append((t, y0 + inset, "S"))
        t += step
    t = y0 + 1.5
    while t < y1 - 1.4:
        if not blocked_by_door(rid, "W", t):
            pts.append((x0 + inset, t, "W"))
        if not blocked_by_door(rid, "E", t):
            pts.append((x1 - inset, t, "E"))
        t += step
    return pts


for (rid, kind, x0, y0, x1, y1, waves) in L["rooms"]:
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    name = f"Room_{rid:02d}_{kind}" + (f"_{waves}" if waves else "")
    marker(name, cx, cy, 0.0, (hx, hy, 1.0), 0.0, "CUBE")
    # факелы: северная стена (видна лицом), боковые стены
    t = x0 + 2.0
    while t < x1 - 1.5:
        if not blocked_by_door(rid, "N", t):
            place("torch_wall", t, y1, 2.1, 0.0, 1.0, 0.3)
            light(t, y1 - 0.5, 2.3)
        t += 4.5
    for side, xw, rot in (("W", x0, math.pi / 2), ("E", x1, -math.pi / 2)):
        t = y0 + 2.5
        while t < y1 - 2.0:
            if not blocked_by_door(rid, side, t):
                place("torch_wall", xw, t, 2.1, rot, 1.0, 0.3)
                light(xw + (0.5 if side == "W" else -0.5), t, 2.3)
            t += 5.0
    # цепи и знамёна на северной стене между факелами
    t = x0 + 4.25
    k = 0
    while t < x1 - 2.0:
        if not blocked_by_door(rid, "N", t):
            place("banner_torn" if k % 2 == 0 else "chains", t, y1, 0, 0.0, 1.0, 0.4)
        t += 4.5
        k += 1
    # углы: жаровни (боевые и выход), кристаллы
    corners = [(x0 + 1.6, y0 + 1.6), (x1 - 1.6, y0 + 1.6), (x0 + 1.6, y1 - 1.6), (x1 - 1.6, y1 - 1.6)]
    for (px, py) in corners:
        if kind in ("fight", "exit", "start") and free(px, py, 0.8):
            place("brazier", px, py, 0, rng.uniform(0, 6), 1.0, 0.6, (0.7, 0.7, 1.2))
            light(px, py, 1.6, "brazier")
        elif free(px, py, 0.8):
            place("crystals", px, py, 0, rng.uniform(0, 6), rng.uniform(0.8, 1.2), 0.6)
            light(px, py, 0.8, "crystal")
    # мелочь на полу (без коллизий)
    for _ in range(int(hx * hy / 9)):
        px, py = rng.uniform(x0 + 1.2, x1 - 1.2), rng.uniform(y0 + 1.2, y1 - 1.2)
        if free(px, py, 0.6) and math.hypot(px - cx, py - cy) > 2.5:
            place(rng.choice(["bones", "rubble", "puddle", "rubble"]), px, py, 0.01, rng.uniform(0, 6), rng.uniform(0.8, 1.3), 0.5)

    if kind == "start":
        marker("PlayerSpawn", cx, cy - 1.0)
        OCC.append((cx, cy - 1.0, 1.5))
    if kind == "fight" and rid == L.get("hall"):
        # колонны рядами у боковых стен большого зала
        for side in (-1, 1):
            for k in range(4):
                py = y0 + 3.0 + k * (y1 - y0 - 6.0) / 3
                place("pillar", cx + side * (hx - 3.0), py, 0, 0, 1.0, 0.9, (0.9, 0.9, WALL_H))
        place("statue_knight", cx - 4.0, y1 - 1.2, 0, 0, 1.0, 0.9, (1.1, 1.1, 2.6))
        place("statue_knight", cx + 4.0, y1 - 1.2, 0, 0, 1.0, 0.9, (1.1, 1.1, 2.6))
    elif kind == "fight":
        for _ in range(2):
            for _try in range(30):
                px, py = rng.uniform(x0 + 3, x1 - 3), rng.uniform(y0 + 3, y1 - 3)
                if free(px, py, 1.2) and math.hypot(px - cx, py - cy) > 2.5:
                    place("pillar_broken", px, py, 0, rng.uniform(0, 1.6), 1.0, 1.0, (0.9, 0.9, 1.8))
                    break
    if kind == "treasure":
        chy = cy if blocked_by_door(rid, "N", cx) else y1 - 2.2
        marker(f"Chest_{rid}", cx, chy, 0.0, (1, 1, 1), 0.0, "CUBE")
        OCC.append((cx, chy, 1.6))
        place("statue_knight", cx - 2.6, y1 - 1.2, 0, 0, 0.9, 0.9, (1.0, 1.0, 2.4))
        place("statue_knight", cx + 2.6, y1 - 1.2, 0, 0, 0.9, 0.9, (1.0, 1.0, 2.4))
        place("sarcophagus", cx - hx + 2.2, cy, 0, 0.0, 1.0, 1.3, (1.2, 2.3, 1.0))
        place("altar_candles", cx + hx - 2.2, cy, 0, math.pi / 2, 1.0, 1.2, (0.9, 1.7, 1.0))
        light(cx + hx - 2.2, cy, 1.3, "candle")
    if kind == "exit":
        marker("Descent", DESC[0], DESC[1], 0.0, (1, 1, 1), 0.0, "CUBE")
        place("statue_knight", cx - 4.5, y1 - 1.2, 0, 0, 1.0, 0.9, (1.1, 1.1, 2.6))
        place("statue_knight", cx + 4.5, y1 - 1.2, 0, 0, 1.0, 0.9, (1.1, 1.1, 2.6))

    # ломаемые предметы: кучки у стен
    kinds_by_room = {"storage": ["crate", "barrel", "crate", "barrel", "pot"], "treasure": ["urn", "pot", "urn"]}
    kinds = kinds_by_room.get(kind, ["pot", "urn", "pot", "crate", "barrel"])
    spots = wall_spots(rid, 1.1, 2.6)
    rng.shuffle(spots)
    n_clusters = {"storage": 9, "start": 2, "treasure": 3}.get(kind, 3 + int(hx * hy / 50))
    for (px, py, side) in spots[:n_clusters]:
        cluster(px, py, rng.randint(2, 4) if kind != "storage" else rng.randint(3, 5), kinds)

# ломаемые предметы и в коридорах — по одному-два у стен
for (x0, y0, x1, y1) in L["corridors"]:
    if rng.random() < 0.7:
        long_y = (y1 - y0) > (x1 - x0)
        if long_y:
            px, py = rng.choice([x0 + 0.6, x1 - 0.6]), rng.uniform(y0 + 1.5, y1 - 1.5)
        else:
            px, py = rng.uniform(x0 + 1.5, x1 - 1.5), rng.choice([y0 + 0.6, y1 - 0.6])
        if free(px, py, 0.4):
            breakable(rng.choice(["pot", "urn", "barrel"]), px, py)

for k, (x, y, z, kind) in enumerate(LIGHTS):
    marker(f"Light_{k:03d}_{kind}", x, y, z, (1, 1, 1), 0.0, "PLAIN_AXES")


# ================================================================ ВХОД И СПУСК
def ascent(mb):
    """Круг возврата наверх: каменное кольцо с рунами и голубым свечением."""
    for k in range(16):
        a0, a1 = k * 6.283 / 16, (k + 1) * 6.283 / 16
        am = (a0 + a1) / 2
        mb.add(box((0.45, 2 * 1.5 * math.sin(math.pi / 16) + 0.04, 0.12), (math.cos(am) * 1.5, math.sin(am) * 1.5, 0.06), (0, 0, am)), solid("stone_l"))
    for k in range(8):
        a = k * 6.283 / 8
        mb.add(box((0.18, 0.4, 0.03), (math.cos(a) * 1.1, math.sin(a) * 1.1, 0.02), (0, 0, a)), solid("rune", 0), "M_Glow_Rune")
    mb.add(cyl(0.6, 0.6, 0.03, 12, (0, 0, 0.0)), solid("rune", 0), "M_Glow_Rune")


def descent(mb):
    """Спуск на следующий этаж: колодец 4×4 м, ступени уходят вниз и вглубь (вверх по карте, от камеры),
    вход с юга; перила по бокам и сзади, у входа — столбы с огнём."""
    W, D = 4.0, 4.0
    for k in range(7):
        z = -0.38 * (k + 1)
        y = -D / 2 + 0.3 + k * 0.55
        mb.add(box((W - 0.4, 0.6, 0.25), (0, y, z)), lambda c, n, k=k: jit(mul(lin("stone"), 1.0 - k * 0.12), 0.04))
    mb.add(box((W, D, 0.1), (0, 0, -3.0)), solid("#050508"))
    for sx in (-1, 1):
        mb.add(box((0.2, D, 3.0), (sx * (W / 2 - 0.1), 0, -1.5)), grad("wall_dark", "wall_0", -3.0, 0))
    mb.add(box((W, 0.2, 3.0), (0, D / 2 - 0.1, -1.5)), grad("wall_dark", "wall_0", -3.0, 0))
    for sx in (-1, 1):
        mb.add(box((0.35, D + 0.35, 0.8), (sx * (W / 2 + 0.17), 0.17, 0.4)), grad("stone_d", "stone_l", 0, 0.8))
    mb.add(box((W + 0.7, 0.35, 0.8), (0, D / 2 + 0.17, 0.4)), grad("stone_d", "stone_l", 0, 0.8))
    for sx in (-1, 1):
        mb.add(box((0.6, 0.6, 1.6), (sx * (W / 2 + 0.17), -D / 2 - 0.2, 0.8)), grad("stone_d", "stone_l", 0, 1.6))
        mb.add(cyl(0.25, 0.3, 0.15, 8, (sx * (W / 2 + 0.17), -D / 2 - 0.2, 1.6)), solid("iron"))
        flames(mb, sx * (W / 2 + 0.17), -D / 2 - 0.2, 1.75, 0.15, 5, 0.5)


if DESC:
    dx, dy = DESC
    ob = MB(); descent(ob); dob = ob.build("DescentWell", COL_ZONE); dob.location = (dx, dy, 0)
    seal = MB()
    pts = [(-1.8, 0.0), (1.8, 0.0), (1.8, 2.2), (0.0, 2.9), (-1.8, 2.2)]
    bm = bmesh.new()
    vs = [bm.verts.new((x, -2.05, z)) for x, z in pts] + [bm.verts.new((x, -2.0, z)) for x, z in pts]
    bm.faces.new(vs[:5]); bm.faces.new(vs[5:][::-1])
    for k in range(5):
        bm.faces.new([vs[k], vs[(k + 1) % 5], vs[5 + (k + 1) % 5], vs[5 + k]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    seal.add(bm, solid("seal", 0), "M_Glow_Seal")
    sob = seal.build("DescentSeal", COL_ZONE); sob.location = (dx, dy, 0)
    # коллизия: перила и закрытый вход (печать), пока следующего этажа нет
    collider_box("DescentRailL", (0.45, 4.6, 1.0), (dx - 2.2, dy + 0.2, 0))
    collider_box("DescentRailR", (0.45, 4.6, 1.0), (dx + 2.2, dy + 0.2, 0))
    collider_box("DescentRailB", (4.8, 0.45, 1.0), (dx, dy + 2.2, 0))
    collider_box("DescentSealCol", (4.4, 0.4, 3.0), (dx, dy - 2.0, 0))
    for sx in (-1, 1):
        n = len(LIGHTS)
        light(dx + sx * 2.17, dy - 2.2, 1.9, "brazier")
        marker(f"Light_{n:03d}_brazier", dx + sx * 2.17, dy - 2.2, 1.9, (1, 1, 1), 0, "PLAIN_AXES")

ob = MB(); ascent(ob); aob = ob.build("AscentCircle", COL_ZONE); aob.location = (AX, AY, 0.01)
marker("Ascent", AX, AY, 0.0, (1, 1, 1), 0.0, "CIRCLE")

print("placed:", {k: v for k, v in sorted(COUNT.items())}, "breakables:", BREAK_N[0], "lights:", len(LIGHTS), "doors:", len(DOORS))

# ================================================================ PROPS (ломаемые предметы, сундук, монета) — отдельный файл
PROP_OBJS = []


def prop(name, fn, origin=(0, 0, 0), parent=None):
    mb = MB()
    fn(mb)
    o = mb.build(name, COL_PROPS)
    o.location = origin
    if parent:
        o.parent = parent
    PROP_OBJS.append(o)
    return o


def pot(mb):
    mb.add(lathe([(0.0, 0.14), (0.08, 0.24), (0.3, 0.3), (0.5, 0.22), (0.58, 0.13), (0.66, 0.16)], 10), grad("clay_d", "clay_l", 0, 0.66, 0.04, 0.2))
    mb.add(cyl(0.31, 0.31, 0.05, 10, (0, 0, 0.32)), solid("clay_d"))


def urn(mb):
    mb.add(lathe([(0.0, 0.16), (0.1, 0.2), (0.45, 0.34), (0.8, 0.26), (0.95, 0.14), (1.05, 0.2)], 10), grad("urn_d", "urn", 0, 1.05, 0.04, 0.2))
    mb.add(cyl(0.35, 0.35, 0.06, 10, (0, 0, 0.42)), solid("gold_l"))
    mb.add(cyl(0.21, 0.21, 0.04, 10, (0, 0, 1.0)), solid("gold_l"))


def crate(mb):
    mb.add(box((0.8, 0.8, 0.8), (0, 0, 0.4)), grad("wood_d", "wood_l", 0, 0.8, 0.05, 0.15))
    for sy in (-1, 1):
        mb.add(box((0.86, 0.06, 0.12), (0, sy * 0.41, 0.15)), solid("wood_d"))
        mb.add(box((0.86, 0.06, 0.12), (0, sy * 0.41, 0.65)), solid("wood_d"))
        mb.add(box((0.1, 0.06, 0.95), (0, sy * 0.41, 0.4), (0, 0.78, 0)), solid("wood_d"))
    for sx in (-1, 1):
        mb.add(box((0.06, 0.86, 0.12), (sx * 0.41, 0, 0.4)), solid("wood_d"))


def barrel(mb):
    mb.add(lathe([(0.0, 0.3), (0.2, 0.36), (0.5, 0.38), (0.8, 0.36), (1.0, 0.3)], 12), grad("wood_d", "wood_l", 0, 1.0, 0.05, 0.15))
    for z in (0.15, 0.5, 0.85):
        r = 0.37 if z == 0.5 else 0.34
        mb.add(cyl(r + 0.02, r + 0.02, 0.06, 12, (0, 0, z - 0.03)), solid("iron"))


def chest_base(mb):
    mb.add(box((1.3, 0.85, 0.6), (0, 0, 0.3)), grad("wood_d", "wood", 0, 0.6, 0.04, 0.12))
    for sx in (-1, 0, 1):
        mb.add(box((0.12, 0.89, 0.64), (sx * 0.5, 0, 0.32)), solid("gold_d"))
    mb.add(box((1.34, 0.89, 0.08), (0, 0, 0.04)), solid("gold_d"))
    mb.add(box((1.2, 0.75, 0.05), (0, 0, 0.58)), solid("#2a1a10"))   # тёмное нутро
    mb.add(ico(0.32, (0, 0, 0.56), (1.6, 0.9, 0.35), 1, 0.15), solid("gold_l"))  # золото внутри


def chest_lid(mb):
    """Крышка: шарнир (начало координат) на задней верхней кромке, крышка уходит вперёд (−Y)."""
    for k in range(5):
        a0, a1 = math.pi * k / 5, math.pi * (k + 1) / 5
        am = (a0 + a1) / 2
        y, z = -0.425 + math.cos(am) * 0.425, math.sin(am) * 0.3
        mb.add(box((1.3, 0.85 * math.pi / 5 + 0.03, 0.08), (0, y, z), (-(am - math.pi / 2), 0, 0)), grad("wood", "wood_l", 0, 0.3))
    for sx in (-1, 0, 1):
        for k in range(5):
            a0, a1 = math.pi * k / 5, math.pi * (k + 1) / 5
            am = (a0 + a1) / 2
            y, z = -0.425 + math.cos(am) * 0.43, math.sin(am) * 0.31
            mb.add(box((0.12, 0.85 * math.pi / 5 + 0.03, 0.08), (sx * 0.5, y, z), (-(am - math.pi / 2), 0, 0)), solid("gold_l"))
    mb.add(box((0.22, 0.08, 0.26), (0, -0.87, 0.0)), solid("gold_l"))   # замок спереди


def coin(mb):
    mb.add(cyl(0.12, 0.12, 0.03, 10, (0, 0, -0.015), (math.pi / 2, 0, 0)), solid("gold_l"))
    mb.add(cyl(0.07, 0.07, 0.04, 10, (0, 0, -0.02), (math.pi / 2, 0, 0)), solid("gold_d"))


for i, (nm, fn) in enumerate((("Pot", pot), ("Urn", urn), ("Crate", crate), ("Barrel", barrel), ("Coin", coin))):
    prop(nm, fn, (i * 2.0, -20, 0))
cb = prop("Chest", chest_base, (12, -20, 0))
prop("ChestLid", chest_lid, (0, 0.425, 0.6), cb)


# ================================================================ EXPORT
GLTF = dict(export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
            export_lights=False, export_cameras=False, export_extras=True)


def export(path, objs):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    try:
        bpy.ops.export_scene.gltf(filepath=path, export_vertex_color="MATERIAL", **GLTF)
    except TypeError:
        bpy.ops.export_scene.gltf(filepath=path, **GLTF)


for o in COL_MOD.objects:
    o.location = (0, -300, 0)
    o.hide_set(True); o.hide_render = True
zone_objs = [o for o in COL_ZONE.all_objects]
export(os.path.join(OUT, "Godot", f"floor_{FLOOR_N}.glb"), zone_objs)
export(os.path.join(OUT, "Godot", "Props.glb"), PROP_OBJS)
for o in COL_COLL.objects:
    o.hide_set(True); o.hide_render = True
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"DungeonFloor_{FLOOR_N}.blend"))
print("DONE", OUT)
