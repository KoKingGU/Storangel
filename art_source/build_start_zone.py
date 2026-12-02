"""
Storangel — стартовая локация «Поляна Первого Света».
Процедурная сборка в Blender (bpy 4.2+/5.x). Запуск:
    blender -b -P build_start_zone.py -- <out_dir> [--no-render]
или как модуль bpy:
    python build_start_zone.py <out_dir> [--no-render]
1 единица = 1 метр. Z вверх в Blender, экспорт в glTF переводит в Y-up (Godot).
"""
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, Euler, noise
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("start_zone_out")
DO_RENDER = "--no-render" not in argv
os.makedirs(os.path.join(OUT, "modules"), exist_ok=True)
os.makedirs(os.path.join(OUT, "previews"), exist_ok=True)

rng = random.Random(1337)

# ---------------------------------------------------------------- colors
# ---------------------------------------------------------------- palette (design system)
# Все цвета задаются РОЛЯМИ. Новая локация = новый JSON с теми же ключами,
# формы/пропорции/детализация не меняются -> визуально цельная игра.
PALETTE = {
    # листва (3 тона: тень / основной / свет)
    "leaf_dark": "#1d4d22", "leaf_light": "#9ccf3a",
    "sunleaf_dark": "#4f7f1a", "sunleaf_light": "#dce860",
    "cypress_dark": "#173f26", "cypress_light": "#5f9e34",
    "blossom_dark": "#c25a82", "blossom_light": "#ffbfd0",
    "bush_dark": "#22571f", "bush_light": "#8fca38",
    "bark_dark": "#4d3a2c", "bark_light": "#86684a", "wood_cut": "#e2c48e",
    "wood": "#a8875a", "wood_dark": "#5c4430",
    # земля
    "grass_0": "#3b8429", "grass_1": "#5fae31", "grass_2": "#97cf3a", "grass_3": "#d2e45a",
    "dirt_0": "#b89c62", "dirt_1": "#a38751", "dirt_2": "#c4a96e",
    "bank": "#4f8f2c", "riverbed": "#4f5bb0",
    "cliff_0": "#8a6c4a", "cliff_1": "#76593d", "cliff_2": "#9e7d55", "cliff_3": "#654c35",
    "moss": "#7cbd36", "stem": "#3f8f35",
    # камень / руины
    "rock_dark": "#7b8774", "rock_light": "#d2d8c0",
    "marble_dark": "#bfb28a", "marble_mid": "#dccfa6", "marble_light": "#f6efd4",
    "tile_0": "#cdbf94", "tile_1": "#b8aa7e", "tile_2": "#d9cca2", "tile_3": "#a99b70", "tile_edge": "#8a7f5c",
    "ivy_dark": "#2e6a28", "ivy_light": "#9fd040",
    # вода
    "water_0": "#4a55d0", "water_1": "#8794ff", "foam": "#eef1ff", "abyss": "#2c2f78",
    # акценты
    "accent_pink": "#ff7d9a", "flower_a": "#ff8fab", "flower_b": "#ffe1ea", "flower_c": "#ff5d8f",
    "flower_d": "#b9a0ff", "flower_e": "#ffd166",
    "crystal": "#7ff6ff", "portal_glow": "#c9a3ff",
    # свет сцены (для превью)
    "sun": "#ffe3a3", "sky": "#cfe6a8",
}
_pal = next((a for a in argv if a.endswith(".json")), None)
if _pal:
    import json
    PALETTE.update(json.load(open(_pal)))

import json as _json
_json.dump(PALETTE, open(os.path.join(OUT, "palette_used.json"), "w"), indent=1)

def lin(h):
    h = PALETTE.get(h, h)
    h = h.lstrip("#")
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
        c = mix(c0, c1, t)
        c = mul(c, 1 + top * max(0.0, n.z) - 0.08 * max(0.0, -n.z))
        return jit(c, amt)
    return f

def solid(h, amt=0.05):
    c = lin(h)
    def f(cen, n):
        return jit(mul(c, 1 + 0.10 * max(0.0, n.z) - 0.1 * max(0.0, -n.z)), amt)
    return f

# ---------------------------------------------------------------- materials
MATS = {}

def make_mat(name, base="#ffffff", vc=True, emit=None, strength=0.0, alpha=1.0, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = alpha >= 1
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in p.inputs:
        p.inputs["Specular IOR Level"].default_value = 0.25
    if vc:
        a = nt.nodes.new("ShaderNodeVertexColor")
        a.layer_name = "Col"
        nt.links.new(a.outputs["Color"], p.inputs["Base Color"])
    else:
        p.inputs["Base Color"].default_value = (*lin(base), 1)
    if emit:
        p.inputs["Emission Color"].default_value = (*lin(emit), 1)
        p.inputs["Emission Strength"].default_value = strength
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            m.blend_method = "BLEND"
    MATS[name] = m
    return m

# ---------------------------------------------------------------- mesh builder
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

    def build(self, name, coll=None):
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
        (coll or bpy.context.scene.collection).objects.link(ob)
        return ob

def bm_new():
    return bmesh.new()

def box(size, loc=(0, 0, 0), rot=(0, 0, 0)):
    bm = bm_new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=M(loc, rot, size))
    return bm

def cyl(r1, r2, h, segs=8, loc=(0, 0, 0), rot=(0, 0, 0), base=True):
    """Cylinder/cone; if base=True loc is the bottom center (in local up axis)."""
    bm = bm_new()
    off = Matrix.Translation((0, 0, h / 2)) if base else Matrix()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r1, radius2=r2, depth=h, matrix=M(loc, rot) @ off)
    return bm

def ico(r, loc=(0, 0, 0), scale=(1, 1, 1), sub=1, jitter=0.0, rot=(0, 0, 0)):
    bm = bm_new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0, matrix=Matrix())
    for v in bm.verts:
        v.co *= 1 + rng.uniform(-jitter, jitter)
    bmesh.ops.transform(bm, matrix=M(loc, rot, (r * scale[0], r * scale[1], r * scale[2])), verts=bm.verts)
    return bm

def from_poly(verts, faces):
    bm = bm_new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

# ---------------------------------------------------------------- collections
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
scene = bpy.context.scene
COL_MOD = bpy.data.collections.new("Modules"); scene.collection.children.link(COL_MOD)
COL_ZONE = bpy.data.collections.new("StartZone"); scene.collection.children.link(COL_ZONE)

