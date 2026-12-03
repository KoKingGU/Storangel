"""
Storangel — подземелье «Сад Забвения» (первая комната забега).
По референсу: острова над облаками, бирюзовая трава в белых цветах, бледные каменные плиты,
круглая руна в центре, фигурные кусты-статуи, мост со статуями-чашниками, золотые знамёна,
золотые врата выхода, высокая терраса с руинами, колонны под островами.

Тот же стиль, что у стартовой локации (art_source/build_start_zone.py): цвет в вершинах по ролям
палитры, один материал M_Stylized + материалы свечения, фасетные формы, 3 тона на объект.

Запуск в открытом Blender 5.x (пустая сцена!):
    exec(open(r"<папка>/build_dungeon.py", encoding="utf-8").read(), {"OUT_DIR": r"<папка>"})
или в фоне:
    blender -b -P build_dungeon.py -- <папка>
Результат: <папка>/Godot/dungeon.glb и <папка>/Dungeon.blend.

Оси: X — вправо по экрану игры, Y — вверх по экрану. В Godot узел подземелья повёрнут на 51°
(как камера), поэтому вход (низ карты, −Y) в игре оказывается внизу экрана.
1 единица = 1 метр.
"""
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, Euler, noise
from mathutils.bvhtree import BVHTree

try:
    OUT = OUT_DIR  # noqa: F821  (передаётся через exec)
except NameError:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("dungeon_out")
os.makedirs(os.path.join(OUT, "Godot"), exist_ok=True)

rng = random.Random(2077)

# ---------------------------------------------------------------- palette (те же роли, другой биом)
PALETTE = {
    "grass_0": "#17584a", "grass_1": "#1f7058", "grass_2": "#2b8a62", "grass_3": "#4fae74",
    "moss": "#3c9a62", "stem": "#2f7d55",
    "tile_0": "#b4c6c9", "tile_1": "#9fb3b9", "tile_2": "#cbd9da", "tile_3": "#8aa0a8", "tile_edge": "#6f858e",
    "cliff_0": "#cbc6dc", "cliff_1": "#b3abc9", "cliff_2": "#e0dcea", "cliff_3": "#9c94b6",
    "marble_dark": "#a7b2c4", "marble_mid": "#c9d1dd", "marble_light": "#eff3f7",
    "rock_dark": "#7f8ca3", "rock_light": "#c8d1de",
    "hedge_dark": "#0e4636", "hedge_light": "#3f9c66",
    "bush_dark": "#124c3c", "bush_light": "#4caa6a",
    "leaf_dark": "#0f4a36", "leaf_light": "#5cbc72",
    "ivy_dark": "#1b5638", "ivy_light": "#5aae6c",
    "flower_w": "#f6f4ff", "flower_l": "#dcd6ff", "flower_core": "#fff0a8",
    "statue_dark": "#23226a", "statue_light": "#5b52cc",
    "gold_dark": "#9a6418", "gold_light": "#f5c851",
    "royal_dark": "#1e2a86", "royal_light": "#3f55d0",
    "cloth": "#eee8f4", "cloth_dark": "#b9b0cf",
    "arrow": "#3b2f5c", "fletch": "#a98be0",
    "water_0": "#3d4fc8", "water_1": "#7d8cff",
    "glow_green": "#62ffb4", "portal_glow": "#a6ecff",
}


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


def grad(c0, c1, z0, z1, amt=0.06, top=0.12):
    c0, c1 = lin(c0), lin(c1)

    def f(cen, n):
        t = (cen.z - z0) / max(1e-6, z1 - z0)
        c = mul(mix(c0, c1, t), 1 + top * max(0.0, n.z) - 0.08 * max(0.0, -n.z))
        return jit(c, amt)
    return f


def solid(h, amt=0.05):
    c = lin(h)

    def f(cen, n):
        return jit(mul(c, 1 + 0.10 * max(0.0, n.z) - 0.1 * max(0.0, -n.z)), amt)
    return f


def smooth(e0, e1, x):
    t = max(0, min(1, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- materials
MATS = {}


def make_mat(name, base="#ffffff", vc=True, emit=None, strength=0.0, rough=0.9):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if hasattr(m, "use_nodes") and not m.node_tree:
        m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    # Имена узлов зависят от языка интерфейса (в русском — «Принципиальный BSDF»), ищем по типу.
    p = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if p is None:
        p = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None) or nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(p.outputs[0], out.inputs["Surface"])
    p.inputs["Roughness"].default_value = rough
    if vc:
        a = nt.nodes.new("ShaderNodeVertexColor")
        a.layer_name = "Col"
        nt.links.new(a.outputs["Color"], p.inputs["Base Color"])
    else:
        p.inputs["Base Color"].default_value = (*lin(base), 1)
    if emit:
        p.inputs["Emission Color"].default_value = (*lin(emit), 1)
        p.inputs["Emission Strength"].default_value = strength
    MATS[name] = m
    return m


# ---------------------------------------------------------------- mesh builder (как в стартовой локации)
def M(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))


class MB:
    def __init__(self):
        self.v, self.f, self.c, self.m = [], [], [], []

    def add(self, bm, colfn, mat="M_Stylized"):
        bm.verts.index_update()
        bm.normal_update()
        off = len(self.v)
        self.v += [v.co.copy() for v in bm.verts]
        for fc in bm.faces:
            self.f.append([v.index + off for v in fc.verts])
            self.c.append(colfn(fc.calc_center_median(), fc.normal))
            self.m.append(mat)
        bm.free()
        return self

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


def cyl(r1, r2, h, segs=8, loc=(0, 0, 0), rot=(0, 0, 0), base=True):
    bm = bmesh.new()
    off = Matrix.Translation((0, 0, h / 2)) if base else Matrix()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r1, radius2=r2, depth=h, matrix=M(loc, rot) @ off)
    return bm


def ico(r, loc=(0, 0, 0), scale=(1, 1, 1), sub=1, jitter=0.0, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0, matrix=Matrix())
    for v in bm.verts:
        v.co *= 1 + rng.uniform(-jitter, jitter)
    bmesh.ops.transform(bm, matrix=M(loc, rot, (r * scale[0], r * scale[1], r * scale[2])), verts=bm.verts)
    return bm


def from_poly(verts, faces):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def prism(pts2d, z0, z1, y=0.0):
    """Плоская фигура в плоскости XZ (x, z) толщиной по Y: [y-z0.. y+z1] — для ткани/лезвий."""
    n = len(pts2d)
    verts = [(x, y - z0, z) for x, z in pts2d] + [(x, y + z1, z) for x, z in pts2d]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return from_poly(verts, faces)


# ---------------------------------------------------------------- scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene
COL_MOD = bpy.data.collections.new("Modules"); scene.collection.children.link(COL_MOD)
COL_ZONE = bpy.data.collections.new("Dungeon"); scene.collection.children.link(COL_ZONE)
COL_COLL = bpy.data.collections.new("Colliders"); COL_ZONE.children.link(COL_COLL)
COL_DECOR = bpy.data.collections.new("Decor"); COL_ZONE.children.link(COL_DECOR)
COL_MARK = bpy.data.collections.new("Markers"); COL_ZONE.children.link(COL_MARK)

make_mat("M_Stylized", rough=0.92)
make_mat("M_Glow_Green", emit="#5dffb0", strength=5.0, rough=0.3)
make_mat("M_Glow_Portal", emit="#8fe6ff", strength=5.0, rough=0.3)

MODULES = {}


def module(name):
    def deco(fn):
        def wrap():
            mb = MB()
            fn(mb)
            ob = mb.build(name, COL_MOD)
            MODULES[name] = ob
            return ob
        wrap.__name__ = name
        wrap.is_module = True
        return wrap
    return deco


