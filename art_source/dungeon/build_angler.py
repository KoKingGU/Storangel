"""
Storangel — враг «Глубинный удильщик» (оригинальный дизайн): сгорбленный рыбочеловек из подземных вод.
Тёмная сине-фиолетовая кожа, светлое брюхо в складках, светящиеся бирюзовые пятна на щеках и боках,
на лбу — усик с золотой светящейся приманкой перед мордой, пасть-капкан: нижняя челюсть выдвинута
вперёд, иглы зубов торчат наружу. Маленькие светящиеся глаза под тяжёлыми надбровьями, жабры, рваный
спинной плавник, ракушки на плече и спине. Длинные тонкие руки с перепончатыми когтистыми пальцами,
короткие кривые ноги с широкими перепончатыми ступнями, толстый хвост с раздвоенным плавником.

Тот же стиль, что у остальных врагов (build_enemies.py): фасетные формы, цвет в вершинах по ролям
палитры, свечение — отдельными материалами (глаза, пятна, приманка).

Риг (смотрит вдоль −Y, левая сторона — +X): Root, Hips, Spine, Chest, Neck, Head, Jaw, Lure1–2,
Tail1–2, Shoulder/UpperArm/LowerArm/Hand _L/_R, Thigh/Shin/Foot/Toe _L/_R.
Анимации (30 к/с), каждая — своя NLA-дорожка: Idle-loop, Move-loop (бег вразвалку), Attack (замах —
рывок с ударом обеими лапами и укусом, попадание на кадре 12 ≈ 0,37 с), Hit, Death (падает ничком).

Запуск в открытом Blender 5.x (пустая сцена — скрипт удаляет все объекты):
    exec(open(r"<папка>/build_angler.py", encoding="utf-8").read(), {"OUT_DIR": r"<папка>"})
Результат: <папка>/Godot/Angler.glb и <папка>/Enemies/Angler.blend.
"""
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, Euler, Quaternion

try:
    OUT = OUT_DIR  # noqa: F821
except NameError:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT = os.path.abspath(argv[0]) if argv else os.path.abspath("dungeon_out")
os.makedirs(os.path.join(OUT, "Godot"), exist_ok=True)
os.makedirs(os.path.join(OUT, "Enemies"), exist_ok=True)

rng = random.Random(2718)

PALETTE = {
    "skin_d": "#1f2347", "skin": "#363d74", "skin_l": "#5862a3",
    "belly_d": "#7d7ba3", "belly": "#a9a6c8", "belly_l": "#cfcbe3",
    "fin_d": "#1a1636", "fin": "#4a3a86", "fin_l": "#8b74c9",
    "claw": "#14121c", "teeth": "#eef4f0", "mouth": "#1c0a1a", "gum": "#7a2e52",
    "barn": "#aaa4b6", "barn_d": "#5f5a6e",
    "eye": "#d6fbff", "spot": "#5ef0e0", "lure": "#ffd27a",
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


def jit(c, amt=0.05):
    return mul(c, 1 + rng.uniform(-amt, amt))


def grad(c0, c1, z0, z1, amt=0.05, top=0.12):
    c0, c1 = lin(c0), lin(c1)
    return lambda cen, n: jit(mul(mix(c0, c1, (cen.z - z0) / max(1e-6, z1 - z0)), 1 + top * max(0.0, n.z) - 0.1 * max(0.0, -n.z)), amt)


def solid(h, amt=0.04):
    c = lin(h)
    return lambda cen, n: jit(mul(c, 1 + 0.1 * max(0.0, n.z) - 0.1 * max(0.0, -n.z)), amt)


def two_tone(back, front, y_split, soft=0.08):
    """Спина одного цвета, перед (−Y) — другого: кремовая грудь, живот, внутренняя сторона."""
    b, f = lin(back), lin(front)

    def fn(cen, n):
        t = (y_split - cen.y) / soft
        c = mix(b, f, 0.5 + 0.5 * max(-1.0, min(1.0, t)))
        return jit(mul(c, 1 + 0.1 * max(0.0, n.z) - 0.1 * max(0.0, -n.z)), 0.04)
    return fn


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


def M(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))


def box(size, loc=(0, 0, 0), rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=M(loc, rot, size))
    return bm


def ico(r, loc=(0, 0, 0), scale=(1, 1, 1), sub=1, jitter=0.0, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0, matrix=Matrix())
    for v in bm.verts:
        v.co *= 1 + rng.uniform(-jitter, jitter)
    bmesh.ops.transform(bm, matrix=M(loc, rot, (r * scale[0], r * scale[1], r * scale[2])), verts=bm.verts)
    return bm


def limb(a, b, r1, r2, segs=7):
    a, b = Vector(a), Vector(b)
    d = b - a
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=d.length,
                          matrix=Matrix.Translation(a) @ q.to_matrix().to_4x4() @ Matrix.Translation((0, 0, d.length / 2)))
    return bm


def spike(base, tip, r=0.05, segs=4, flat=1.0):
    """Конус-игла от base к tip (пучок шерсти, коготь, зуб). flat < 1 — приплюснутая игла."""
    base, tip = Vector(base), Vector(tip)
    d = tip - base
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=segs, radius1=r, radius2=0.0, depth=d.length,
                          matrix=Matrix.Translation(base) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((1.0, flat, 1.0, 1.0)) @ Matrix.Translation((0, 0, d.length / 2)))
    return bm