make_mat("M_Stylized", rough=0.92)
make_mat("M_Glow_Crystal", emit="#5ff3ff", strength=6.0, rough=0.2)
make_mat("M_Glow_Warm", emit="#ffc65a", strength=4.0, rough=0.5)
make_mat("M_Glow_Fire", emit="#ff7a1a", strength=10.0, rough=0.5)
make_mat("M_Glow_Portal", emit="#b46bff", strength=5.0, rough=0.3)
make_mat("M_Water", alpha=0.92, rough=0.45)
make_mat("M_Sea", vc=False, base="abyss", alpha=0.95, rough=0.6)

MODULES = {}

def module(name):
    def deco(fn):
        def wrap():
            mb = MB()
            fn(mb)
            ob = mb.build(name, COL_MOD)
            ob["storangel_module"] = True
            MODULES[name] = ob
            return ob
        wrap.__name__ = name
        return wrap
    return deco

# ================================================================ MODULES
BARK = ("bark_dark", "bark_light")

def trunk(mb, h=2.4, r=0.34, segs=7, lean=(0, 0)):
    bm = cyl(r, r * 0.62, h, segs, rot=(lean[0], lean[1], 0))
    for v in bm.verts:
        if v.co.z < 0.05:
            v.co.x *= 1.25; v.co.y *= 1.25
    mb.add(bm, grad(*BARK, 0, h))
    # roots
    for i in range(3):
        a = i * 2.1 + rng.uniform(0, 0.5)
        mb.add(box((0.7, 0.22, 0.25), (math.cos(a) * 0.38, math.sin(a) * 0.38, 0.08), (0, 0.25, a)), solid(BARK[0]))

def canopy(mb, blobs, c0, c1, z0, z1):
    for (x, y, z, r, sz) in blobs:
        mb.add(ico(r, (x, y, z), (1, 1, sz), 1, 0.13, (0, 0, rng.uniform(0, 6))), grad(c0, c1, z0, z1 + 0.6, 0.07, 0.25))

@module("tree_oak_A")
def tree_oak_A(mb):
    trunk(mb, 2.6)
    canopy(mb, [(0, 0, 3.6, 1.9, 0.85), (0.9, 0.5, 3.1, 1.3, 0.8), (-0.8, -0.4, 3.0, 1.35, 0.8), (0.1, -0.2, 4.6, 1.2, 0.8)],
           "leaf_dark", "leaf_light", 2.0, 5.6)

@module("tree_oak_B")
def tree_oak_B(mb):
    trunk(mb, 3.0, 0.38, lean=(0.08, -0.05))
    canopy(mb, [(0.2, 0, 4.0, 2.2, 0.8), (-1.2, 0.6, 3.6, 1.4, 0.75), (1.2, -0.7, 3.5, 1.3, 0.8), (0.3, 1.1, 3.4, 1.2, 0.8)],
           "leaf_dark", "leaf_light", 2.4, 5.9)

@module("tree_golden")
def tree_golden(mb):
    trunk(mb, 2.8, 0.34)
    canopy(mb, [(0, 0, 3.9, 1.9, 0.9), (0.9, -0.6, 3.3, 1.25, 0.8), (-0.9, 0.5, 3.4, 1.3, 0.8)],
           "sunleaf_dark", "sunleaf_light", 2.2, 5.6)

@module("tree_blossom")
def tree_blossom(mb):
    trunk(mb, 2.4, 0.3, lean=(-0.1, 0.06))
    canopy(mb, [(0, 0, 3.4, 1.7, 0.75), (1.0, 0.3, 3.0, 1.1, 0.8), (-0.8, -0.6, 3.1, 1.15, 0.8), (-0.2, 0.7, 3.9, 1.0, 0.8)],
           "blossom_dark", "blossom_light", 2.2, 4.8)

@module("tree_cypress")
def tree_cypress(mb):
    mb.add(cyl(0.22, 0.14, 1.0, 6), grad("bark_dark", "bark_light", 0, 1.0))
    # stacked elongated blobs -> tall flame-shaped silhouette
    for z, r, sz in [(1.6, 0.95, 1.5), (2.9, 0.85, 1.6), (4.1, 0.68, 1.6), (5.2, 0.48, 1.7), (6.0, 0.28, 1.8)]:
        mb.add(ico(r, (rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), z), (1, 1, sz), 1, 0.12, (0, 0, rng.uniform(0, 6))),
               grad("cypress_dark", "cypress_light", 0.8, 6.6, 0.06, 0.2))

def rock(mb, r, sc, seed, moss=True):
    rr = random.Random(seed)
    bm = ico(r, (0, 0, r * sc[2] * 0.55), sc, 1, 0.22, (rr.uniform(0, 1), rr.uniform(0, 1), rr.uniform(0, 6)))
    for v in bm.verts:
        v.co.z = max(v.co.z, 0.0)
    c0, c1, mc = lin("rock_dark"), lin("rock_light"), lin("moss")
    top = r * sc[2] * 1.1
    def f(cen, n):
        if moss and n.z > 0.72 and cen.z > top * 0.5:
            return jit(mc, 0.08)
        return jit(mix(c0, c1, cen.z / top) if top else c1, 0.07)
    mb.add(bm, f)

@module("rock_small")
def rock_small(mb): rock(mb, 0.55, (1.3, 1.0, 0.8), 1)

@module("rock_medium")
def rock_medium(mb): rock(mb, 1.0, (1.4, 1.1, 0.85), 2)

@module("rock_large")
def rock_large(mb):
    rock(mb, 1.8, (1.3, 1.0, 1.0), 3)
    rock(mb, 0.9, (1.2, 1.0, 0.9), 4)
    mb.v[-len(mb.v):]  # noop for clarity

@module("rock_pillar")
def rock_pillar(mb):
    bm = cyl(0.9, 0.55, 3.2, 6, rot=(0, 0, 0.3))
    for v in bm.verts:
        v.co.x += rng.uniform(-0.12, 0.12); v.co.y += rng.uniform(-0.12, 0.12)
    mb.add(bm, grad("rock_dark", "rock_light", 0, 3.2))
    rock(mb, 0.6, (1.2, 1.0, 0.7), 9)

@module("bush")
def bush(mb):
    for x, y, r in [(0, 0, 0.7), (0.55, 0.2, 0.5), (-0.5, -0.15, 0.55), (0.1, 0.45, 0.45)]:
        mb.add(ico(r, (x, y, r * 0.75), (1, 1, 0.85), 1, 0.12), grad("bush_dark", "bush_light", 0, 1.2, 0.07, 0.2))