# ================================================================ MODULES
@module("flowers_white")
def flowers_white(mb):
    mb.add(ico(0.42, (0, 0, 0.02), (1.2, 1.0, 0.35), 1, 0.12), grad("leaf_dark", "leaf_light", -0.1, 0.25, 0.06, 0.2))
    for i in range(16):
        a = rng.uniform(0, 6.28); d = rng.uniform(0, 0.45)
        x, y = math.cos(a) * d * 1.15, math.sin(a) * d
        z = rng.uniform(0.12, 0.32)
        mb.add(ico(rng.uniform(0.06, 0.1), (x, y, z), (1, 1, 0.65), 0), solid(rng.choice(["flower_w", "flower_w", "flower_l"]), 0.03))
        if i % 3 == 0:
            mb.add(ico(0.025, (x, y, z + 0.05), sub=0), solid("flower_core"))


@module("grass_tuft")
def grass_tuft(mb):
    for i in range(7):
        a = rng.uniform(0, 6.28); d = rng.uniform(0, 0.22)
        x, y = math.cos(a) * d, math.sin(a) * d
        h = rng.uniform(0.3, 0.55)
        tip = (x + math.cos(a) * 0.15, y + math.sin(a) * 0.15, h)
        w = 0.05
        b = [(x - w, y - w * 0.5, 0), (x + w, y - w * 0.5, 0), (x, y + w, 0)]
        mb.add(from_poly(b + [tip], [(0, 1, 3), (1, 2, 3), (2, 0, 3), (2, 1, 0)]), grad("grass_0", "grass_3", 0, 0.5, 0.05, 0))


@module("bush")
def bush(mb):
    for x, y, r in [(0, 0, 0.7), (0.55, 0.2, 0.5), (-0.5, -0.15, 0.55), (0.1, 0.45, 0.45)]:
        mb.add(ico(r, (x, y, r * 0.75), (1, 1, 0.85), 1, 0.12), grad("bush_dark", "bush_light", 0, 1.2, 0.07, 0.2))


@module("leafy_plant")
def leafy_plant(mb):
    # крупные листья, как в левом нижнем углу референса
    for i in range(7):
        a = i * 6.283 / 7 + rng.uniform(-0.2, 0.2)
        L = rng.uniform(0.9, 1.3)
        tilt = rng.uniform(0.6, 0.95)
        bm = ico(1.0, (0, 0, 0), (0.28, L * 0.5, 0.05), 1, 0.05)
        bmesh.ops.transform(bm, verts=bm.verts, matrix=M((0, L * 0.45, 0), (0, 0, 0)))
        bmesh.ops.transform(bm, verts=bm.verts, matrix=M((0, 0, 0.15), (tilt, 0, 0)))
        bmesh.ops.transform(bm, verts=bm.verts, matrix=M((0, 0, 0), (0, 0, a)))
        mb.add(bm, grad("leaf_dark", "leaf_light", 0, 0.9, 0.06, 0.25))
    mb.add(cyl(0.12, 0.05, 0.6, 6), solid("stem"))


@module("rock_small")
def rock_small(mb):
    bm = ico(0.5, (0, 0, 0.22), (1.3, 1.0, 0.7), 1, 0.22, (0.3, 0.2, rng.uniform(0, 6)))
    for v in bm.verts:
        v.co.z = max(v.co.z, 0.0)
    c0, c1, mc = lin("rock_dark"), lin("rock_light"), lin("moss")
    mb.add(bm, lambda cen, n: jit(mc, 0.08) if n.z > 0.75 and cen.z > 0.25 else jit(mix(c0, c1, cen.z / 0.5), 0.07))


@module("hedge_statue")
def hedge_statue(mb):
    """Фигурный куст в форме фигуры в капюшоне (зелёные «статуи» референса)."""
    mb.add(cyl(0.58, 0.52, 0.32, 8), grad("marble_dark", "marble_mid", 0, 0.32))
    H = ("hedge_dark", "hedge_light")
    for z, r, sz in [(0.75, 0.6, 1.0), (1.4, 0.55, 1.15), (1.95, 0.45, 1.0)]:
        mb.add(ico(r, (0, 0, z), (1, 0.82, sz), 1, 0.1, (0, 0, rng.uniform(0, 6))), grad(*H, 0.3, 2.7, 0.06, 0.25))
    for sx in (-1, 1):
        mb.add(ico(0.3, (sx * 0.46, 0, 1.78), (1, 0.8, 0.9), 1, 0.1), grad(*H, 0.3, 2.7, 0.06, 0.25))
    mb.add(ico(0.36, (0, 0.04, 2.42), (0.9, 0.95, 1.3), 1, 0.08), grad(*H, 1.8, 2.95, 0.06, 0.25))


S_ROBE = ("statue_dark", "statue_light")


@module("statue_bowl")
def statue_bowl(mb):
    """Постамент + фигура в капюшоне с гребнем, держит чашу с зелёным огнём (лицом к +Y)."""
    mb.add(box((1.05, 1.05, 0.22), (0, 0, 0.11)), solid("marble_mid"))
    mb.add(box((0.85, 0.85, 0.85), (0, 0, 0.645)), grad("marble_dark", "marble_light", 0.22, 1.07))
    mb.add(box((1.05, 1.05, 0.18), (0, 0, 1.16)), solid("marble_mid"))
    for sx in (-1, 1):
        mb.add(box((0.08, 0.87, 0.6), (sx * 0.43, 0, 0.62)), solid("gold_light"))
    z0 = 1.25
    mb.add(cyl(0.44, 0.24, 1.0, 8, (0, 0, z0)), grad(*S_ROBE, z0, z0 + 1.7))
    mb.add(ico(0.3, (0, 0, z0 + 1.02), (1.25, 0.9, 0.75), 1, 0.05), grad(*S_ROBE, z0, z0 + 1.7))
    mb.add(ico(0.25, (0, -0.02, z0 + 1.36), (0.95, 1.0, 1.2), 1, 0.05), grad(*S_ROBE, z0 + 0.9, z0 + 1.8))
    mb.add(box((0.26, 0.05, 0.2), (0, 0.22, z0 + 1.32)), solid("#0b0a24"))  # тень под капюшоном
    for i in range(5):  # гребень-веер на голове
        a = -0.9 + i * 0.45
        mb.add(box((0.05, 0.36, 0.1), (math.sin(a) * 0.18, -0.12, z0 + 1.55 + math.cos(a) * 0.14), (0.0, a * 0.2, a)), solid("statue_light"))
    for sx in (-1, 1):
        mb.add(cyl(0.08, 0.07, 0.55, 6, (sx * 0.22, 0.05, z0 + 0.92), (-1.25, 0, sx * 0.15)), grad(*S_ROBE, z0, z0 + 1.6))
    bz, by = z0 + 1.0, 0.62
    mb.add(cyl(0.1, 0.3, 0.2, 10, (0, by, bz)), solid("royal_dark"))
    mb.add(cyl(0.31, 0.31, 0.05, 10, (0, by, bz + 0.18)), solid("gold_light"))
    for i in range(5):
        a = i * 1.256
        h = rng.uniform(0.25, 0.42)
        mb.add(cyl(0.07, 0.0, h, 4, (math.cos(a) * 0.1, by + math.sin(a) * 0.1, bz + 0.18)), solid("glow_green", 0), "M_Glow_Green")


