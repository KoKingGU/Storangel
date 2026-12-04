"""
Storangel — модульный набор подземелья для процедурных этажей.
Сборка в Blender 5.x тем же стилем, что и остальные локации: цвет в вершинах по ролям палитры, один
материал M_Stylized + материалы свечения (огонь, кристаллы, руны, печати), фасетные формы.

Сам этаж (пол, скалы, стены, коллизии) игра строит из сетки 1×1 м при каждом входе
(scripts/dungeon_generator.gd) и расставляет по нему эти модули — по тем же правилам, по которым
раньше расставлял их скрипт ручного этажа.

Запуск в открытом Blender (пустая сцена — скрипт удаляет все объекты):
    exec(open(r"<папка>/build_dungeon_kit.py", encoding="utf-8").read(), {"OUT_DIR": r"<папка>"})
Результат: <папка>/Godot/DungeonKit.glb, <папка>/Godot/Props.glb, <папка>/DungeonKit.blend.

Модули (каждый — отдельный объект с началом координат там, где он ставится):
  torch_wall, chains, banner_torn — на стене: крепление на y = 0, смотрят вдоль −Y (в комнату);
  doorframe (рама прохода 4 м в высокой стене), doorposts (столбики в низкой южной стене);
  brazier, pillar, pillar_broken_1–2, statue_knight, sarcophagus, altar_candles — на полу;
  bones_1–2, rubble_1–3, puddle_1–2, crystals_1–2 — мелочь на полу (варианты для разнообразия);
  descent_well (колодец спуска 4×4 м, вход с юга), descent_seal (печать на входе), ascent_circle.
Оси: X — вправо по экрану игры, Y — вверх по экрану, Z — вверх.
"""
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, Euler, noise

try:
    OUT = OUT_DIR  # noqa: F821
except NameError:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("dungeon_out")
os.makedirs(os.path.join(OUT, "Godot"), exist_ok=True)

rng = random.Random(9001)
WALL_H = 3.5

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
PALETTE = PALETTES[1]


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
COL_MOD = bpy.data.collections.new("Kit"); scene.collection.children.link(COL_MOD)
COL_PROPS = bpy.data.collections.new("Props"); scene.collection.children.link(COL_PROPS)

make_mat("M_Stylized")
make_mat("M_Glow_Fire", "#ff9a3c", 6.0)
make_mat("M_Glow_Crystal", "#b98cff", 5.0)
make_mat("M_Glow_Rune", "#7fd8ff", 5.0)
make_mat("M_Glow_Seal", "#ff4d6d", 5.0)

# ================================================================ MODULES
MODULES = {}


def module(name):
    def deco(fn):
        def wrap(suffix=""):
            mb = MB()
            fn(mb)
            ob = mb.build(name + suffix, COL_MOD)
            k = len(MODULES)
            ob.location = ((k % 8) * 6.0, -(k // 8) * 6.0, 0.0)   # раскладка для просмотра в Blender
            MODULES[name + suffix] = ob
            return ob
        wrap.module_name = name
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


@module("ascent_circle")
def ascent_circle(mb):
    """Круг возврата наверх: каменное кольцо с рунами и голубым свечением."""
    for k in range(16):
        a0, a1 = k * 6.283 / 16, (k + 1) * 6.283 / 16
        am = (a0 + a1) / 2
        mb.add(box((0.45, 2 * 1.5 * math.sin(math.pi / 16) + 0.04, 0.12), (math.cos(am) * 1.5, math.sin(am) * 1.5, 0.06), (0, 0, am)), solid("stone_l"))
    for k in range(8):
        a = k * 6.283 / 8
        mb.add(box((0.18, 0.4, 0.03), (math.cos(a) * 1.1, math.sin(a) * 1.1, 0.02), (0, 0, a)), solid("rune", 0), "M_Glow_Rune")
    mb.add(cyl(0.6, 0.6, 0.03, 12, (0, 0, 0.0)), solid("rune", 0), "M_Glow_Rune")



@module("descent_well")
def descent_well(mb):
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



@module("descent_seal")
def descent_seal(mb):
    """Красная печать на входе в колодец (пока следующего этажа нет); начало координат — центр колодца."""
    pts = [(-1.8, 0.0), (1.8, 0.0), (1.8, 2.2), (0.0, 2.9), (-1.8, 2.2)]
    bm = bmesh.new()
    vs = [bm.verts.new((x, -2.05, z)) for x, z in pts] + [bm.verts.new((x, -2.0, z)) for x, z in pts]
    bm.faces.new(vs[:5]); bm.faces.new(vs[5:][::-1])
    for k in range(5):
        bm.faces.new([vs[k], vs[(k + 1) % 5], vs[5 + (k + 1) % 5], vs[5 + k]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mb.add(bm, solid("seal", 0), "M_Glow_Seal")


# одиночные модули и варианты мелочи (у каждого варианта свои случайные камни, кости, лужи)
VARIANTS = {"pillar_broken": 2, "bones": 2, "rubble": 3, "puddle": 2, "crystals": 2}
for fn in list(globals().values()):
    name = getattr(fn, "module_name", None)
    if not name:
        continue
    n = VARIANTS.get(name, 0)
    if n:
        for k in range(1, n + 1):
            fn(f"_{k}")
    else:
        fn()
print("modules:", sorted(MODULES))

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



export(os.path.join(OUT, "Godot", "DungeonKit.glb"), list(COL_MOD.objects))
export(os.path.join(OUT, "Godot", "Props.glb"), PROP_OBJS)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "DungeonKit.blend"))
print("DONE", OUT)