@module("bush_berry")
def bush_berry(mb):
    for x, y, r in [(0, 0, 0.65), (0.5, -0.25, 0.48), (-0.45, 0.25, 0.5)]:
        mb.add(ico(r, (x, y, r * 0.75), (1, 1, 0.85), 1, 0.12), grad("bush_dark", "bush_light", 0, 1.1, 0.07, 0.2))
    for i in range(9):
        a = rng.uniform(0, 6.28); z = rng.uniform(0.4, 0.95)
        mb.add(ico(0.09, (math.cos(a) * 0.62, math.sin(a) * 0.55, z), sub=0), solid("accent_pink"))

def flowers(mb, palette):
    for i in range(7):
        a = rng.uniform(0, 6.28); d = rng.uniform(0, 0.45)
        x, y = math.cos(a) * d, math.sin(a) * d
        h = rng.uniform(0.25, 0.45)
        mb.add(box((0.035, 0.035, h), (x, y, h / 2)), solid("stem"))
        mb.add(ico(0.075, (x, y, h + 0.03), (1, 1, 0.6), 0), solid(rng.choice(palette), 0.04))
        mb.add(ico(0.03, (x, y, h + 0.07), sub=0), solid("#ffe066"))

@module("flowers_warm")
def flowers_warm(mb): flowers(mb, ["flower_a", "flower_b", "flower_c"])

@module("flowers_cool")
def flowers_cool(mb): flowers(mb, ["flower_d", "flower_e", "flower_b"])

@module("grass_tuft")
def grass_tuft(mb):
    for i in range(7):
        a = rng.uniform(0, 6.28); d = rng.uniform(0, 0.22)
        x, y = math.cos(a) * d, math.sin(a) * d
        h = rng.uniform(0.3, 0.55)
        tip = (x + math.cos(a) * 0.15, y + math.sin(a) * 0.15, h)
        w = 0.05
        b = [(x - w, y - w * 0.5, 0), (x + w, y - w * 0.5, 0), (x, y + w, 0)]
        mb.add(from_poly(b + [tip], [(0, 1, 3), (1, 2, 3), (2, 0, 3), (2, 1, 0)]),
               grad("grass_0", "grass_3", 0, 0.5, 0.05, 0))

@module("mushrooms")
def mushrooms(mb):
    for x, y, s in [(0, 0, 1.0), (0.3, 0.15, 0.7), (-0.2, 0.25, 0.55)]:
        mb.add(cyl(0.07 * s, 0.06 * s, 0.32 * s, 6, (x, y, 0)), solid("#f1e8d4"))
        bm = cyl(0.24 * s, 0.03 * s, 0.18 * s, 8, (x, y, 0.28 * s))
        mb.add(bm, solid("#d7372f"))
        for k in range(3):
            a = k * 2.1 + 0.4
            mb.add(ico(0.03 * s, (x + math.cos(a) * 0.13 * s, y + math.sin(a) * 0.13 * s, 0.37 * s), sub=0), solid("#ffffff"))

@module("stump")
def stump(mb):
    bm = cyl(0.45, 0.4, 0.55, 8)
    top = lin("wood_cut")
    g = grad(*BARK, 0, 0.55)
    mb.add(bm, lambda c, n: jit(top, 0.03) if n.z > 0.9 else g(c, n))
    mb.add(ico(0.18, (0.35, 0.2, 0.05), (1, 1, 0.5), 0), solid("moss"))

@module("log")
def log(mb):
    bm = cyl(0.3, 0.3, 2.2, 8, (-1.1, 0, 0.28), (0, math.pi / 2, 0), base=True)
    top = lin("wood_cut")
    g = solid("bark_dark")
    mb.add(bm, lambda c, n: jit(top, 0.03) if abs(n.x) > 0.9 else g(c, n))

@module("shrine_first_light")
def shrine(mb):
    st0, st1 = "marble_dark", "marble_light"
    mb.add(cyl(3.4, 3.3, 0.45, 8), grad(st0, st1, 0, 0.45))
    mb.add(cyl(2.6, 2.5, 0.35, 8, (0, 0, 0.45)), grad(st0, st1, 0.45, 0.8))
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 8
        mb.add(box((0.35, 0.18, 0.05), (math.cos(a) * 2.15, math.sin(a) * 2.15, 0.82), (0, 0, a + math.pi / 2)), solid("crystal", 0), "M_Glow_Crystal")
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        x, y = math.cos(a) * 2.0, math.sin(a) * 2.0
        mb.add(box((0.5, 0.5, 2.4), (x, y, 0.8 + 1.2), (0, 0, a)), grad("marble_dark", "marble_light", 0.8, 3.2))
        mb.add(box((0.7, 0.7, 0.22), (x, y, 3.3), (0, 0, a)), solid("marble_mid"))
        mb.add(box((0.2, 0.2, 0.5), (x, y, 3.65), (math.pi / 4, 0, a)), solid("crystal", 0), "M_Glow_Crystal")
    mb.add(cyl(0.7, 0.5, 0.9, 8, (0, 0, 0.8)), grad(st0, st1, 0.8, 1.7))
    # central crystal (floating)
    cr = from_poly([(0, 0, 2.0), (0.45, 0, 2.9), (0, 0.45, 2.9), (-0.45, 0, 2.9), (0, -0.45, 2.9), (0, 0, 4.4)],
                   [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (5, 2, 1), (5, 3, 2), (5, 4, 3), (5, 1, 4)])
    bmesh.ops.rotate(cr, verts=cr.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(0.4, 3, "Z"))
    mb.add(cr, solid("crystal", 0), "M_Glow_Crystal")
    for i in range(3):
        a = i * 2.094
        s = from_poly([(0, 0, -0.25), (0.12, 0, 0), (0, 0.12, 0), (-0.12, 0, 0), (0, -0.12, 0), (0, 0, 0.3)],
                      [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (5, 2, 1), (5, 3, 2), (5, 4, 3), (5, 1, 4)])
        bmesh.ops.transform(s, verts=s.verts, matrix=M((math.cos(a) * 1.0, math.sin(a) * 1.0, 2.6 + 0.3 * i), (0.3, 0.2, a)))
        mb.add(s, solid("crystal", 0), "M_Glow_Crystal")