@module("banner")
def banner(mb):
    """Золотой шест с перекладиной и белым знаменем с золотой каймой."""
    G = ("gold_dark", "gold_light")
    mb.add(cyl(0.12, 0.1, 0.12, 8), solid("gold_dark"))
    mb.add(cyl(0.055, 0.045, 3.5, 6), grad(*G, 0, 3.5))
    mb.add(ico(0.11, (0, 0, 3.56), sub=0), solid("gold_light"))
    mb.add(box((1.35, 0.07, 0.07), (0, 0, 3.12)), solid("gold_light"))
    for sx in (-1, 1):
        mb.add(ico(0.07, (sx * 0.69, 0, 3.12), sub=0), solid("gold_light"))
    W, top, bot, tail = 1.1, 3.06, 1.35, 1.0
    cloth = [(-W / 2, top), (W / 2, top), (W / 2, tail), (0.0, bot), (-W / 2, tail)]
    mb.add(prism(cloth, 0.02, 0.02, 0.06), grad("cloth_dark", "cloth", 1.0, 3.1, 0.03, 0.05))
    for sx in (-1, 1):
        mb.add(box((0.08, 0.06, top - tail), (sx * (W / 2 - 0.04), 0.06, (top + tail) / 2)), solid("gold_light"))
    mb.add(box((W, 0.06, 0.09), (0, 0.06, top - 0.06)), solid("gold_light"))
    mb.add(box((0.3, 0.07, 0.3), (0, 0.06, 2.3), (0, math.pi / 4, 0)), solid("statue_dark"))
    mb.add(box((0.14, 0.08, 0.14), (0, 0.06, 2.3), (0, math.pi / 4, 0)), solid("gold_light"))


def ivy(mb, h0, h1, rad, turns=1.6, n=26, seed=0):
    rr = random.Random(seed)
    for i in range(n):
        t = i / (n - 1)
        a = t * turns * 6.283 + rr.uniform(-0.3, 0.3)
        z = h0 + (h1 - h0) * t
        s = rr.uniform(0.16, 0.26)
        mb.add(ico(s, (math.cos(a) * rad, math.sin(a) * rad, z), (1.2, 0.45, 1.0), 0, 0.1, (0, 0, a + 1.57)),
               grad("ivy_dark", "ivy_light", h0, h1 + 1, 0.1, 0.25))


def column(mb, H, broken=False, seed=0, ivy_on=True):
    mb.add(box((1.3, 1.3, 0.35), (0, 0, 0.175)), grad("marble_dark", "marble_mid", 0, 0.35))
    mb.add(cyl(0.6, 0.6, 0.25, 12, (0, 0, 0.35)), solid("marble_mid"))
    bm = cyl(0.48, 0.42, H, 12, (0, 0, 0.6))
    if broken:
        rr = random.Random(seed)
        for v in bm.verts:
            if v.co.z > 0.6 + H - 0.01:
                v.co.z += rr.uniform(-0.7, 0.15)
    mb.add(bm, grad("marble_dark", "marble_light", 0.6, 0.6 + H, 0.04, 0.15))
    if not broken:
        mb.add(cyl(0.45, 0.65, 0.35, 12, (0, 0, 0.6 + H)), solid("gold_light"))
        mb.add(box((1.4, 1.4, 0.28), (0, 0, 0.95 + H + 0.14)), solid("marble_mid"))
    if ivy_on:
        ivy(mb, 0.4, 0.6 + H * (0.75 if broken else 0.9), 0.5, 1.7, int(10 + H * 5), seed)


@module("column_marble")
def column_marble(mb): column(mb, 4.0, False, 21)


@module("column_broken")
def column_broken(mb):
    column(mb, 1.9, True, 22)
    mb.add(cyl(0.45, 0.45, 1.1, 12, (1.3, 0.4, 0.45), (0, math.pi / 2, 0.4), base=False), grad("marble_dark", "marble_light", 0, 1))


@module("support_column")
def support_column(mb):
    """Колонна под островом: уходит вниз, в облака (верх — капитель под скалой)."""
    H = 16.0
    mb.add(box((1.9, 1.9, 0.4), (0, 0, -0.2)), solid("marble_mid"))
    mb.add(cyl(1.0, 0.75, 0.5, 12, (0, 0, -0.9)), solid("gold_light"))
    bm = cyl(0.72, 0.72, H, 16, (0, 0, -0.9 - H))
    mb.add(bm, grad("cliff_3", "marble_light", -H, 0, 0.03, 0.1))
    for i in range(16):  # каннелюры — тёмные полосы
        a = i * 6.283 / 16
        mb.add(box((0.08, 0.05, H - 0.4), (math.cos(a) * 0.71, math.sin(a) * 0.71, -0.9 - H / 2), (0, 0, a + 1.57)), solid("cliff_3"))


@module("ruin_wall")
def ruin_wall(mb):
    rr = random.Random(5)
    for i in range(5):
        h = rr.uniform(0.6, 1.8) if i not in (0, 4) else rr.uniform(0.4, 0.9)
        mb.add(box((0.95, 0.7, h), (-2 + i, 0, h / 2), (0, 0, rr.uniform(-0.05, 0.05))), grad("marble_dark", "marble_light", 0, 1.8, 0.05))
    mb.add(box((1.8, 0.8, 0.25), (-0.5, 0, 1.75), (0, 0.06, 0)), solid("marble_mid"))
    mb.add(box((4.9, 0.12, 0.16), (0, 0.38, 0.5)), solid("gold_light"))
    ivy(mb, 0.2, 1.5, 0.45, 0.0, 6, 7)
    for k in range(8):
        mb.add(ico(rr.uniform(0.18, 0.3), (rr.uniform(-2.3, 2.3), rr.uniform(-0.45, 0.45), rr.uniform(0.3, 1.5)), (1, 0.5, 1), 0, 0.1),
               grad("ivy_dark", "ivy_light", 0, 2, 0.1))


@module("ruin_block")
def ruin_block(mb):
    mb.add(box((1.2, 0.9, 0.7), (0, 0, 0.35), (0, 0, 0.1)), grad("marble_dark", "marble_light", 0, 0.7))
    mb.add(box((0.8, 0.7, 0.5), (0.7, 0.5, 0.25), (0.15, 0.05, 0.6)), grad("marble_dark", "marble_light", 0, 0.7))
    mb.add(ico(0.25, (-0.3, 0.2, 0.72), (1.2, 1, 0.5), 0, 0.1), solid("moss"))


@module("vase_tall")
def vase_tall(mb):
    """Высокая синяя амфора с золотыми поясами (как в левом верхнем углу референса)."""
    prof = [(0.0, 0.32), (0.25, 0.38), (0.9, 0.55), (1.6, 0.5), (2.1, 0.3), (2.35, 0.24), (2.6, 0.34)]
    for i in range(len(prof) - 1):
        z0, r0 = prof[i]; z1, r1 = prof[i + 1]
        band = i in (0, 3, 5)
        mb.add(cyl(r0, r1, z1 - z0, 12, (0, 0, z0)), solid("gold_light") if band else grad("royal_dark", "royal_light", 0, 2.6, 0.04, 0.2))
    for i in range(6):  # зубчатый орнамент
        a = i * 6.283 / 6
        mb.add(box((0.12, 0.06, 0.3), (math.cos(a) * 0.53, math.sin(a) * 0.53, 1.1), (0, 0, a + 1.57)), solid("gold_light"))


@module("arrows")
def arrows(mb):
    for i in range(3):
        x, y = rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4)
        rx, ry = rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6)
        R = Euler((rx, ry, rng.uniform(0, 6))).to_matrix()
        base = Vector((x, y, -0.1))
        tip = base + R @ Vector((0, 0, 1.0))
        bm = box((0.035, 0.035, 1.0), (0, 0, 0.5))
        bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Translation(base) @ R.to_4x4())
        mb.add(bm, solid("arrow"))
        for k in range(3):
            a = k * 2.094
            fb = box((0.01, 0.12, 0.22), (math.cos(a) * 0.05, math.sin(a) * 0.05, 0.85), (0, 0, a))
            bmesh.ops.transform(fb, verts=fb.verts, matrix=Matrix.Translation(base) @ R.to_4x4())
            mb.add(fb, solid("fletch"))