class EB:
    """Меш персонажа: цвет по граням + веса костей по вершинам (как в build_enemies.py)."""

    def __init__(self):
        self.v, self.f, self.c, self.m, self.w = [], [], [], [], []

    def add(self, bm, colfn, bone, mat="M_Stylized"):
        bm.verts.index_update(); bm.normal_update()
        off = len(self.v)
        for v in bm.verts:
            self.v.append(v.co.copy())
            self.w.append(bone(v.co) if callable(bone) else dict(bone) if isinstance(bone, dict) else {bone: 1.0})
        for fc in bm.faces:
            self.f.append([v.index + off for v in fc.verts])
            self.c.append(colfn(fc.calc_center_median(), fc.normal))
            self.m.append(mat)
        bm.free()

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
        groups = {}
        for i, wd in enumerate(self.w):
            for b, wt in wd.items():
                if wt <= 0:
                    continue
                if b not in groups:
                    groups[b] = ob.vertex_groups.new(name=b)
                groups[b].add([i], wt, "REPLACE")
        return ob



def sheet(pts, nrm=None, th=0.005):
    """Тонкая двусторонняя перепонка: веер треугольников от pts[0] (контур выпуклый)."""
    pts = [Vector(p) for p in pts]
    n = Vector(nrm) if nrm is not None else (pts[1] - pts[0]).cross(pts[2] - pts[0])
    n = n.normalized() if n.length > 1e-9 else Vector((1, 0, 0))
    bm = bmesh.new()
    a = [bm.verts.new(p + n * th) for p in pts]
    b = [bm.verts.new(p - n * th) for p in pts]
    for i in range(1, len(pts) - 1):
        bm.faces.new((a[0], a[i], a[i + 1]))
        bm.faces.new((b[0], b[i + 1], b[i]))
    return bm


def strip(bottom, top, nrm=None, th=0.005):
    """Двусторонняя лента-перепонка между двумя рядами точек (рваный плавник, перепонки пальцев)."""
    bottom = [Vector(p) for p in bottom]
    top = [Vector(p) for p in top]
    n = Vector(nrm) if nrm is not None else (bottom[-1] - bottom[0]).cross(top[0] - bottom[0])
    n = n.normalized() if n.length > 1e-9 else Vector((1, 0, 0))
    bm = bmesh.new()
    ab = [bm.verts.new(p + n * th) for p in bottom]
    at = [bm.verts.new(p + n * th) for p in top]
    bb = [bm.verts.new(p - n * th) for p in bottom]
    bt = [bm.verts.new(p - n * th) for p in top]
    for i in range(len(bottom) - 1):
        bm.faces.new((ab[i], ab[i + 1], at[i + 1], at[i]))
        bm.faces.new((bb[i], bt[i], bt[i + 1], bb[i + 1]))
    return bm


def surf(ell, d, push=0.0):
    """Точка на поверхности эллипсоида ell = (центр, полуоси, поворот) в направлении d + нормаль."""
    c, s, r = ell
    u = Vector(d).normalized()
    R = Euler(r).to_matrix()
    nrm = (R @ Vector((u.x / s[0], u.y / s[1], u.z / s[2]))).normalized()
    p = Vector(c) + R @ Vector((u.x * s[0], u.y * s[1], u.z * s[2]))
    return p + nrm * push, nrm


def ell_mesh(ell, sub=2, jitter=0.03):
    c, s, r = ell
    return ico(1.0, c, s, sub, jitter, r)


def topbot(top, bot, amt=0.04):
    """Сверху тёмный, снизу светлый (по нормали грани): брюхо, низ хвоста, подошвы."""
    t_, b_ = lin(top), lin(bot)
    return lambda cen, n: jit(mix(b_, t_, 0.5 + 0.6 * n.z), amt)


def radial(c0, c1, origin, dist):
    a, b, o = lin(c0), lin(c1), Vector(origin)
    return lambda cen, n: jit(mix(a, b, (cen - o).length / dist), 0.04)


# ---------------------------------------------------------------- scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene
scene.render.fps = 30
make_mat("M_Stylized")
make_mat("M_Glow_Eye", "#d6fbff", 5.0)
make_mat("M_Glow_Spot", "#5ef0e0", 4.0)
make_mat("M_Glow_Lure", "#ffd27a", 8.0)

# эллипсоиды тела: (центр, полуоси, поворот)
PELVIS = ((0, 0.08, 0.78), (0.3, 0.27, 0.22), (0, 0, 0))
BELLY = ((0, -0.04, 1.0), (0.36, 0.33, 0.3), (0.15, 0, 0))
CHEST = ((0, -0.14, 1.24), (0.42, 0.33, 0.24), (0.4, 0, 0))
HEAD = ((0, -0.42, 1.52), (0.32, 0.32, 0.22), (0, 0, 0))
LIP = ((0, -0.62, 1.42), (0.29, 0.17, 0.08), (0, 0, 0))
JAW = ((0, -0.56, 1.24), (0.31, 0.27, 0.085), (-0.18, 0, 0))


def torso_w(co):
    z = co.z
    if z < 0.86:
        return {"Hips": 1.0}
    if z < 1.04:
        t = (z - 0.86) / 0.18
        return {"Hips": 1 - t, "Spine": t}
    if z < 1.2:
        t = (z - 1.04) / 0.16
        return {"Spine": 1 - t, "Chest": t}
    return {"Chest": 1.0}


def neck_w(co):
    """Затылок плавно переходит в шею: чем дальше вперёд (−Y), тем больше вес головы."""
    t = max(0.0, min(1.0, (-co.y - 0.14) / 0.2))
    return {"Neck": 1 - t, "Head": t}