@module("portal_gate")
def portal_gate(mb):
    s0, s1 = "marble_dark", "marble_light"
    mb.add(box((6.6, 2.0, 0.4), (0, 0, 0.2)), solid("marble_mid"))
    mb.add(box((5.2, 1.4, 0.3), (0, 0, 0.55)), solid("marble_mid"))
    for sx in (-1, 1):
        mb.add(box((1.0, 1.0, 4.2), (sx * 2.5, 0, 0.7 + 2.1)), grad(s0, s1, 0.7, 4.9))
        mb.add(box((1.3, 1.3, 0.3), (sx * 2.5, 0, 0.85)), solid("marble_mid"))
    R, cz = 2.5, 4.9
    n = 9
    for i in range(n):
        a0 = math.pi * i / n; a1 = math.pi * (i + 1) / n; am = (a0 + a1) / 2
        x, z = math.cos(am) * R, cz + math.sin(am) * R
        mb.add(box((1.0, 1.0, R * math.pi / n + 0.1), (x, 0, z), (0, -(am), 0)), grad(s0, s1, 4, 7.6))
    mb.add(box((0.7, 1.2, 0.9), (0, 0, cz + R + 0.1)), solid("portal_glow", 0), "M_Glow_Portal")
    # glowing membrane
    pts = [(-2.0, 0.7), (2.0, 0.7)] + [(math.cos(math.pi * k / 12) * 2.0, cz + math.sin(math.pi * k / 12) * 2.0) for k in range(0, 13)]
    ring = [(-2.0, 0.7), (2.0, 0.7)] + [(math.cos(math.pi * k / 12) * 2.0, cz + math.sin(math.pi * k / 12) * 2.0) for k in range(0, 13)]
    ring = [ring[1]] + ring[2:] + [ring[0]]
    verts = [(x, -0.06, z) for x, z in ring] + [(x, 0.06, z) for x, z in ring]
    k = len(ring)
    faces = [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    mb.add(from_poly(verts, faces), solid("portal_glow", 0), "M_Glow_Portal")


def ivy(mb, h0, h1, rad, turns=1.6, n=26, seed=0):
    rr = random.Random(seed)
    for i in range(n):
        t = i / (n - 1)
        a = t * turns * 6.283 + rr.uniform(-0.3, 0.3)
        z = h0 + (h1 - h0) * t
        x, y = math.cos(a) * rad, math.sin(a) * rad
        s = rr.uniform(0.16, 0.26)
        mb.add(ico(s, (x, y, z), (1.2, 0.45, 1.0), 0, 0.1, (0, 0, a + 1.57)), grad("ivy_dark", "ivy_light", h0, h1 + 1, 0.1, 0.25))

def column(mb, H, broken=False, seed=0):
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
        mb.add(cyl(0.45, 0.65, 0.35, 12, (0, 0, 0.6 + H)), solid("marble_light"))
        mb.add(box((1.4, 1.4, 0.28), (0, 0, 0.95 + H + 0.14)), solid("marble_mid"))
    ivy(mb, 0.4, 0.6 + H * (0.75 if broken else 0.92), 0.5, 1.7, int(10 + H * 5), seed)

@module("column_ivy")
def column_ivy(mb): column(mb, 4.2, False, 11)

@module("column_broken")
def column_broken(mb):
    column(mb, 2.2, True, 12)
    mb.add(cyl(0.45, 0.45, 1.1, 12, (1.3, 0.4, 0.45), (0, math.pi / 2, 0.4), base=False), grad("marble_dark", "marble_light", 0, 1))

@module("ruin_wall")
def ruin_wall(mb):
    rr = random.Random(5)
    for i in range(5):
        h = rr.uniform(0.6, 1.6) if i not in (0, 4) else rr.uniform(0.4, 0.9)
        mb.add(box((0.95, 0.7, h), (-2 + i, 0, h / 2), (0, 0, rr.uniform(-0.05, 0.05))), grad("marble_dark", "marble_light", 0, 1.6, 0.05))
    mb.add(box((1.8, 0.8, 0.25), (-0.5, 0, 1.6), (0, 0.06, 0)), solid("marble_mid"))
    ivy(mb, 0.2, 1.4, 0.45, 0.0, 6, 7)
    for k in range(8):
        mb.add(ico(rr.uniform(0.18, 0.3), (rr.uniform(-2.3, 2.3), rr.uniform(-0.45, 0.45), rr.uniform(0.3, 1.5)), (1, 0.5, 1), 0, 0.1),
               grad("ivy_dark", "ivy_light", 0, 2, 0.1))

@module("tree_canopy_big")
def tree_canopy_big(mb):
    trunk(mb, 4.2, 0.55, 8)
    for a in (0.3, 2.4, 4.4):
        mb.add(cyl(0.22, 0.12, 2.2, 6, (math.cos(a) * 0.3, math.sin(a) * 0.3, 3.0), (math.cos(a + 1.57) * 0.7, math.sin(a + 1.57) * 0.7, 0)),
               grad("bark_dark", "bark_light", 2, 5))
    canopy(mb, [(0, 0, 6.2, 3.0, 0.7), (2.2, 0.8, 5.4, 2.0, 0.7), (-2.0, -1.0, 5.5, 2.1, 0.7), (-0.8, 2.1, 5.6, 1.9, 0.7),
                (1.2, -2.0, 5.3, 1.8, 0.7), (0.3, 0.2, 7.4, 1.9, 0.7)], "leaf_dark", "leaf_light", 3.6, 8.6)

@module("bush_flower_pink")
def bush_flower_pink(mb):
    for x, y, r in [(0, 0, 0.7), (0.55, 0.25, 0.5), (-0.5, -0.2, 0.55)]:
        mb.add(ico(r, (x, y, r * 0.75), (1, 1, 0.85), 1, 0.12), grad("bush_dark", "bush_light", 0, 1.2, 0.07, 0.2))
    for i in range(16):
        a = rng.uniform(0, 6.28); z = rng.uniform(0.55, 1.05)
        mb.add(ico(0.11, (math.cos(a) * rng.uniform(0.45, 0.7), math.sin(a) * rng.uniform(0.4, 0.6), z), (1, 1, 0.6), 0),
               solid(rng.choice(["flower_a", "flower_b", "flower_c"]), 0.03))

BRIDGE_LEN = 9.0

@module("bridge")
def bridge(mb):
    L, n = BRIDGE_LEN, 15
    hz = lambda x: 0.9 * math.cos(math.pi * x / L) + 0.05
    for i in range(n):
        x = -L / 2 + L * (i + 0.5) / n
        mb.add(box((L / n - 0.05, 2.4, 0.16), (x, 0, hz(x)), (0, math.atan(0.9 * math.pi / L * math.sin(math.pi * x / L)), 0)),
               solid(rng.choice(["wood", "wood", "wood"]), 0.03))
    for sy in (-1, 1):
        for i in range(5):
            x = -L / 2 + 0.3 + (L - 0.6) * i / 4
            mb.add(box((0.18, 0.18, 1.1), (x, sy * 1.25, hz(x) + 0.45)), solid("wood_dark"))
        for i in range(8):
            x0 = -L / 2 + 0.3 + (L - 0.6) * i / 8; x1 = -L / 2 + 0.3 + (L - 0.6) * (i + 1) / 8
            xm = (x0 + x1) / 2
            mb.add(box((x1 - x0 + 0.05, 0.12, 0.12), (xm, sy * 1.25, hz(xm) + 0.95),
                       (0, math.atan((hz(x0) - hz(x1)) / (x1 - x0)), 0)), solid("wood_dark"))

@module("ruin_pillar")
def ruin_pillar(mb):
    mb.add(box((1.0, 1.0, 0.3), (0, 0, 0.15)), solid("marble_mid"))
    bm = box((0.7, 0.7, 2.2), (0, 0, 1.4))
    for v in bm.verts:
        if v.co.z > 2:
            v.co.z += rng.uniform(-0.6, 0.2)
    mb.add(bm, grad("marble_dark", "marble_light", 0.3, 2.6))
    mb.add(box((0.8, 0.5, 0.4), (0.9, 0.3, 0.2), (0.2, 0.1, 0.6)), solid("marble_mid"))

for fn in list(globals().values()):
    if callable(fn) and getattr(fn, "__name__", "") and fn.__qualname__.startswith("module.") and fn.__qualname__.endswith(".wrap"):
        fn()

# ================================================================ TERRAIN
SHRINE = Vector((0, -4))
PORTAL = Vector((0, 25.5))
PATHS = [
    [(0, -4), (1.0, 3), (-1.2, 10), (0.6, 17), (0, 23)],
    [(0, -4), (6, -2.5), (12, -0.6), (17, 0.6), (21, 0.9), (26, 0.2), (29, -3)],
    [(0, -4), (-6, -2.2), (-10.5, 0.3)],
    [(0, -4), (-3, -9), (-8, -12)],
]
RIVER = [(15, 40), (17.5, 26), (15.5, 15), (19.5, 4), (20.5, -4), (23.5, -14), (21, -24), (23, 40 * -1)]
HILLS = [(-21, 17, 3.2, 8.0), (-24, -19, 1.6, 6.0), (26, 20, 2.0, 6.0), (9, 22, 1.0, 5.0)]

def seg_dist(p, a, b):
    ab = b - a; t = max(0, min(1, (p - a).dot(ab) / max(1e-9, ab.length_squared)))
    return (p - (a + ab * t)).length, t

def poly_dist(p, poly):
    best = 1e9
    for i in range(len(poly) - 1):
        d, _ = seg_dist(p, Vector(poly[i]), Vector(poly[i + 1]))
        best = min(best, d)
    return best

def path_dist(p): return min(poly_dist(p, P) for P in PATHS)
def river_dist(p): return poly_dist(p, RIVER)

def smooth(e0, e1, x):
    t = max(0, min(1, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t)

def edge_radius(theta):
    c, s = abs(math.cos(theta)), abs(math.sin(theta))
    se = (c ** 3.2 + s ** 3.2) ** (-1 / 3.2)
    return se * (29.0 + 2.6 * noise.noise(Vector((math.cos(theta) * 1.7, math.sin(theta) * 1.7, 3.3)))
                 + 0.9 * noise.noise(Vector((math.cos(theta) * 5, math.sin(theta) * 5, 7.1))))

def inside(x, y, inset=0.0):
    return math.hypot(x, y) < edge_radius(math.atan2(y, x)) - inset

def height(x, y):
    p = Vector((x, y))
    h = 0.35 * noise.noise(Vector((x * 0.09, y * 0.09, 1.0))) + 0.12 * noise.noise(Vector((x * 0.3, y * 0.3, 5.0)))
    for hx, hy, hh, hr in HILLS:
        d = math.hypot(x - hx, y - hy)
        h += hh * math.exp(-(d / hr) ** 2 * 1.6)
    h *= smooth(6.5, 11.0, (p - SHRINE).length)
    h *= 0.35 + 0.65 * smooth(1.2, 4.0, path_dist(p))
    h *= smooth(3.0, 6.0, (p - PORTAL).length) * 0.8 + 0.2
    rd = river_dist(p)
    h = h * smooth(2.4, 5.0, rd) + (-1.0) * (1 - smooth(1.6, 3.2, rd))
    return h

def build_terrain():
    bm = bmesh.new()
    N, S = 72, 1.0
    half = N * S / 2
    grid = {}
    for i in range(N + 1):
        for j in range(N + 1):
            x = -half + i * S + rng.uniform(-0.3, 0.3)
            y = -half + j * S + rng.uniform(-0.3, 0.3)
            grid[i, j] = bm.verts.new((x, y, 0))
    for i in range(N):
        for j in range(N):
            vs = [grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]]
            if all(inside(v.co.x, v.co.y, 0.2) for v in vs):
                bm.faces.new(vs)
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    # remove single-connected spikes
    bnd = [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
    for v in bnd:
        th = math.atan2(v.co.y, v.co.x)
        r = edge_radius(th) - 0.2 + rng.uniform(-0.25, 0.25)
        v.co.x, v.co.y = math.cos(th) * r, math.sin(th) * r
    for v in bm.verts:
        v.co.z = height(v.co.x, v.co.y)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY")
    # cliffs
    edges = [e for e in bm.edges if e.is_boundary]
    rings = [(-0.9, 0.35), (-3.2, 0.9), (-6.0, 0.4), (-8.6, 1.2), (-12.0, 2.2)]
    prev_z = None
    for dz, out in rings:
        ret = bmesh.ops.extrude_edge_only(bm, edges=edges)
        nv = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
        edges = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMEdge) and g.is_boundary]
        for v in nv:
            d = Vector((v.co.x, v.co.y, 0)).normalized()
            o = out + 0.8 * noise.noise(Vector((v.co.x * 0.4, v.co.y * 0.4, dz)))
            v.co += d * o
            v.co.z = dz + rng.uniform(-0.35, 0.35) + (0 if dz < -1 else min(0, v.co.z))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ups = sum(f.normal.z for f in bm.faces if f.normal.z > -2)
    if ups < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm)

    G = [lin(h) for h in ("grass_0", "grass_1", "grass_2", "grass_3")]
    DIRT = [lin("dirt_0"), lin("dirt_1"), lin("dirt_2")]
    COB = [lin("tile_0"), lin("tile_1"), lin("tile_2"), lin("tile_3")]
    CLIFF = [lin("cliff_0"), lin("cliff_1"), lin("cliff_2"), lin("cliff_3")]
    SAND, BED = lin("bank"), lin("riverbed")

    def col(cen, n):
        p = Vector((cen.x, cen.y))
        if n.z < 0.55 and cen.z < -0.6:
            band = int(math.floor(cen.z * 1.1 + 0.6 * noise.noise(Vector((cen.x * 0.2, cen.y * 0.2, 2)))))
            c = CLIFF[band % 4]
            return jit(mul(c, 0.62 + 0.38 * smooth(-12, -0.5, cen.z)), 0.05)
        ds = (p - SHRINE).length
        if ds < 6.6:
            return jit(rng.choice(COB), 0.03)
        if ds < 7.3:
            return jit(lin("tile_edge"), 0.04)
        rd = river_dist(p)
        if rd < 2.3 and cen.z < -0.35:
            return jit(BED, 0.05)
        if rd < 3.3:
            return jit(SAND, 0.05)
        pd = path_dist(p)
        if (p - PORTAL).length < 4.0 and cen.y < PORTAL.y + 1:
            pd = min(pd, 0.0)
        if pd < 1.35 or (pd < 1.9 and rng.random() < 0.5):
            return jit(rng.choice(DIRT), 0.04)
        t = 0.5 + 0.6 * noise.noise(Vector((cen.x * 0.07, cen.y * 0.07, 9))) + 0.12 * cen.z
        t = max(0, min(0.999, t)) * 3
        i = int(t)
        c = mix(G[i], G[min(3, i + 1)], t - i)
        if n.z < 0.8:
            c = mul(c, 0.85)
        return jit(c, 0.05)

    mb = MB()
    mb.add(bm, col)
    return mb.build("Terrain-col", COL_ZONE), bvh