def slabs(mb, cells, seed):
    rr = random.Random(seed)
    for (i, j) in cells:
        w, d = rr.uniform(0.75, 0.95), rr.uniform(0.5, 0.65)
        mb.add(box((w, d, 0.1), (i * 1.0 + rr.uniform(-0.05, 0.05), j * 0.7 + rr.uniform(-0.05, 0.05), 0.03), (0, 0, rr.uniform(-0.08, 0.08))),
               lambda c, n: jit(lin(rr.choice(["tile_0", "tile_1", "tile_2", "tile_3"])), 0.03) if n.z > 0.5 else jit(lin("tile_edge"), 0.03))


@module("slabs_A")
def slabs_A(mb):
    slabs(mb, [(i, j) for i in range(-2, 2) for j in range(-2, 3) if (i * 7 + j * 3) % 5 != 0], 31)


@module("slabs_B")
def slabs_B(mb):
    slabs(mb, [(i, j) for i in range(-3, 3) for j in range(-1, 1) if (i + j) % 4 != 1] + [(0, 1), (1, 1), (-1, -2)], 32)


@module("slabs_C")
def slabs_C(mb):
    slabs(mb, [(i, j) for i in range(-1, 2) for j in range(-1, 2)], 33)


for fn in list(globals().values()):
    if callable(fn) and getattr(fn, "is_module", False):
        fn()


# ================================================================ ISLANDS
class Island:
    def __init__(self, name, cx, cy, ax, ay, z, seed, depth=13.0, exp=2.6, walk=False):
        self.name, self.cx, self.cy, self.ax, self.ay, self.z = name, cx, cy, ax, ay, z
        self.seed, self.depth, self.exp, self.walk = seed, depth, exp, walk

    def radius(self, th):
        c, s = abs(math.cos(th)), abs(math.sin(th))
        se = ((c / self.ax) ** self.exp + (s / self.ay) ** self.exp) ** (-1 / self.exp)
        k = 1 + 0.07 * noise.noise(Vector((math.cos(th) * 1.8, math.sin(th) * 1.8, self.seed))) \
              + 0.03 * noise.noise(Vector((math.cos(th) * 5, math.sin(th) * 5, self.seed + 3)))
        return se * k

    def inside(self, x, y, inset=0.0):
        dx, dy = x - self.cx, y - self.cy
        return math.hypot(dx, dy) < self.radius(math.atan2(dy, dx)) - inset

    def outline(self, inset=0.0, n=160):
        pts = []
        for i in range(n):
            th = 6.283185 * i / n
            r = self.radius(th) - inset
            pts.append(Vector((self.cx + math.cos(th) * r, self.cy + math.sin(th) * r)))
        return pts


ENTRY = Island("Entry", 0.0, -25.0, 7.5, 5.2, 0.0, 11, 12.0, walk=True)
MAIN = Island("Main", 1.0, 3.5, 17.0, 15.5, 2.0, 12, 16.0, 2.4, walk=True)
TERRACE = Island("Terrace", -21.5, 17.5, 6.5, 5.5, 5.5, 13, 14.0)
BASIN_I = Island("BasinIsle", 17.5, -16.5, 5.0, 4.5, 0.8, 14, 10.0)
LEAF_I = Island("LeafIsle", -15.5, -19.5, 5.2, 4.2, -0.6, 15, 9.0)
ISLANDS = [ENTRY, MAIN, TERRACE, BASIN_I, LEAF_I]

# мост и дорожки
BR_X = 0.0
BR_HALF = 1.6      # полуширина моста (до осей перил)


def edge_y(isl, x, step):
    """Край острова по линии x = const: идём от центра острова, пока точка внутри."""
    y = isl.cy
    while isl.inside(x, y, 0.0):
        y += step
    return y


_xs = [BR_X - BR_HALF + 0.2 * i for i in range(int(BR_HALF * 10) + 1)]
MAIN_EDGE = {round(x, 2): edge_y(MAIN, x, -0.02) for x in _xs}    # южный край главного острова
ENTRY_EDGE = {round(x, 2): edge_y(ENTRY, x, 0.02) for x in _xs}   # северный край входного
# Лестница начинается за 0.4 м до самого дальнего выступа края и заканчивается так же:
# поверхность пандуса везде выше скалы, а на островах её продолжают ровные площадки.
BR_Y0 = max(ENTRY_EDGE.values()) + 0.4    # низ лестницы (z 0)
BR_Y1 = min(MAIN_EDGE.values()) - 0.4     # верх лестницы (z 2)
STATUE_LOW_Y = {sx: ENTRY_EDGE[round(BR_X + sx * BR_HALF, 2)] - 0.7 for sx in (-1, 1)}
STATUE_TOP_Y = {sx: MAIN_EDGE[round(BR_X + sx * BR_HALF, 2)] + 0.7 for sx in (-1, 1)}
RUNE = Vector((2.0, 2.5))
GATE = Vector((11.5, 14.0))
GATE_ROT = -0.66
PATH = [(0, -10.6), (0.6, -5.0), (RUNE.x, RUNE.y - 3.4), (RUNE.x + 3.0, RUNE.y + 3.0), (8.0, 9.5), (GATE.x - 0.5, GATE.y - 1.2)]
# Врата входа у нижнего края; героиня появляется в 5,7 м перед ними — при наклоне камеры 42°
# невысокая арка (≈4.7 м) её не загораживает.
ENTRY_GATE = Vector((0.0, -29.3))
SPAWN = Vector((0.0, -23.6))


def seg_dist(p, a, b):
    ab = b - a
    t = max(0, min(1, (p - a).dot(ab) / max(1e-9, ab.length_squared)))
    return (p - (a + ab * t)).length


def poly_dist(p, poly):
    return min(seg_dist(p, Vector(poly[i]), Vector(poly[i + 1])) for i in range(len(poly) - 1))


def bridge_dist(p):
    return seg_dist(p, Vector((BR_X, BR_Y0 - 1.5)), Vector((BR_X, BR_Y1 + 1.5)))


def island_height(isl, x, y):
    h = 0.12 * noise.noise(Vector((x * 0.15, y * 0.15, isl.seed))) + 0.05 * noise.noise(Vector((x * 0.5, y * 0.5, isl.seed + 9)))
    if isl.walk:
        h *= smooth(1.6, 4.5, bridge_dist(Vector((x, y))))
    return isl.z + h


G = [lin(h) for h in ("grass_0", "grass_1", "grass_2", "grass_3")]
TILE = [lin(h) for h in ("tile_0", "tile_1", "tile_2", "tile_3")]
CLIFF = [lin(h) for h in ("cliff_0", "cliff_1", "cliff_2", "cliff_3")]