# ================================================================ МОДЕЛЬ
def build_angler(coll):
    eb = EB()
    SK = ("skin_d", "skin_l")
    # ---------------- туловище: грушевидное, сгорбленное; светлое брюхо спереди
    eb.add(ell_mesh(PELVIS), grad("skin_d", "skin", 0.55, 1.0), "Hips")
    eb.add(ell_mesh(BELLY), two_tone("skin", "belly", -0.24, 0.07), torso_w)
    eb.add(ell_mesh(CHEST), two_tone("skin", "belly", -0.36, 0.07), torso_w)
    for k in range(4):  # поперечные складки брюха
        p, n = surf(BELLY, (0, -1, 0.45 - k * 0.28), -0.01)
        eb.add(ico(1.0, p, (0.2 - abs(k - 1.5) * 0.03, 0.04, 0.025), 1), solid("belly_l" if k % 2 else "belly"), torso_w)
    # ---------------- голова: большой плоский череп, нависающая верхняя губа
    eb.add(ell_mesh(HEAD), grad("skin", "skin_d", 1.35, 1.74), neck_w)
    eb.add(ell_mesh(LIP, 1), grad("skin", "skin_l", 1.36, 1.48), "Head")
    eb.add(ico(1.0, (0, -0.5, 1.34), (0.27, 0.24, 0.06), 1), solid("mouth"), "Head")             # нёбо (тёмная пасть)
    for d in ((0.35, -0.2, 1), (-0.3, 0.1, 1), (0.1, 0.35, 1), (-0.25, -0.35, 1)):                 # бугры на темени
        p, n = surf(HEAD, d, -0.01)
        eb.add(ico(0.035, p, (1, 1, 0.7), 0), solid("skin_d"), neck_w)
    for sx in (-1, 1):
        # глаза: маленькие, высоко по бокам, светятся; над ними — тяжёлые злые надбровья
        p, n = surf(HEAD, (sx * 0.55, -0.72, 0.42), 0.0)
        eb.add(ico(0.055, p, (1, 1, 1), 1), solid("fin_d"), "Head")
        eb.add(ico(0.036, p + n * 0.025, (1, 1, 1), 1), solid("eye", 0), "Head", "M_Glow_Eye")
        bp, bn = surf(HEAD, (sx * 0.5, -0.66, 0.62), 0.01)
        eb.add(ico(1.0, bp, (0.085, 0.045, 0.03), 1, 0.0, (0.3, sx * 0.45, 0)), solid("skin_d"), "Head")
        # светящиеся пятна на щеках
        for d in ((sx * 0.85, -0.3, 0.05), (sx * 0.92, -0.08, 0.15), (sx * 0.8, 0.05, 0.4)):
            p, n = surf(HEAD, d, 0.0)
            eb.add(ico(0.022, p, (1, 1, 1), 0), solid("spot", 0), neck_w, "M_Glow_Spot")
        # жабры: три тёмные щели за челюстью
        for k in range(3):
            p, n = surf(HEAD, (sx * 0.95, 0.15 + k * 0.14, -0.35), -0.005)
            eb.add(box((0.02, 0.022, 0.12), p, (0.2, sx * 0.15, 0)), solid("fin_d"), neck_w)
    # верхние зубы: иглы по краю губы, смотрят вниз и внутрь
    for k in range(11):
        a = -1.25 + k * 0.25
        p, n = surf(LIP, (math.sin(a), -math.cos(a), -0.75), -0.012)
        ln = rng.uniform(0.08, 0.12) * (1.0 - 0.25 * abs(math.sin(a)))
        eb.add(spike(p, p + Vector((-math.sin(a) * 0.015, math.cos(a) * 0.02, -ln)), 0.016, 4), solid("teeth"), "Head")
    # ---------------- нижняя челюсть: выдвинута вперёд (неправильный прикус), длинные зубы торчат наружу
    J = "Jaw"
    eb.add(ell_mesh(JAW, 2, 0.02), topbot("skin", "belly"), J)
    eb.add(ico(1.0, (0, -0.52, 1.3), (0.24, 0.21, 0.035), 1, 0.0, (-0.18, 0, 0)), solid("gum"), J)  # язык/дёсны
    for k in range(9):
        a = -1.2 + k * 0.3
        p, n = surf(JAW, (math.sin(a), -math.cos(a), 0.55), -0.01)
        fang = abs(abs(a) - 0.6) < 0.16
        ln = (0.19 if fang else 0.12) + rng.uniform(-0.015, 0.015)
        tip = p + Vector((math.sin(a) * 0.03, -math.cos(a) * 0.035, ln))
        eb.add(spike(p, tip, 0.022 if fang else 0.017, 4), solid("teeth"), J)
    for sx in (-1, 1):
        for d in ((sx * 0.9, -0.35, -0.1), (sx * 0.7, -0.7, -0.2)):
            p, n = surf(JAW, d, 0.0)
            eb.add(ico(0.02, p, (1, 1, 1), 0), solid("spot", 0), J, "M_Glow_Spot")
    # ---------------- приманка: усик со лба, светящийся золотой шар перед мордой
    L = [Vector((0, -0.52, 1.71)), Vector((0, -0.64, 1.98)), Vector((0, -0.86, 2.04)), Vector((0, -1.0, 1.91))]
    eb.add(ico(0.04, L[0], (1, 1, 0.6), 1), solid("skin_d"), "Head")
    eb.add(limb(L[0], L[1], 0.028, 0.022, 6), solid("skin"), "Lure1")
    eb.add(ico(0.024, L[1], (1, 1, 1), 0), solid("skin"), "Lure2")
    eb.add(limb(L[1], L[2], 0.022, 0.017, 6), solid("skin_l"), "Lure2")
    eb.add(ico(0.018, L[2], (1, 1, 1), 0), solid("skin_l"), "Lure2")
    eb.add(limb(L[2], L[3], 0.017, 0.013, 6), solid("skin_l"), "Lure2")
    bulb = Vector((0, -1.02, 1.83))
    eb.add(ico(0.075, bulb, (1, 1, 1.05), 2), solid("lure", 0), "Lure2", "M_Glow_Lure")
    for k in range(3):  # тёмная «шапочка» и нити под шаром
        a = k * 2.094
        base = bulb + Vector((math.cos(a) * 0.04, math.sin(a) * 0.04, 0.05))
        eb.add(spike(base, base + Vector((math.cos(a) * 0.06, math.sin(a) * 0.06, 0.07)), 0.022, 4, 0.5), solid("fin_d"), "Lure2")
        base = bulb + Vector((math.cos(a + 1) * 0.03, math.sin(a + 1) * 0.03, -0.06))
        eb.add(spike(base, base + Vector((math.cos(a + 1) * 0.02, math.sin(a + 1) * 0.02, -0.11)), 0.01, 3), solid("fin_l"), "Lure2")
    # ---------------- рваный спинной плавник: лучи + перепонка с провисами
    rays = [(HEAD, (0, 0.5, 0.86), 0.24, {"Head": 0.5, "Neck": 0.5}), (HEAD, (0, 0.85, 0.5), 0.3, {"Neck": 1.0}),
            (CHEST, (0, 0.6, 0.8), 0.28, {"Chest": 1.0}), (CHEST, (0, 0.85, 0.45), 0.24, {"Chest": 1.0}),
            (BELLY, (0, 0.75, 0.62), 0.2, None), (BELLY, (0, 0.92, 0.3), 0.16, None), (PELVIS, (0, 0.85, 0.5), 0.12, None)]
    bases, tips, wts = [], [], []
    for ell, d, ln, w in rays:
        p, n = surf(ell, d, -0.02)
        dirv = (n + Vector((0, 0.55, 0))).normalized()
        bases.append(p); tips.append(p + dirv * ln); wts.append(w or torso_w(p))
        eb.add(spike(p, p + dirv * (ln + 0.04), 0.022, 4), solid("fin_d"), wts[-1])

    def ray_w(co):
        i = min(range(len(bases)), key=lambda j: (bases[j] - co).length)
        return wts[i]
    bot, top = [], []
    for i in range(len(bases)):
        bot.append(bases[i]); top.append(tips[i])
        if i + 1 < len(bases):
            m = (bases[i] + bases[i + 1]) / 2
            dip = (tips[i] - bases[i] + tips[i + 1] - bases[i + 1]) / 2 * rng.uniform(0.45, 0.6)
            bot.append(m); top.append(m + dip)
    eb.add(strip(bot, top, (1, 0, 0)), grad("fin", "fin_l", 1.0, 1.9), ray_w)
    # ---------------- светящиеся пятна вдоль боков, ракушки на плече и спине
    for sx in (-1, 1):
        for ell, d in ((CHEST, (sx * 0.95, -0.05, 0.25)), (CHEST, (sx * 0.95, 0.2, -0.1)), (BELLY, (sx * 0.95, 0.1, 0.3)),
                       (BELLY, (sx * 0.95, 0.28, 0.0)), (BELLY, (sx * 0.88, 0.35, -0.32)), (PELVIS, (sx * 0.9, 0.3, 0.2))):
            p, n = surf(ell, d, 0.0)
            eb.add(ico(0.024, p, (1, 1, 1), 0), solid("spot", 0), torso_w, "M_Glow_Spot")
    for ell, d in ((CHEST, (0.6, 0.45, 0.65)), (CHEST, (0.75, 0.25, 0.6)), (CHEST, (0.5, 0.7, 0.5)), (BELLY, (-0.7, 0.62, 0.35)),
                   (BELLY, (-0.55, 0.75, 0.2))):
        p, n = surf(ell, d, -0.01)
        r = rng.uniform(0.028, 0.04)
        eb.add(limb(p, p + n * r * 1.1, r, r * 0.6, 6), solid("barn"), torso_w)
        eb.add(ico(r * 0.45, p + n * r * 1.1, (1, 1, 0.5), 0), solid("barn_d"), torso_w)
    # ---------------- руки (L = +X): длинные, тонкие, до колен; перепончатые пальцы с когтями
    for sx, s in ((1, "L"), (-1, "R")):
        sh = Vector((sx * 0.38, -0.2, 1.3))
        el = Vector((sx * 0.52, -0.3, 0.94))
        wr = Vector((sx * 0.5, -0.46, 0.62))
        eb.add(ico(1.0, sh, (0.13, 0.13, 0.12), 1, 0.03), grad("skin_d", "skin", 1.15, 1.42), "Shoulder_" + s)
        eb.add(limb(sh, el, 0.085, 0.068, 7), grad("skin_d", "skin", 0.9, 1.35), "UpperArm_" + s)
        eb.add(ico(0.07, el, (1, 1, 1), 1), solid("skin"), "UpperArm_" + s)
        eb.add(spike(el + Vector((sx * 0.02, 0.04, 0)), el + Vector((sx * 0.07, 0.19, 0.05)), 0.03, 4), solid("fin_d"), "UpperArm_" + s)
        eb.add(limb(el, wr, 0.068, 0.052, 7), grad("skin_d", "skin", 0.6, 0.95), "LowerArm_" + s)
        fb, ft = [], []  # плавничок на предплечье
        for k in range(3):
            b0 = el.lerp(wr, 0.2 + 0.28 * k) + Vector((sx * 0.035, 0.045, 0))
            t0 = b0 + Vector((sx * 0.05, 0.12 - 0.025 * k, 0.04))
            eb.add(spike(b0, t0 + (t0 - b0) * 0.15, 0.014, 3), solid("fin_d"), "LowerArm_" + s)
            fb.append(b0); ft.append(t0)
        eb.add(strip(fb, ft), solid("fin"), "LowerArm_" + s)
        palm = wr + Vector((0, -0.04, -0.07))
        eb.add(ico(1.0, palm, (0.075, 0.05, 0.085), 1, 0.03), grad("skin_d", "skin", 0.45, 0.65), "Hand_" + s)
        f0s, f1s = [], []
        for k in (-1, 0, 1):
            dx = k * 0.045
            f0 = palm + Vector((sx * dx, -0.03, -0.06))
            f1 = f0 + Vector((sx * dx * 0.6, -0.04, -0.12))
            f2 = f1 + Vector((sx * dx * 0.2, -0.06, -0.07))
            eb.add(limb(f0, f1, 0.024, 0.02, 5), solid("skin"), "Hand_" + s)
            eb.add(limb(f1, f2, 0.02, 0.016, 5), solid("skin"), "Hand_" + s)
            eb.add(spike(f2, f2 + Vector((0, -0.07, -0.05)), 0.018, 4), solid("claw"), "Hand_" + s)
            f0s.append(f0); f1s.append(f1)
        for k in range(2):  # перепонки между пальцами
            eb.add(strip([f0s[k], f0s[k + 1]], [f0s[k].lerp(f1s[k], 0.95), f0s[k + 1].lerp(f1s[k + 1], 0.95)]), solid("fin"), "Hand_" + s)
        th0 = palm + Vector((-sx * 0.06, -0.04, -0.01))
        th1 = th0 + Vector((-sx * 0.03, -0.07, -0.07))
        eb.add(limb(th0, th1, 0.022, 0.018, 5), solid("skin"), "Hand_" + s)
        eb.add(spike(th1, th1 + Vector((0, -0.06, -0.04)), 0.016, 4), solid("claw"), "Hand_" + s)
    # ---------------- ноги: короткие, кривые; широкие перепончатые ступни с тремя пальцами
    for sx, s in ((1, "L"), (-1, "R")):
        hip = Vector((sx * 0.2, 0.08, 0.74))
        knee = Vector((sx * 0.32, -0.12, 0.45))
        ankle = Vector((sx * 0.28, 0.06, 0.15))
        ball = Vector((sx * 0.3, -0.1, 0.05))
        eb.add(ico(1.0, hip.lerp(knee, 0.45), (0.14, 0.15, 0.19), 1, 0.03, (-0.6, 0, -sx * 0.3)), grad("skin_d", "skin", 0.4, 0.8), "Thigh_" + s)
        eb.add(limb(hip, knee, 0.12, 0.09, 7), grad("skin_d", "skin", 0.4, 0.8), "Thigh_" + s)
        eb.add(ico(0.09, knee, (1, 1, 1), 1), solid("skin"), "Thigh_" + s)
        eb.add(limb(knee, ankle, 0.085, 0.065, 7), grad("skin_d", "skin", 0.15, 0.45), "Shin_" + s)
        cb = knee.lerp(ankle, 0.4) + Vector((0, 0.06, 0))
        eb.add(spike(cb, cb + Vector((sx * 0.04, 0.16, 0.02)), 0.025, 4), solid("fin_d"), "Shin_" + s)
        eb.add(limb(ankle, ball, 0.065, 0.055, 6), topbot("skin_d", "belly_d"), "Foot_" + s)
        eb.add(spike(ankle + Vector((0, 0.04, -0.02)), ankle + Vector((0, 0.14, -0.1)), 0.025, 4), solid("claw"), "Foot_" + s)
        pad = ball + Vector((0, -0.04, -0.012))
        eb.add(ico(1.0, pad, (0.09, 0.1, 0.04), 1, 0.03), topbot("skin_d", "belly_d"), "Toe_" + s)
        t0s, t1s = [], []
        for k in (-1, 0, 1):
            t0 = pad + Vector((sx * 0.04 * k, -0.05, -0.005))
            t1 = t0 + Vector((sx * 0.07 * k + sx * 0.02, -0.17, -0.005))
            eb.add(limb(t0, t1, 0.03, 0.022, 5), topbot("skin", "belly_d"), "Toe_" + s)
            eb.add(spike(t1, t1 + Vector((sx * 0.02 * k, -0.07, -0.03)), 0.02, 4), solid("claw"), "Toe_" + s)
            t0s.append(t0); t1s.append(t1)
        for k in range(2):
            eb.add(strip([t0s[k], t0s[k + 1]], [t0s[k].lerp(t1s[k], 0.9), t0s[k + 1].lerp(t1s[k + 1], 0.9)], (0, 0, 1)), solid("fin"), "Toe_" + s)
    # ---------------- хвост: толстый, короткий, с раздвоенным веерным плавником
    pts = [Vector((0, 0.22, 0.8)), Vector((0, 0.5, 0.62)), Vector((0, 0.76, 0.42)), Vector((0, 0.92, 0.31))]
    radii = [0.17, 0.12, 0.075, 0.05]
    tb = ["Tail1", "Tail2", "Tail2"]
    for k in range(3):
        eb.add(limb(pts[k], pts[k + 1], radii[k], radii[k + 1], 8), topbot("skin", "belly_d"), tb[k])
        eb.add(ico(radii[k + 1], pts[k + 1], (1, 1, 1), 1), topbot("skin", "belly_d"), tb[k])
    for k in range(2):
        p = pts[k].lerp(pts[k + 1], 0.5) + Vector((0, 0, radii[k] * 0.85))
        eb.add(ico(0.022, p, (1, 1, 1), 0), solid("spot", 0), tb[k], "M_Glow_Spot")
    tip = pts[-1]
    rim = []
    for ang, ln in ((75, 0.3), (50, 0.36), (28, 0.3), (8, 0.17), (-14, 0.28), (-36, 0.34), (-58, 0.27)):
        a = math.radians(ang) - 0.35
        rim.append(tip + Vector((0, math.cos(a) * ln, math.sin(a) * ln)))
    eb.add(sheet([tip] + rim, (1, 0, 0)), radial("fin", "fin_l", tip, 0.36), "Tail2")
    for p in rim[::2]:
        eb.add(spike(tip, p + (p - tip) * 0.08, 0.016, 3), solid("fin_d"), "Tail2")

    mesh = eb.build("Angler_Mesh", coll)
    # ---------------- риг
    arm = bpy.data.armatures.new("AnglerRig")
    rig = bpy.data.objects.new("AnglerRig", arm)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = [
        ("Root", (0, 0, 0), (0, 0, 0.3), None),
        ("Hips", (0, 0.08, 0.74), (0, 0.0, 0.96), "Root"),
        ("Spine", (0, 0.0, 0.96), (0, -0.1, 1.16), "Hips"),
        ("Chest", (0, -0.1, 1.16), (0, -0.2, 1.36), "Spine"),
        ("Neck", (0, -0.2, 1.36), (0, -0.3, 1.44), "Chest"),
        ("Head", (0, -0.3, 1.44), (0, -0.74, 1.5), "Neck"),
        ("Jaw", (0, -0.32, 1.32), (0, -0.82, 1.3), "Head"),
        ("Lure1", tuple(L[0]), tuple(L[1]), "Head"),
        ("Lure2", tuple(L[1]), tuple(L[3]), "Lure1"),
        ("Tail1", (0, 0.22, 0.8), (0, 0.5, 0.62), "Hips"),
        ("Tail2", (0, 0.5, 0.62), (0, 0.92, 0.31), "Tail1"),
    ]
    for sx, s in ((1, "L"), (-1, "R")):
        bones += [
            ("Shoulder_" + s, (sx * 0.12, -0.18, 1.3), (sx * 0.36, -0.2, 1.3), "Chest"),
            ("UpperArm_" + s, (sx * 0.38, -0.2, 1.3), (sx * 0.52, -0.3, 0.94), "Shoulder_" + s),
            ("LowerArm_" + s, (sx * 0.52, -0.3, 0.94), (sx * 0.5, -0.46, 0.62), "UpperArm_" + s),
            ("Hand_" + s, (sx * 0.5, -0.46, 0.62), (sx * 0.5, -0.62, 0.36), "LowerArm_" + s),
            ("Thigh_" + s, (sx * 0.2, 0.08, 0.74), (sx * 0.32, -0.12, 0.45), "Hips"),
            ("Shin_" + s, (sx * 0.32, -0.12, 0.45), (sx * 0.28, 0.06, 0.15), "Thigh_" + s),
            ("Foot_" + s, (sx * 0.28, 0.06, 0.15), (sx * 0.3, -0.1, 0.05), "Shin_" + s),
            ("Toe_" + s, (sx * 0.3, -0.1, 0.05), (sx * 0.3, -0.36, 0.03), "Foot_" + s),
        ]
    for bn, head, tail, parent in bones:
        e = arm.edit_bones.new(bn)
        e.head, e.tail = Vector(head), Vector(tail)
        e.roll = 0.0
        if parent:
            e.parent = arm.edit_bones[parent]
            e.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    mesh.parent = rig
    md = mesh.modifiers.new("Armature", "ARMATURE")
    md.object = rig
    return rig, mesh