terrain, BVH = build_terrain()

def ground(x, y):
    hit = BVH.ray_cast(Vector((x, y, 60)), Vector((0, 0, -1)))
    return hit[0].z if hit[0] else 0.0

# ---------------------------------------------------------------- water
def build_river():
    pts = []
    for i in range(len(RIVER) - 1):
        a, b = Vector(RIVER[i]), Vector(RIVER[i + 1])
        n = max(1, int((b - a).length / 1.0))
        for k in range(n):
            pts.append(a.lerp(b, k / n))
    pts.append(Vector(RIVER[-1]))
    # trim to plateau + one waterfall point at each end
    ins = [inside(p.x, p.y, 0.6) for p in pts]
    first = ins.index(True); last = len(ins) - 1 - ins[::-1].index(True)
    core = pts[first:last + 1]
    d0 = (core[0] - core[1]).normalized(); d1 = (core[-1] - core[-2]).normalized()
    seq = [(core[0] + d0 * 2.4, -9.6, True), (core[0] + d0 * 1.2, -0.5, True)] + [(p, -0.5, False) for p in core] + \
          [(core[-1] + d1 * 1.2, -0.5, True), (core[-1] + d1 * 2.4, -9.6, True)]
    verts, faces, cols = [], [], []
    W = 2.3
    for i, (p, z, fall) in enumerate(seq):
        j = min(i + 1, len(seq) - 1); k = max(i - 1, 0)
        t = (seq[j][0] - seq[k][0]).normalized()
        nrm = Vector((-t.y, t.x))
        for s in (-1, 1):
            q = p + nrm * W * s
            verts.append((q.x, q.y, z))
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for i in range(len(seq) - 1):
        bm.faces.new([vs[2 * i], vs[2 * i + 1], vs[2 * i + 3], vs[2 * i + 2]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < -0.01:
            f.normal_flip()
    w0, w1, foam = lin("water_0"), lin("water_1"), lin("foam")
    def c(cen, n):
        if n.z < 0.6:
            return jit(foam, 0.03)
        return jit(mix(w0, w1, 0.5 + 0.5 * noise.noise(Vector((cen.x * 0.3, cen.y * 0.3, 4)))), 0.03)
    MB().add(bm, c, "M_Water").build("River", COL_ZONE)

build_river()
sea = bpy.data.meshes.new("Sea")
sea.from_pydata([(-160, -160, -9.6), (160, -160, -9.6), (160, 160, -9.6), (-160, 160, -9.6)], [], [(0, 1, 2, 3)])
sea.materials.append(MATS["M_Sea"])
seao = bpy.data.objects.new("Sea", sea); COL_ZONE.objects.link(seao)

# ---------------------------------------------------------------- placement
OCC = []  # (x, y, r)
COUNT = {}

def free(x, y, r):
    return all(math.hypot(x - ox, y - oy) > r + orr for ox, oy, orr in OCC)

COL_COLL = bpy.data.collections.new("Colliders"); COL_ZONE.children.link(COL_COLL)
COL_DECOR = bpy.data.collections.new("Decor"); COL_ZONE.children.link(COL_DECOR)
DECOR = {"grass_tuft", "flowers_warm", "flowers_cool", "mushrooms"}

def collider(name, dims, loc, rot_z=0.0):
    bm = box(dims, (0, 0, dims[2] / 2))
    me = bpy.data.meshes.new(name + "_col")
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name + "-convcolonly", me)
    o.location = loc; o.rotation_euler = (0, 0, rot_z)
    COL_COLL.objects.link(o)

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

# hero pieces
place("shrine_first_light", SHRINE.x, SHRINE.y, 0.0, 1.0, 3.6, 0.15, (5.0, 5.0, 1.0))
place("portal_gate", PORTAL.x, PORTAL.y, 0.0, 1.0, 3.6, 0.1, None)
collider("portal_L", (1.2, 1.2, 5), (-2.5, PORTAL.y, ground(-2.5, PORTAL.y)))
collider("portal_R", (1.2, 1.2, 5), (2.5, PORTAL.y, ground(2.5, PORTAL.y)))
# bridge across river where path 2 crosses
best = None
for i in range(len(RIVER) - 1):
    a, b = Vector(RIVER[i]), Vector(RIVER[i + 1])
    for k in range(40):
        p = a.lerp(b, k / 40)
        d = poly_dist(p, [PATHS[1][3], PATHS[1][4], PATHS[1][5]])
        if best is None or d < best[0]:
            best = (d, p)
bp = best[1]
pa, pb = Vector(PATHS[1][3]), Vector(PATHS[1][5])
bang = math.atan2(pb.y - pa.y, pb.x - pa.x)
place("bridge", bp.x, bp.y, bang, 1.0, 4.5, 0.0, None, z=-0.05)

# east glade beyond the bridge
place("log", 25.0, -8.5, 0.6, 1.0, 1.0, 0.05)
place("stump", 24.6, -4.6, 0, 1.0, 0.6, 0.02)
place("tree_canopy_big", 27.5, -12.0, 0.4, 1.0, 3.0, 0.1, (1.1, 1.1, 4))

# ring of ivy columns around the shrine plaza (gaps where paths leave)
for ang in range(0, 360, 30):
    a = math.radians(ang + 15)
    x, y = SHRINE.x + math.cos(a) * 8.6, SHRINE.y + math.sin(a) * 8.6
    if path_dist(Vector((x, y))) < 2.2:
        continue
    m = "column_ivy" if ang % 60 == 0 else "column_broken"
    place(m, x, y, a, 1.0, 1.0, 0.05, (1.2, 1.2, 4))

# colonnade along the river banks (both sides)
k = 0
for i in range(len(RIVER) - 1):
    A, B = Vector(RIVER[i]), Vector(RIVER[i + 1])
    L = (B - A).length; d = (B - A).normalized(); nrm = Vector((-d.y, d.x))
    t = 4.0
    while t < L:
        for side in (-1, 1):
            q = A + d * t + nrm * side * 3.9
            if inside(q.x, q.y, 3) and path_dist(q) > 3.0 and free(q.x, q.y, 1.0):
                place("column_ivy" if (k % 3) else "column_broken", q.x, q.y, rng.uniform(0, 6), 1.0, 1.0, 0.05, (1.2, 1.2, 4))
                k += 1
        t += 9.0

# old terrace at the end of the west path
for (x, y, rz, m) in [(-13.5, 2.5, 1.2, "ruin_wall"), (-14.2, -2.2, 1.9, "ruin_wall"), (-11.8, 4.6, 0, "column_broken"),
                      (-12.2, -3.8, 0, "column_ivy"), (-16.5, 0.4, 0, "tree_canopy_big")]:
    place(m, x, y, rz, 1.0, 1.4 if m != "tree_canopy_big" else 3.0, 0.08, (4.8, 0.8, 1.6) if m == "ruin_wall" else (1.2, 1.2, 4))

# south-west glade
place("tree_canopy_big", -11.0, -15.5, 1.0, 1.1, 3.0, 0.1, (1.2, 1.2, 4))
place("bush_flower_pink", -6.5, -14.0, None, 1.0, 0.9, 0.05)
place("bush_flower_pink", -9.5, -10.0, None, 0.9, 0.9, 0.05)

# ruins near the portal
for (x, y, m) in [(-6.5, 27.0, "column_broken"), (6.8, 26.5, "column_ivy"), (-8.5, 22.0, "ruin_pillar"), (8.0, 21.0, "column_broken")]:
    place(m, x, y, None, 1.0, 1.0, 0.05, (1.2, 1.2, 3))
place("ruin_wall", -5.6, 20.2, 0.5, 1.0, 2.0, 0.05, (4.8, 0.8, 1.6))
place("bush_flower_pink", 4.2, 21.0, None, 1.0, 0.9, 0.05)
place("bush_flower_pink", -3.8, 18.5, None, 0.9, 0.9, 0.05)

# ---------------------------------------------------------------- scatter
def scatter(mods, count, rmin, cond, scale=(0.8, 1.2), col=None, tries=6000, weights=None):
    n = 0
    for _ in range(tries):
        if n >= count:
            break
        x, y = rng.uniform(-33, 33), rng.uniform(-33, 33)
        if not inside(x, y, 1.6):
            continue
        p = Vector((x, y))
        if not cond(p):
            continue
        s = rng.uniform(*scale)
        if not free(x, y, rmin * s):
            continue
        m = rng.choices(mods, weights=weights)[0] if weights else rng.choice(mods)
        place(m, x, y, None, s, rmin, 0.12, col)
        n += 1
    return n

def clear_of_paths(p, pr=2.6, rr=3.4):
    return path_dist(p) > pr and river_dist(p) > rr and (p - SHRINE).length > 9.5 and (p - PORTAL).length > 6

edge_w = lambda p: rng.random() < smooth(13, 26, p.length) * 0.9 + 0.1 * smooth(8, 12, p.length)
scatter(["tree_canopy_big"], 16, 3.0, lambda p: clear_of_paths(p, 4.0, 4.5) and p.length > 20, (0.9, 1.15), (1.1, 1.1, 4))
scatter(["tree_oak_A", "tree_oak_B", "tree_cypress", "tree_golden", "tree_blossom"], 130, 1.5,
        lambda p: clear_of_paths(p, 3.0) and edge_w(p), (0.85, 1.25), (0.7, 0.7, 2.5), weights=[5, 5, 5, 2, 1])
scatter(["tree_cypress"], 14, 1.0, lambda p: clear_of_paths(p, 2.8, 3.8) and 10 < p.length < 22, (0.9, 1.2), (0.6, 0.6, 2.5))
scatter(["rock_large", "rock_pillar"], 4, 1.8, lambda p: clear_of_paths(p, 3) and p.length > 18, (0.8, 1.1), (2.2, 2.2, 2.0))
scatter(["rock_medium", "rock_small"], 22, 0.9, lambda p: clear_of_paths(p, 1.8, 2.6), (0.7, 1.3), None)
scatter(["bush", "bush_berry", "bush_flower_pink"], 110, 0.8, lambda p: clear_of_paths(p, 2.0, 3.0), (0.7, 1.3), weights=[6, 2, 2])
scatter(["stump", "log", "mushrooms"], 22, 0.6, lambda p: clear_of_paths(p, 2.0) and p.length > 16, (0.8, 1.2))
OCC_FREEZE = len(OCC)
scatter(["flowers_warm", "flowers_cool"], 90, 0.45, lambda p: path_dist(p) > 1.6 and river_dist(p) > 2.8 and (p - SHRINE).length > 7.4, (0.8, 1.3))
scatter(["grass_tuft"], 220, 0.35, lambda p: path_dist(p) > 1.4 and river_dist(p) > 2.6 and (p - SHRINE).length > 7.4, (0.8, 1.5))
# river-side reeds/rocks
for i in range(14):
    t = rng.uniform(0, 1)
    k = rng.randrange(len(RIVER) - 1)
    p = Vector(RIVER[k]).lerp(Vector(RIVER[k + 1]), t)
    off = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized() * rng.uniform(2.6, 3.3)
    q = p + off
    if inside(q.x, q.y, 2) and free(q.x, q.y, 0.5):
        place(rng.choice(["rock_small", "grass_tuft"]), q.x, q.y, None, rng.uniform(0.7, 1.2), 0.5, 0.15)

# spawn marker (empty) for gameplay
sp = bpy.data.objects.new("PlayerSpawn", None)
sp.location = (SHRINE.x, SHRINE.y - 5.0, ground(SHRINE.x, SHRINE.y - 5.0))
sp.empty_display_type = "ARROWS"
COL_ZONE.objects.link(sp)
ex = bpy.data.objects.new("RunPortal_Trigger", None)
ex.location = (PORTAL.x, PORTAL.y, ground(PORTAL.x, PORTAL.y) + 1.0)
ex.empty_display_type = "CUBE"
COL_ZONE.objects.link(ex)

print("placed:", {k: v for k, v in sorted(COUNT.items())})

# ================================================================ EXPORT
def select_only(objs):
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        if o is not None:
            o.select_set(False)
    for o in objs:
        o.select_set(True)

GLTF = dict(export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
            export_lights=False, export_cameras=False, export_extras=True)

def export(path, objs):
    select_only(objs)
    try:
        bpy.ops.export_scene.gltf(filepath=path, export_vertex_color="MATERIAL", **GLTF)
    except TypeError:
        bpy.ops.export_scene.gltf(filepath=path, **GLTF)

# lay modules out on a grid (away from the zone) for preview / library
mods = sorted(MODULES.values(), key=lambda o: o.name)
cols_n = 7
for i, o in enumerate(mods):
    o.location = (200 + (i % cols_n) * 10.0, (i // cols_n) * -10.0, 0)

for o in mods:
    loc = o.location.copy(); o.location = (0, 0, 0)
    export(os.path.join(OUT, "modules", o.name + ".glb"), [o])
    o.location = loc

lib_objs = []
for o in mods:
    c = o.copy(); c.location = (o.location.x - 200, o.location.y, 0)
    COL_MOD.objects.link(c); lib_objs.append(c)
export(os.path.join(OUT, "modules_library.glb"), lib_objs)
for c in lib_objs:
    bpy.data.objects.remove(c, do_unlink=True)

zone_objs = [o for o in COL_ZONE.all_objects]
export(os.path.join(OUT, "start_zone.glb"), zone_objs)

# ================================================================ RENDER
world = bpy.data.worlds.new("Sky"); scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (*lin("sky"), 1)
bg.inputs["Strength"].default_value = 0.75

sun_d = bpy.data.lights.new("Sun", "SUN"); sun_d.energy = 3.3; sun_d.color = lin("sun"); sun_d.angle = math.radians(3)
sun = bpy.data.objects.new("Sun", sun_d); scene.collection.objects.link(sun)
sun.rotation_euler = (math.radians(42), 0, math.radians(-35))

for name, strength, col in [("M_Glow_Warm", 0, None)]:
    pass

cam_d = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cam_d); scene.collection.objects.link(cam)
scene.camera = cam
r = scene.render
r.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = int(os.environ.get("SZ_SAMPLES", "48"))
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
r.resolution_x, r.resolution_y = 1600, 1000
r.film_transparent = False
try:
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
except Exception as e:
    print("view transform:", e)

# toon outlines for previews (in Godot: outline post-process shader from godot/)
try:
    r.use_freestyle = True
    r.line_thickness_mode = "ABSOLUTE"
    r.line_thickness = 1.2
    vl = bpy.context.view_layer
    vl.use_freestyle = True
    ls = vl.freestyle_settings.linesets[0] if vl.freestyle_settings.linesets else vl.freestyle_settings.linesets.new("Outline")
    ls.select_by_visibility = True
    ls.select_silhouette = True; ls.select_border = True; ls.select_crease = False
    ls.select_contour = True; ls.select_external_contour = True
    ls.linestyle.color = lin("#1d2b14")
    ls.select_by_collection = True; ls.collection = COL_DECOR; ls.collection_negation = "EXCLUSIVE"
    ls.linestyle.thickness = 1.4
    print("freestyle on")
except Exception as e:
    print("freestyle unavailable:", e)

def aim(cam, target, pitch_deg, yaw_deg, dist):
    pitch, yaw = math.radians(pitch_deg), math.radians(yaw_deg)
    d = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    cam.location = Vector(target) + d * dist
    cam.rotation_euler = (math.radians(90) - pitch, 0, yaw)

def render(name, target, pitch, yaw, ortho, res=(1600, 1000), persp_lens=None, dist=120):
    only = os.environ.get("SZ_ONLY")
    if only and not any(name.startswith(x) for x in only.split(",")):
        return
    k = float(os.environ.get("SZ_SCALE", "1"))
    res = (int(res[0] * k), int(res[1] * k))
    cam_d.type = "ORTHO" if persp_lens is None else "PERSP"
    if persp_lens is None:
        cam_d.ortho_scale = ortho
    else:
        cam_d.lens = persp_lens
    cam_d.clip_end = 1000
    aim(cam, target, pitch, yaw, dist)
    r.resolution_x, r.resolution_y = res
    r.filepath = os.path.join(OUT, "previews", name + ".png")
    bpy.ops.render.render(write_still=True)
    print("rendered", name)

# save .blend before rendering
for o in COL_COLL.objects:
    o.hide_render = True; o.hide_set(True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "start_zone.blend"))

if DO_RENDER:
    for o in mods:
        o.hide_render = True
    render("01_iso_overview", (0, 0, 0), 50, 45, 78)
    render("02_top_down", (0, 0, 0), 90 - 0.01, 0, 74, (1400, 1400))
    render("03_hades_angle_plaza", (0, 2, 0), 55, 0, 36)
    render("04_closeup_shrine", (0, -2, 1), 38, 25, 0, persp_lens=40, dist=26)
    for o in zone_objs:
        o.hide_render = True
    seao.hide_render = True
    for o in mods:
        o.hide_render = False
    rows = math.ceil(len(mods) / cols_n)
    render("05_modules_sheet", (200 + (cols_n - 1) * 5, -(rows - 1) * 5, 1.5), 45, 30, 78, (1800, 1100))
print("DONE", OUT)