def build_island(isl):
    bm = bmesh.new()
    S = 0.9
    nx, ny = int(2 * isl.ax / S) + 4, int(2 * isl.ay / S) + 4
    x0, y0 = isl.cx - nx * S / 2, isl.cy - ny * S / 2
    grid = {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            grid[i, j] = bm.verts.new((x0 + i * S + rng.uniform(-0.25, 0.25), y0 + j * S + rng.uniform(-0.25, 0.25), 0))
    for i in range(nx):
        for j in range(ny):
            vs = [grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]]
            if all(isl.inside(v.co.x, v.co.y, 0.2) for v in vs):
                bm.faces.new(vs)
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    for v in [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)]:
        th = math.atan2(v.co.y - isl.cy, v.co.x - isl.cx)
        r = isl.radius(th) - 0.2 + rng.uniform(-0.15, 0.15)
        v.co.x, v.co.y = isl.cx + math.cos(th) * r, isl.cy + math.sin(th) * r
    for v in bm.verts:
        v.co.z = island_height(isl, v.co.x, v.co.y)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY")
    top_faces = set(bm.faces)
    # обрывы: скала сначала чуть выступает, потом сужается книзу (парящий остров)
    k = isl.depth / 14.0
    rings = [(-0.55, 0.22), (-2.4 * k, 0.6), (-4.8 * k, 0.4), (-7.4 * k, -0.7), (-10.0 * k, -2.2), (-12.4 * k, -4.2)]
    edges = [e for e in bm.edges if e.is_boundary]
    for dz, out in rings:
        ret = bmesh.ops.extrude_edge_only(bm, edges=edges)
        nv = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
        edges = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMEdge) and g.is_boundary]
        for v in nv:
            d = Vector((v.co.x - isl.cx, v.co.y - isl.cy, 0))
            d.normalize()
            o = out * (1 + 0.25 * abs(dz) / 6) + 0.6 * noise.noise(Vector((v.co.x * 0.4, v.co.y * 0.4, dz)))
            v.co += d * o
            v.co.z = isl.z + dz + rng.uniform(-0.3, 0.3)
    # низ — «сосулька» из скалы
    tip = bm.verts.new((isl.cx, isl.cy, isl.z - isl.depth))
    for e in edges:
        bm.faces.new([e.verts[0], e.verts[1], tip])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    up = sum(f.normal.z for f in top_faces if f.is_valid)
    if up < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm)

    def col(cen, n):
        p = Vector((cen.x, cen.y))
        if cen.z < isl.z - 0.3:
            if cen.z > isl.z - 0.75:
                return jit(lin("grass_0"), 0.05)
            band = int(math.floor((cen.z - isl.z) * 0.9 + 0.7 * noise.noise(Vector((cen.x * 0.2, cen.y * 0.2, 2)))))
            c = CLIFF[band % 4]
            return jit(mul(c, 0.68 + 0.32 * smooth(isl.z - isl.depth, isl.z, cen.z)), 0.04)
        if isl is MAIN and poly_dist(p, PATH) < 1.0 + 0.4 * noise.noise(Vector((cen.x * 0.5, cen.y * 0.5, 4))):
            return jit(rng.choice(TILE), 0.03)
        if isl is ENTRY and (p - SPAWN).length < 2.6:
            return jit(rng.choice(TILE), 0.03)
        t = 0.5 + 0.6 * noise.noise(Vector((cen.x * 0.08, cen.y * 0.08, 9 + isl.seed)))
        t = max(0, min(0.999, t)) * 3
        i = int(t)
        c = mix(G[i], G[min(3, i + 1)], t - i)
        if n.z < 0.8:
            c = mul(c, 0.85)
        return jit(c, 0.05)

    mb = MB()
    mb.add(bm, col)
    ob = mb.build(f"Island_{isl.name}-col" if isl.walk else f"Island_{isl.name}", COL_ZONE)
    return ob, bvh


BVHS = []
for isl in ISLANDS:
    _, b = build_island(isl)
    BVHS.append(b)


def ground(x, y):
    best = None
    for b in BVHS:
        hit = b.ray_cast(Vector((x, y, 80)), Vector((0, 0, -1)))
        if hit[0] is not None and (best is None or hit[0].z > best):
            best = hit[0].z
    return best if best is not None else 0.0


# ================================================================ HERO PIECES
def unique(name, fn, loc=(0, 0, 0), rot=0.0, coll=None):
    mb = MB()
    fn(mb)
    ob = mb.build(name, coll or COL_ZONE)
    ob.location = loc
    ob.rotation_euler = (0, 0, rot)
    return ob


def collider(name, dims, loc, rot_z=0.0, rot=None):
    bm = box(dims, (0, 0, dims[2] / 2))
    me = bpy.data.meshes.new(name + "_col")
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name + "-convcolonly", me)
    o.location = loc
    o.rotation_euler = rot if rot else (0, 0, rot_z)
    COL_COLL.objects.link(o)
    return o


# --- мост-лестница со статуями на углах перил
def bridge(mb):
    L = BR_Y1 - BR_Y0
    n = 12
    for i in range(n):
        y = BR_Y0 + L * (i + 0.5) / n
        top = 2.0 * (i + 0.5) / n   # середина проступи — ровно на линии пандуса
        mb.add(box((2.7, L / n + 0.03, 0.34), (BR_X, y, top - 0.17)),
               lambda c, nn: jit(lin(rng.choice(["tile_0", "tile_2"])), 0.03) if nn.z > 0.5 else jit(lin("tile_edge"), 0.03))
    # мох и лепестки на ступенях
    for i in range(16):
        y = rng.uniform(BR_Y0 + 0.4, BR_Y1 - 0.4)
        z = 2.0 * (math.floor((y - BR_Y0) / L * n) + 0.5) / n
        mb.add(ico(rng.uniform(0.12, 0.22), (rng.uniform(-1.1, 1.1), y, z), (1.4, 1, 0.25), 0, 0.1),
               solid(rng.choice(["moss", "statue_light", "flower_w"]), 0.05))
    ang = math.atan2(2.0, L)
    mid = Vector((BR_X, (BR_Y0 + BR_Y1) / 2, 1.0))
    # несущая балка
    mb.add(box((2.9, math.hypot(L, 2.0) + 0.4, 0.7), (mid.x, mid.y, mid.z - 0.75), (ang, 0, 0)), grad("cliff_3", "marble_mid", -1, 2))
    # перила: толстые, сверху мох
    for sx in (-1, 1):
        bm = box((0.5, math.hypot(L, 2.0) + 0.1, 0.8), (BR_X + sx * BR_HALF, mid.y, mid.z + 0.25), (ang, 0, 0))
        mb.add(bm, lambda c, nn: jit(lin("moss"), 0.06) if nn.z > 0.6 else jit(lin("marble_mid"), 0.04))
        for k in range(6):
            t = (k + 0.5) / 6
            mb.add(ico(0.22, (BR_X + sx * 1.62, BR_Y0 + L * t, 2.0 * t + 0.68), (1.1, 1.6, 0.5), 0, 0.12), solid("ivy_light"))
    # опоры под постаменты статуй (на островах) и ровные куски перил от лестницы до них
    for sx in (-1, 1):
        for (y_s, y_end, z) in ((STATUE_LOW_Y[sx], BR_Y0, 0.0), (STATUE_TOP_Y[sx], BR_Y1, 2.0)):
            mb.add(box((0.9, 0.9, 0.7), (BR_X + sx * BR_HALF, y_s, z + 0.1)), grad("marble_dark", "marble_mid", z, z + 0.5))
            a, b = sorted((y_s, y_end))
            if b - a > 0.05:
                mb.add(box((0.5, b - a + 0.1, 0.8), (BR_X + sx * BR_HALF, (a + b) / 2, z + 0.25)),
                       lambda c, nn: jit(lin("moss"), 0.06) if nn.z > 0.6 else jit(lin("marble_mid"), 0.04))


unique("Bridge", bridge)
L_br = BR_Y1 - BR_Y0
ramp_len = math.hypot(L_br, 2.0)
ramp_ang = math.atan2(2.0, L_br)
rc = Vector((BR_X, (BR_Y0 + BR_Y1) / 2, 1.0)) - Vector((0, -math.sin(ramp_ang), math.cos(ramp_ang))) * 0.2


def col_box(name, dims, loc, rot=(0, 0, 0)):
    bm = box(dims, (0, 0, 0))
    me = bpy.data.meshes.new(name + "_col"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name + "-colonly", me)
    o.location = loc; o.rotation_euler = rot
    COL_COLL.objects.link(o)
    return o