# ================================================================ АНИМАЦИИ
ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "Lure1", "Lure2", "Tail1", "Tail2",
         "Shoulder_L", "UpperArm_L", "LowerArm_L", "Hand_L", "Shoulder_R", "UpperArm_R", "LowerArm_R", "Hand_R",
         "Thigh_L", "Shin_L", "Foot_L", "Toe_L", "Thigh_R", "Shin_R", "Foot_R", "Toe_R"]
X, Y, Z = "X", "Y", "Z"
MESH = None


def rest_reset(rig):
    for pb in rig.pose.bones:
        pb.rotation_quaternion = Quaternion()
        pb.location = Vector()
        pb.scale = Vector((1, 1, 1))
    bpy.context.view_layer.update()


def rw(rig, bone, axis, angle):
    pb = rig.pose.bones[bone]
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()


def mv(rig, bone, offset):
    pb = rig.pose.bones[bone]
    pb.matrix = Matrix.Translation(Vector(offset)) @ pb.matrix
    bpy.context.view_layer.update()


def mesh_minz(who=False):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = MESH.evaluated_get(dg)
    me = ev.to_mesh()
    z, i = min(((ev.matrix_world @ v.co).z, v.index) for v in me.vertices)
    ev.to_mesh_clear()
    if who:
        g = max(MESH.data.vertices[i].groups, key=lambda e: e.weight)
        return z, MESH.vertex_groups[g.group].name
    return z