# Под ступенями — ровный наклонный пандус: верх проходит ровно через (BR_Y0, z 0) и (BR_Y1, z 2),
# то есть везде выше скал островов. На островах его продолжают ровные площадки на высоте земли
# (острова у моста выровнены по высоте), поэтому ни на подъёме, ни на стыках нет ступенек.
col_box("BridgeRamp", (2.9, ramp_len, 0.4), rc, (ramp_ang, 0, 0))
col_box("BridgeLandingTop", (2.9, 3.0, 0.4), (BR_X, BR_Y1 + 1.5, 2.0 - 0.2))
col_box("BridgeLandingBottom", (2.9, 3.0, 0.4), (BR_X, BR_Y0 - 1.5, -0.2))


# --- врата выхода (золотые, свечение включается, когда враги побеждены)
def exit_gate(mb):
    mb.add(box((6.4, 3.0, 0.3), (0, 0.3, 0.15)), solid("marble_mid"))
    mb.add(box((5.4, 2.2, 0.3), (0, 0.3, 0.45)), solid("marble_light"))
    R, cz = 2.3, 3.7
    for sx in (-1, 1):
        mb.add(box((1.0, 1.0, 3.4), (sx * 2.6, 0, 0.6 + 1.7)), grad("royal_dark", "royal_light", 0.6, 4.0, 0.04, 0.2))
        mb.add(box((1.25, 1.25, 0.3), (sx * 2.6, 0, 0.75)), solid("gold_light"))
        mb.add(box((1.25, 1.25, 0.3), (sx * 2.6, 0, 4.0)), solid("gold_light"))
        mb.add(box((0.2, 1.02, 2.2), (sx * 2.6, 0, 2.4)), solid("gold_light"))
    n = 14
    for i in range(n):  # золотое кольцо арки
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        x, z = math.cos(am) * R, cz + math.sin(am) * R
        mb.add(box((0.7, 0.9, R * math.pi / n + 0.12), (x, 0, z), (0, -am, 0)), grad("gold_dark", "gold_light", 3, 6.3, 0.04, 0.2))
    for i in range(9):  # лучи-шипы, как у солнца
        a = math.pi * (i + 0.5) / 9
        x, z = math.cos(a) * (R + 0.75), cz + math.sin(a) * (R + 0.75)
        mb.add(cyl(0.16, 0.0, 0.8, 4, (math.cos(a) * (R + 0.35), 0, cz + math.sin(a) * (R + 0.35)), (0, math.pi / 2 - a, 0)), solid("gold_light"))
    mb.add(ico(0.38, (0, 0, cz + R + 0.55), (1, 0.6, 1), 1, 0.02), solid("#d9254a"))  # рубин на вершине
    mb.add(cyl(0.4, 0.4, 0.15, 10, (0, 0, cz + R + 0.55), (math.pi / 2, 0, 0), base=False), solid("gold_light"))


def gate_membrane(mb, R=2.3, cz=3.7, y=0.0):
    ring = [(R, 0.6)] + [(math.cos(math.pi * k / 14) * R, cz + math.sin(math.pi * k / 14) * R) for k in range(0, 15)] + [(-R, 0.6)]
    mb.add(prism(ring, 0.05, 0.05, y), solid("portal_glow", 0), "M_Glow_Portal")


gate = unique("ExitGate", exit_gate, (GATE.x, GATE.y, ground(GATE.x, GATE.y) - 0.1), GATE_ROT)
memb = unique("ExitGate_Membrane", lambda mb: gate_membrane(mb, 2.0, 3.7), gate.location.copy(), GATE_ROT)
for sx in (-1, 1):
    off = Matrix.Rotation(GATE_ROT, 3, "Z") @ Vector((sx * 2.6, 0, 0))
    collider(f"ExitGate_P{sx}", (1.2, 1.2, 5), gate.location + off, GATE_ROT)


# --- врата входа (каменные, откуда героиня приходит)
def entry_gate(mb):
    s0, s1 = "marble_dark", "marble_light"
    mb.add(box((5.0, 1.8, 0.3), (0, 0, 0.15)), solid("marble_mid"))
    for sx in (-1, 1):
        mb.add(box((0.8, 0.8, 2.4), (sx * 1.9, 0, 0.3 + 1.2)), grad(s0, s1, 0.3, 2.7))
        mb.add(box((1.0, 1.0, 0.25), (sx * 1.9, 0, 2.8)), solid("gold_light"))
    R, cz, n = 1.9, 2.7, 9
    for i in range(n):
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        mb.add(box((0.8, 0.8, R * math.pi / n + 0.1), (math.cos(am) * R, 0, cz + math.sin(am) * R), (0, -am, 0)), grad(s0, s1, 3, 5.4))
    mb.add(box((0.5, 0.9, 0.6), (0, 0, cz + R + 0.1)), solid("glow_green", 0), "M_Glow_Green")


eg = unique("EntryGate", entry_gate, (ENTRY_GATE.x, ENTRY_GATE.y, ground(ENTRY_GATE.x, ENTRY_GATE.y) - 0.05), 0.0)
unique("EntryGate_Membrane", lambda mb: gate_membrane(mb, 1.5, 2.7), eg.location.copy(), 0.0)
for sx in (-1, 1):
    collider(f"EntryGate_P{sx}", (1.0, 1.0, 4), eg.location + Vector((sx * 1.9, 0, 0)))
collider("EntryGate_Back", (4.6, 0.6, 4), eg.location + Vector((0, -0.4, 0)))


# --- руна в центре главного острова
def rune(mb):
    def arc(r0, r1, a0, a1, segs, colfn, mat="M_Stylized", h=0.07):
        for i in range(segs):
            t0, t1 = a0 + (a1 - a0) * i / segs, a0 + (a1 - a0) * (i + 1) / segs
            pts = [(math.cos(t0) * r0, math.sin(t0) * r0), (math.cos(t1) * r0, math.sin(t1) * r0),
                   (math.cos(t1) * r1, math.sin(t1) * r1), (math.cos(t0) * r1, math.sin(t0) * r1)]
            verts = [(x, y, 0) for x, y in pts] + [(x, y, h) for x, y in pts]
            faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
            mb.add(from_poly(verts, faces), colfn, mat)
    st = lambda c, n: jit(lin(rng.choice(["tile_0", "tile_2"])), 0.03) if n.z > 0.5 else jit(lin("tile_edge"), 0.03)
    for k in range(4):  # внешнее кольцо с разрывами
        a = k * math.pi / 2 + 0.25
        arc(3.0, 3.45, a, a + math.pi / 2 - 0.5, 6, st)
    for k in range(3):  # внутреннее кольцо
        a = k * 2.094 + 1.0
        arc(1.8, 2.15, a, a + 1.6, 5, st)
    for k in range(4):  # крючки-символы
        a = k * math.pi / 2 + 0.95
        x, y = math.cos(a) * 2.6, math.sin(a) * 2.6
        mb.add(box((0.32, 0.85, 0.07), (x, y, 0.035), (0, 0, a)), st)
        mb.add(box((0.6, 0.3, 0.07), (x + math.cos(a + 1.57) * 0.3, y + math.sin(a + 1.57) * 0.3, 0.035), (0, 0, a)), st)
    glow = solid("glow_green", 0)
    for k in range(4):  # светящиеся вставки
        a = k * math.pi / 2 + 0.25 + math.pi / 4 - 0.25
        mb.add(box((0.22, 0.22, 0.05), (math.cos(a) * 3.22, math.sin(a) * 3.22, 0.06), (0, 0, a + 0.785)), glow, "M_Glow_Green")
    mb.add(cyl(0.55, 0.55, 0.05, 12, (0, 0, 0.02)), st)
    mb.add(cyl(0.3, 0.3, 0.06, 12, (0, 0, 0.03)), glow, "M_Glow_Green")


unique("RuneCircle", rune, (RUNE.x, RUNE.y, ground(RUNE.x, RUNE.y) - 0.02), 0.2, COL_DECOR)


# --- круглая чаша-бассейн на юго-восточном островке
def basin(mb):
    for i in range(16):
        a0, a1 = i * 6.283 / 16, (i + 1) * 6.283 / 16
        am = (a0 + a1) / 2
        mb.add(box((0.6, 2.0 * 2.1 * math.sin(math.pi / 16) + 0.05, 0.9), (math.cos(am) * 2.1, math.sin(am) * 2.1, 0.45), (0, 0, am)),
               grad("marble_dark", "marble_light", 0, 0.9))
        mb.add(box((0.7, 2.0 * 2.1 * math.sin(math.pi / 16) + 0.08, 0.12), (math.cos(am) * 2.1, math.sin(am) * 2.1, 0.95), (0, 0, am)), solid("gold_light"))
    mb.add(cyl(1.85, 1.85, 0.08, 16, (0, 0, 0.62)), lambda c, n: jit(mix(lin("water_0"), lin("water_1"), 0.5 + 0.5 * noise.noise(Vector((c.x, c.y, 3)))), 0.03))
    mb.add(cyl(0.3, 0.22, 1.2, 8, (0, 0, 0.6)), grad("marble_dark", "marble_light", 0.6, 1.8))
    mb.add(ico(0.32, (0, 0, 1.95), (1, 1, 0.7), 1), solid("glow_green", 0), "M_Glow_Green")


unique("Basin", basin, (BASIN_I.cx, BASIN_I.cy, ground(BASIN_I.cx, BASIN_I.cy) - 0.1), 0.0)

# ================================================================ PLACEMENT
OCC = []
COUNT = {}
DECOR = {"grass_tuft", "flowers_white", "slabs_A", "slabs_B", "slabs_C", "rock_small", "arrows"}


def free(x, y, r):
    return all(math.hypot(x - ox, y - oy) > r + orr for ox, oy, orr in OCC)


def place(mod, x, y, rot=None, scale=1.0, r=1.0, sink=0.08, col=None, z=None):
    rot = rng.uniform(0, 6.283) if rot is None else rot
    COUNT[mod] = COUNT.get(mod, 0) + 1
    o = bpy.data.objects.new(f"{mod}_{COUNT[mod]:03d}", MODULES[mod].data)
    gz = ground(x, y) if z is None else z
    o.location = (x, y, gz - sink)
    o.rotation_euler = (0, 0, rot)
    o.scale = (scale,) * 3
    (COL_DECOR if mod in DECOR else COL_ZONE).objects.link(o)
    OCC.append((x, y, r * scale))
    if col:
        collider(o.name, tuple(c * scale for c in col), (x, y, gz - sink), rot)
    return o


# заняты: мост, врата, руна (центр — место боя), дорожка
OCC += [(0, (BR_Y0 + BR_Y1) / 2, 4.0), (0, BR_Y1 + 1.5, 1.8), (GATE.x, GATE.y, 3.6), (ENTRY_GATE.x, ENTRY_GATE.y, 2.8), (RUNE.x, RUNE.y, 3.8), (SPAWN.x, SPAWN.y, 1.6),
        (BASIN_I.cx, BASIN_I.cy, 2.6)]

# статуи-чашники на углах перил моста (смотрят наружу, чаши протянуты в стороны)
for sx in (-1, 1):
    for (y, z) in ((STATUE_LOW_Y[sx], 0.0), (STATUE_TOP_Y[sx], 2.0)):
        place("statue_bowl", BR_X + sx * BR_HALF, y, -sx * math.pi / 2, 0.85, 0.6, 0.0, (0.75, 0.75, 3.2), z=z + 0.45)

# фигурные кусты вокруг руны и у дорожки (как на референсе)
for (x, y) in [(-4.5, 6.0), (7.5, -1.5), (-2.0, -4.5), (6.5, 7.5), (-7.0, -2.0), (12.0, 4.0)]:
    place("hedge_statue", x, y, rng.uniform(-0.4, 0.4), rng.uniform(0.95, 1.1), 1.0, 0.05, (0.95, 0.95, 2.8))

# знамёна
for (x, y, rz) in [(GATE.x - 4.6, GATE.y - 2.6, GATE_ROT), (GATE.x + 3.0, GATE.y - 4.6, GATE_ROT),
                   (-2.8, BR_Y1 + 2.4, 0.2), (2.9, BR_Y1 + 2.2, -0.2), (-3.4, -27.8, 0.0), (3.4, -27.8, 0.0)]:
    place("banner", x, y, rz, 1.0, 0.6, 0.02, (0.3, 0.3, 3.4))

# руины и колонны по краям главного острова
for (m, x, y) in [("column_broken", -12.5, 1.0), ("column_marble", -10.5, 10.5), ("ruin_block", 14.5, -4.0),
                  ("column_broken", 15.0, 6.5), ("ruin_block", -9.5, -6.5), ("column_marble", 4.5, 15.5),
                  ("ruin_wall", -4.0, 15.0)]:
    if m == "ruin_wall":
        place(m, x, y, 0.15, 1.0, 2.6, 0.05, (4.8, 0.8, 1.8))
    elif m == "ruin_block":
        place(m, x, y, None, 1.0, 1.0, 0.05, (1.3, 1.1, 1.0))
    else:
        place(m, x, y, None, 1.0, 1.0, 0.05, (1.2, 1.2, 4.5))

# терраса с руинами (выше главного острова, не проходима — только для вида)
T = TERRACE
for (m, dx, dy, rz) in [("ruin_wall", 0.5, 2.5, 0.0), ("vase_tall", -2.6, 0.8, 0.0), ("vase_tall", 2.8, -0.6, 0.0),
                        ("banner", -0.8, 1.2, 0.0), ("banner", 1.8, 1.2, 0.0), ("column_marble", -4.2, -1.0, 0.0),
                        ("column_broken", 3.8, 2.2, 1.0), ("hedge_statue", 0.4, -2.2, 0.0), ("bush", -3.6, -2.8, None),
                        ("bush", 4.5, -2.5, None), ("leafy_plant", -1.5, -3.6, None)]:
    place(m, T.cx + dx, T.cy + dy, rz, 1.0, 1.0, 0.05)

# островок с листьями (слева внизу) и бассейн (справа внизу)
for (m, dx, dy) in [("leafy_plant", -1.0, 0.5), ("leafy_plant", 1.5, -0.8), ("bush", 0.2, 2.0), ("bush", -2.6, -1.4),
                    ("hedge_statue", 2.0, 1.6), ("leafy_plant", -3.0, 1.4)]:
    place(m, LEAF_I.cx + dx, LEAF_I.cy + dy, None, rng.uniform(0.9, 1.2), 1.0, 0.05)
for (m, dx, dy) in [("vase_tall", 2.8, 1.6), ("bush", -2.8, 1.8), ("leafy_plant", 2.6, -2.0)]:
    place(m, BASIN_I.cx + dx, BASIN_I.cy + dy, None, 1.0, 1.0, 0.05)

# колонны под островами
for isl, fracs in [(MAIN, [0.62, 0.7, 0.8, 0.9, 0.98, 0.15, 0.3]), (ENTRY, [0.62, 0.88]), (TERRACE, [0.75]), (BASIN_I, [0.6])]:
    for f in fracs:
        th = f * 6.283
        r = isl.radius(th) * 0.86
        x, y = isl.cx + math.cos(th) * r, isl.cy + math.sin(th) * r
        o = bpy.data.objects.new(f"support_column_{len(OCC):03d}", MODULES["support_column"].data)
        o.location = (x, y, isl.z - 2.8)
        COL_ZONE.objects.link(o)