def bake_action(rig, name, keys):
    """Позы считаются без действия на риге (NLA заглушены), потом пишутся ключами в новое действие.
    Операция ("ground", h) в конце позы опускает/поднимает всё тело так, чтобы нижняя точка была на высоте h."""
    rig.animation_data_create()
    rig.animation_data.action = None
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    poses = []
    for frame, ops in keys:
        rest_reset(rig)
        for op in sorted([o for o in ops if o[0] != "ground"], key=lambda o: ORDER.index(o[1])):
            if op[0] == "rot":
                rw(rig, op[1], op[2], op[3])
            else:
                mv(rig, op[1], op[2])
        for op in ops:
            if op[0] == "ground":
                mv(rig, "Root", (0, 0, op[1] - mesh_minz()))
        print("  %s f%d minz %.3f (%s)" % ((name, frame) + mesh_minz(True)))
        poses.append((frame, {pb.name: (pb.rotation_quaternion.copy(), pb.location.copy(), pb.scale.copy()) for pb in rig.pose.bones}))
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    for frame, vals in poses:
        for pb in rig.pose.bones:
            q, l, s = vals[pb.name]
            pb.rotation_quaternion = q; pb.location = l; pb.scale = s
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            pb.keyframe_insert("location", frame=frame)
            pb.keyframe_insert("scale", frame=frame)
    tr = rig.animation_data.nla_tracks.new()
    tr.name = name
    tr.mute = True
    st = tr.strips.new(name, int(keys[0][0]), act)
    try:
        st.action_slot = act.slots[0]
    except Exception:
        pass
    rig.animation_data.action = None
    rest_reset(rig)
    return act