# ---------------------------------------------------------------- scatter
def scatter(isl, mods, count, rmin, cond=lambda p: True, scale=(0.8, 1.2), col=None, tries=4000, weights=None, inset=1.0):
    n = 0
    for _ in range(tries):
        if n >= count:
            break
        x, y = rng.uniform(isl.cx - isl.ax, isl.cx + isl.ax), rng.uniform(isl.cy - isl.ay, isl.cy + isl.ay)
        if not isl.inside(x, y, inset):
            continue
        p = Vector((x, y))
        if not cond(p):
            continue
        s = rng.uniform(*scale)
        if not free(x, y, rmin * s):
            continue
        m = rng.choices(mods, weights=weights)[0] if weights else rng.choice(mods)
        place(m, x, y, None, s, rmin, 0.06 if m.startswith("slabs") else 0.1, col)
        n += 1
    return n


off_path = lambda p: poly_dist(p, PATH) > 1.8 and bridge_dist(p) > 2.5
edge = lambda isl, k: (lambda p: not isl.inside(p.x, p.y, k))
scatter(MAIN, ["bush", "leafy_plant"], 14, 1.0, lambda p: off_path(p) and edge(MAIN, 3.5)(p), weights=[3, 2], inset=1.2)
scatter(MAIN, ["slabs_A", "slabs_B", "slabs_C"], 9, 1.8, lambda p: (p - RUNE).length > 4.5, (0.9, 1.1))
scatter(MAIN, ["arrows"], 7, 0.7, edge(MAIN, 4.0), (0.9, 1.1), inset=1.0)
scatter(MAIN, ["rock_small"], 10, 0.6, off_path, (0.7, 1.3))
scatter(ENTRY, ["bush", "leafy_plant"], 5, 0.9, edge(ENTRY, 2.0), inset=0.9)
scatter(ENTRY, ["slabs_C", "slabs_B"], 2, 1.5, lambda p: (p - SPAWN).length > 3.0)
scatter(TERRACE, ["flowers_white"], 14, 0.4, scale=(0.9, 1.4), inset=0.6)
scatter(LEAF_I, ["flowers_white", "grass_tuft"], 16, 0.4, scale=(0.9, 1.4), inset=0.6)
scatter(BASIN_I, ["flowers_white", "grass_tuft"], 10, 0.4, scale=(0.9, 1.4), inset=0.6)
scatter(MAIN, ["flowers_white"], 120, 0.42, lambda p: poly_dist(p, PATH) > 1.2 and (p - RUNE).length > 3.7 and bridge_dist(p) > 2.0, (0.9, 1.6))
scatter(MAIN, ["grass_tuft"], 140, 0.32, lambda p: poly_dist(p, PATH) > 1.1 and bridge_dist(p) > 2.0, (0.8, 1.4))
scatter(ENTRY, ["flowers_white", "grass_tuft"], 26, 0.4, lambda p: (p - SPAWN).length > 2.8 and bridge_dist(p) > 2.0, (0.9, 1.4))


# ================================================================ BOUNDS (невидимые стены)
def bounds():
    """Стены по краю проходимых островов и вдоль моста: персонаж не может упасть в облака.
    Края островов режем на кусочки по 0.3 м и выбрасываем те, что попадают в проход на мост."""
    mb = MB()
    zb, zt, th = -4.0, 10.0, 0.35
    gap = 1.55  # полуширина прохода на мост

    def wall(a, b):
        d = b - a
        L = d.length
        if L < 1e-3:
            return
        c = (a + b) / 2
        mb.add(box((L + 0.05, th, zt - zb), (c.x, c.y, (zt + zb) / 2), (0, 0, math.atan2(d.y, d.x))), lambda *_: (1, 0, 1))

    for isl in (ENTRY, MAIN):
        pts = isl.outline(0.85, 220)
        pts.append(pts[0])
        run = []
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            pieces = max(1, int((b - a).length / 0.3))
            for k in range(pieces):
                p0, p1 = a.lerp(b, k / pieces), a.lerp(b, (k + 1) / pieces)
                m = (p0 + p1) / 2
                in_gap = abs(m.x - BR_X) < gap and BR_Y0 - 3 < m.y < BR_Y1 + 3
                if in_gap:
                    for j in range(len(run) - 1):
                        wall(run[j], run[j + 1])
                    run = []
                else:
                    if not run:
                        run = [p0]
                    run.append(p1)
        if len(run) > 1:
            for j in range(len(run) - 1):
                wall(run[j], run[j + 1])
    for sx in (-1, 1):
        # вдоль моста: от линии стен входного острова до линии стен главного (+0.15 м перекрытия)
        x = BR_X + sx * (gap - 0.05)
        y_lo = edge_y(ENTRY, x, 0.02) - 0.85 - 0.15
        y_hi = edge_y(MAIN, x, -0.02) + 0.85 + 0.15
        wall(Vector((x, y_lo)), Vector((x, y_hi)))
    ob = mb.build("DungeonBounds-colonly", COL_COLL)
    return ob


bounds()


# ================================================================ MARKERS
def marker(name, x, y, dz=0.0, kind="ARROWS"):
    e = bpy.data.objects.new(name, None)
    e.location = (x, y, ground(x, y) + dz)
    e.empty_display_type = kind
    COL_MARK.objects.link(e)
    return e


marker("PlayerSpawn", SPAWN.x, SPAWN.y)
_wall_top = max(edge_y(MAIN, BR_X + sx * 1.5, -0.02) for sx in (-1, 1)) + 0.85
marker("BridgeTop", BR_X, _wall_top + 0.3, 0.0, "CUBE")          # здесь встаёт барьер на время боя
marker("WaveTrigger", BR_X, _wall_top + 2.0, 0.0, "CUBE")        # дальше — начинается бой
mx = Matrix.Rotation(GATE_ROT, 3, "Z") @ Vector((0, -0.2, 0))
marker("ExitGate_Trigger", GATE.x + mx.x, GATE.y + mx.y, 1.0, "CUBE")
marker("ArenaCenter", RUNE.x, RUNE.y, 0.0, "SPHERE")
spawns = [(-6.0, 1.5), (9.0, 2.0), (2.0, 10.0), (-3.5, 11.0), (10.5, 9.0), (-8.5, 7.5), (5.5, -5.5), (-5.5, -6.0)]
for i, (x, y) in enumerate(spawns):
    marker(f"EnemySpawn_{i}", x, y)
for i, (x, y) in enumerate([(-6.0, 4.0), (6.0, 6.0), (0.5, -6.5), (-21.0, 17.0)]):
    marker(f"LightShaft_{i}", x, y)

print("placed:", {k: v for k, v in sorted(COUNT.items())})

# ================================================================ EXPORT
GLTF = dict(export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
            export_lights=False, export_cameras=False, export_extras=True)


def export(path, objs):
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    try:
        bpy.ops.export_scene.gltf(filepath=path, export_vertex_color="MATERIAL", **GLTF)
    except TypeError:
        bpy.ops.export_scene.gltf(filepath=path, **GLTF)


for o in COL_MOD.objects:
    o.location = (300, 0, 0)
    o.hide_set(True); o.hide_render = True
zone_objs = [o for o in COL_ZONE.all_objects]
for o in zone_objs:
    o.hide_set(False)
export(os.path.join(OUT, "Godot", "dungeon.glb"), zone_objs)
for o in COL_COLL.objects:
    o.hide_set(True); o.hide_render = True
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Dungeon.blend"))
print("DONE", OUT)