def leg(s, thigh, shin, foot, toe=0.0):
    """Нога: вперёд = поворот вокруг X со знаком минус (кости смотрят вниз)."""
    return [("rot", "Thigh_" + s, X, thigh), ("rot", "Shin_" + s, X, shin), ("rot", "Foot_" + s, X, foot), ("rot", "Toe_" + s, X, toe)]


def arm_(s, up, low, side=0.0):
    sx = 1 if s == "L" else -1
    return [("rot", "UpperArm_" + s, X, up), ("rot", "LowerArm_" + s, X, low), ("rot", "UpperArm_" + s, Y, -sx * side)]


def tail(a, b=0.0):
    """a — взмах вбок, b — вверх (+) / вниз (−)."""
    return [("rot", "Tail1", Z, a), ("rot", "Tail2", Z, a * 1.4), ("rot", "Tail1", X, b), ("rot", "Tail2", X, b)]


def lure(a, b, side=0.0):
    """Усик: a, b — наклон вперёд (+) / назад (−) двух звеньев, side — качание вбок."""
    return [("rot", "Lure1", X, a), ("rot", "Lure2", X, b), ("rot", "Lure1", Z, side), ("rot", "Lure2", Z, side * 1.3)]


def animate(rig):
    # покой: сгорбленное дыхание, пасть хлопает, приманка покачивается перед мордой
    bake_action(rig, "Idle-loop", [
        (1, lure(0.0, 0.05, 0.14) + tail(0.1) + [("rot", "Jaw", X, 0.06)] + arm_("L", -0.05, -0.05) + arm_("R", -0.05, -0.05)),
        (11, lure(-0.06, -0.08, 0.0) + tail(0.0, 0.05) + [("mov", "Root", (0, 0, -0.02)), ("rot", "Chest", X, 0.05),
                                                        ("rot", "Head", X, -0.04), ("rot", "Jaw", X, 0.2), ("rot", "Head", Z, 0.06)]
         + arm_("L", -0.12, -0.12, 0.05) + arm_("R", 0.0, -0.08)),
        (21, lure(0.0, 0.05, -0.14) + tail(-0.1) + [("rot", "Jaw", X, 0.06)] + arm_("L", -0.05, -0.05) + arm_("R", -0.05, -0.05)),
        (31, lure(-0.06, -0.08, 0.0) + tail(0.0, 0.05) + [("mov", "Root", (0, 0, -0.02)), ("rot", "Chest", X, 0.05),
                                                        ("rot", "Head", X, -0.04), ("rot", "Jaw", X, 0.2), ("rot", "Head", Z, -0.06)]
         + arm_("L", 0.0, -0.08) + arm_("R", -0.12, -0.12, 0.05)),
        (41, lure(0.0, 0.05, 0.14) + tail(0.1) + [("rot", "Jaw", X, 0.06)] + arm_("L", -0.05, -0.05) + arm_("R", -0.05, -0.05)),
    ])
    # бег вразвалку: корпус наклонён, голова задрана, тело переваливается, руки болтаются, приманка отстаёт
    lean = [("rot", "Spine", X, 0.22), ("rot", "Chest", X, 0.08), ("rot", "Head", X, -0.28), ("rot", "Jaw", X, 0.14)]
    A = leg("L", -0.75, 0.55, 0.05, 0.05) + leg("R", 0.45, 0.05, 0.1, -0.6)
    P = leg("L", 0.15, 0.85, 0.05, -0.3) + leg("R", -0.35, 0.35, -0.1, 0.1)
    Am = leg("R", -0.75, 0.55, 0.05, 0.05) + leg("L", 0.45, 0.05, 0.1, -0.6)
    Pm = leg("R", 0.15, 0.85, 0.05, -0.3) + leg("L", -0.35, 0.35, -0.1, 0.1)
    bake_action(rig, "Move-loop", [
        (1, lean + A + arm_("R", -0.65, -0.45, 0.25) + arm_("L", 0.55, -0.2, 0.3) + tail(0.18, 0.1) + lure(-0.15, -0.1)
         + [("rot", "Root", Y, 0.07), ("ground", 0.0)]),
        (6, lean + P + arm_("R", -0.1, -0.3, 0.3) + arm_("L", 0.0, -0.3, 0.3) + tail(0.0, 0.2) + lure(-0.35, -0.3)
         + [("ground", 0.04)]),
        (11, lean + Am + arm_("L", -0.65, -0.45, 0.25) + arm_("R", 0.55, -0.2, 0.3) + tail(-0.18, 0.1) + lure(-0.15, -0.1)
         + [("rot", "Root", Y, -0.07), ("ground", 0.0)]),
        (16, lean + Pm + arm_("L", -0.1, -0.3, 0.3) + arm_("R", 0.0, -0.3, 0.3) + tail(0.0, 0.2) + lure(-0.35, -0.3)
         + [("ground", 0.04)]),
        (21, lean + A + arm_("R", -0.65, -0.45, 0.25) + arm_("L", 0.55, -0.2, 0.3) + tail(0.18, 0.1) + lure(-0.15, -0.1)
         + [("rot", "Root", Y, 0.07), ("ground", 0.0)]),
    ])
    # атака: замах (руки вверх, пасть настежь) — рывок с ударом обеими лапами и укусом (кадр 12) — довод
    bake_action(rig, "Attack", [
        (1, []),
        (7, [("mov", "Root", (0, 0.12, -0.05)), ("rot", "Spine", X, -0.22), ("rot", "Chest", X, -0.12), ("rot", "Head", X, -0.35),
             ("rot", "Jaw", X, 0.8)] + lure(-0.45, -0.3) + arm_("L", -2.3, -0.8, 0.45) + arm_("R", -2.3, -0.8, 0.45)
         + leg("L", -0.35, 0.55, -0.2) + leg("R", -0.15, 0.5, -0.3) + tail(0.0, 0.1) + [("ground", 0.0)]),
        (12, [("mov", "Root", (0, -0.5, -0.04)), ("rot", "Spine", X, 0.45), ("rot", "Chest", X, 0.15), ("rot", "Head", X, 0.12),
              ("rot", "Jaw", X, -0.02)] + lure(0.4, 0.35) + arm_("L", -0.95, -0.3, -0.12) + arm_("R", -0.95, -0.3, -0.12)
         + leg("L", -0.75, 0.6, 0.15) + leg("R", 0.45, 0.05, 0.1, -0.6) + tail(0.0, 0.35) + [("ground", 0.0)]),
        (16, [("mov", "Root", (0, -0.56, -0.06)), ("rot", "Spine", X, 0.5), ("rot", "Chest", X, 0.15), ("rot", "Head", X, 0.2),
              ("rot", "Jaw", X, 0.22)] + lure(0.25, 0.3) + arm_("L", -0.25, -0.2, -0.25) + arm_("R", -0.25, -0.2, -0.25)
         + leg("L", -0.75, 0.6, 0.15) + leg("R", 0.45, 0.05, 0.1, -0.6) + tail(0.0, 0.25) + [("ground", 0.0)]),
        (25, []),
    ])
    bake_action(rig, "Hit", [
        (1, []),
        (4, [("mov", "Root", (0, 0.18, 0.0)), ("rot", "Spine", X, -0.3), ("rot", "Head", X, -0.4), ("rot", "Jaw", X, 0.55)]
         + lure(0.6, 0.5, 0.2) + arm_("L", -0.7, -0.5, 0.5) + arm_("R", -0.7, -0.5, 0.5) + tail(0.0, 0.3)),
        (11, []),
    ])
    # гибель: отшатывается с распахнутой пастью, колени подгибаются, падает ничком; приманка гаснет на полу
    bake_action(rig, "Death", [
        (1, []),
        (7, [("mov", "Root", (0, 0.12, 0.0)), ("rot", "Spine", X, -0.35), ("rot", "Chest", X, -0.1), ("rot", "Head", X, -0.5),
             ("rot", "Jaw", X, 0.75)] + lure(-0.6, -0.4) + arm_("L", -1.6, -0.6, 0.7) + arm_("R", -1.6, -0.6, 0.7) + tail(0.0, 0.2)),
        (16, [("rot", "Root", X, 0.55), ("rot", "Spine", X, 0.3), ("rot", "Head", X, 0.1), ("rot", "Jaw", X, 0.5)]
         + lure(0.5, 0.3) + arm_("L", -0.8, -0.4, 0.6) + arm_("R", -0.8, -0.4, 0.6)
         + leg("L", -0.6, 0.9, 0.2) + leg("R", -0.3, 0.8, 0.1) + tail(0.0, -0.2) + [("ground", 0.0)]),
        (26, [("rot", "Root", X, 1.35), ("rot", "Spine", X, -0.1), ("rot", "Chest", X, -0.1), ("rot", "Head", X, -0.85),
              ("rot", "Head", Y, 0.35), ("rot", "Jaw", X, 0.35),
              ("rot", "UpperArm_R", X, -2.3), ("rot", "UpperArm_R", Z, -0.3), ("rot", "LowerArm_R", X, -0.2),
              ("rot", "UpperArm_L", X, 0.5), ("rot", "UpperArm_L", Z, -0.55)]
         + lure(0.5, 0.6) + leg("L", 0.15, 0.35, 0.3) + leg("R", -0.1, 0.55, 0.2) + tail(0.2, -0.8) + [("ground", 0.0)]),
        (40, [("rot", "Root", X, 1.42), ("rot", "Spine", X, -0.12), ("rot", "Chest", X, -0.1), ("rot", "Head", X, -0.9),
              ("rot", "Head", Y, 0.4), ("rot", "Jaw", X, 0.25),
              ("rot", "UpperArm_R", X, -2.35), ("rot", "UpperArm_R", Z, -0.35), ("rot", "LowerArm_R", X, -0.15),
              ("rot", "UpperArm_L", X, 0.55), ("rot", "UpperArm_L", Z, -0.6)]
         + lure(0.6, 0.7) + leg("L", 0.2, 0.4, 0.3) + leg("R", -0.05, 0.6, 0.2) + tail(0.25, -0.85) + [("ground", 0.0)]),
    ])


# ================================================================ BUILD + EXPORT
coll = bpy.data.collections.new("Angler")
scene.collection.children.link(coll)
rig, mesh = build_angler(coll)
MESH = mesh
animate(rig)
for t in rig.animation_data.nla_tracks:
    t.mute = False
bpy.context.view_layer.update()
for o in bpy.context.view_layer.objects:
    o.select_set(False)
rig.select_set(True); mesh.select_set(True)
bpy.context.view_layer.objects.active = rig
kw = dict(filepath=os.path.join(OUT, "Godot", "Angler.glb"), export_format="GLB", use_selection=True, export_yup=True,
          export_apply=False, export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True,
          export_def_bones=False, export_reset_pose_bones=True, export_lights=False, export_cameras=False)
try:
    bpy.ops.export_scene.gltf(export_vertex_color="MATERIAL", **kw)
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
scene.frame_start, scene.frame_end = 1, 41
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Enemies", "Angler.blend"))
print("ANGLER verts", len(mesh.data.vertices), "tris", sum(len(p.vertices) - 2 for p in mesh.data.polygons))
