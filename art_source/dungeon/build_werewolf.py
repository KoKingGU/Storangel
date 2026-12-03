"""
Storangel — враг «Оборотень» (по референсу пользователя: сине-серый волк на задних лапах, кремовая
грудь и морда, грива-иглы, мохнатые предплечья, большие когтистые лапы, пышный тёмно-синий хвост,
светящиеся бирюзовые глаза, оскаленная пасть).

Тот же стиль, что у остальных врагов (build_enemies.py): фасетные формы, цвет в вершинах по ролям
палитры, свечение — отдельным материалом. Ноги волчьи (пальцеходящие): бедро вперёд, голень назад,
длинная плюсна до пальцев.

Риг (смотрит вдоль −Y, левая сторона — +X): Root, Hips, Spine, Chest, Neck, Head, Jaw,
Tail1–3, Shoulder/UpperArm/LowerArm/Hand _L/_R, Thigh/Shin/Foot/Toe _L/_R.
Анимации (30 к/с), каждая — своя NLA-дорожка: Idle-loop, Move-loop (бег), Attack (удар когтями
правой лапой, попадание на кадре 12 ≈ 0,37 с), Hit, Death.

Запуск в открытом Blender 5.x (пустая сцена — скрипт удаляет все объекты):
    exec(open(r"<папка>/build_werewolf.py", encoding="utf-8").read(), {"OUT_DIR": r"<папка>"})
Результат: <папка>/Godot/Werewolf.glb и <папка>/Enemies/Werewolf.blend.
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

rng = random.Random(1313)

PALETTE = {
    "fur_d": "#4d6a93", "fur": "#7b9bc3", "fur_l": "#a9c2df",
    "cream_d": "#bfae86", "cream": "#e9dcb6", "cream_l": "#f6eed4",
    "tail_d": "#1e2a4a", "tail": "#31467a", "tail_l": "#5b7cae",
    "claw": "#1b1d27", "nose": "#1c1e29", "mouth": "#3e1a2c", "tongue": "#a24a5f", "teeth": "#f4efe2",
    "eye": "#5ef0ff",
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
            self.w.append(bone(v.co) if callable(bone) else {bone: 1.0})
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
make_mat("M_Glow_Eye", "#5ef0ff", 6.0)


def torso_w(co):
    """Туловище: таз → поясница → грудь плавно по высоте."""
    z = co.z
    if z < 1.22:
        return {"Hips": 1.0}
    if z < 1.42:
        t = (z - 1.22) / 0.2
        return {"Hips": 1 - t, "Spine": t}
    if z < 1.62:
        t = (z - 1.42) / 0.2
        return {"Spine": 1 - t, "Chest": t}
    return {"Chest": 1.0}


def neck_w(co):
    t = max(0.0, min(1.0, (co.z - 1.9) / 0.18))
    return {"Chest": 1 - t, "Neck": t}


# ================================================================ МОДЕЛЬ
def build_werewolf(coll):
    eb = EB()
    FUR = ("fur_d", "fur_l")
    # ---------------- туловище (наклонено вперёд, грудь массивная)
    eb.add(ico(1.0, (0, 0.05, 1.08), (0.3, 0.26, 0.22), 2, 0.03), grad(*FUR, 0.85, 1.35), "Hips")
    eb.add(ico(1.0, (0, -0.05, 1.36), (0.31, 0.27, 0.27), 2, 0.03), two_tone("fur", "cream", -0.18, 0.06), torso_w)
    eb.add(ico(1.0, (0, -0.2, 1.72), (0.5, 0.4, 0.42), 2, 0.03, (0.35, 0, 0)), two_tone("fur", "cream", -0.42, 0.08), torso_w)
    eb.add(ico(1.0, (0, -0.47, 1.66), (0.34, 0.12, 0.34), 1, 0.03, (0.3, 0, 0)), solid("cream"), "Chest")       # грудь
    for sx in (-1, 1):                                                                                          # грудные мышцы
        eb.add(ico(1.0, (sx * 0.17, -0.52, 1.72), (0.17, 0.08, 0.13), 1, 0.02, (0.3, 0, 0)), solid("cream_l"), "Chest")
    for k in range(3):                                                                                          # пресс
        eb.add(ico(1.0, (0, -0.33, 1.44 - k * 0.1), (0.15, 0.06, 0.05), 1), solid("cream"), torso_w)
    for sx in (-1, 1):                                                                                          # синие пятна на груди
        eb.add(ico(1.0, (sx * 0.24, -0.5, 1.55), (0.06, 0.03, 0.05), 0), solid("fur"), "Chest")
    # шея
    eb.add(limb((0, -0.3, 1.9), (0, -0.52, 2.06), 0.2, 0.16, 8), grad("fur_d", "fur", 1.8, 2.1), neck_w)
    # ---------------- грива: иглы вокруг шеи и плеч (спереди кремовые, сзади синие)
    for i in range(26):
        a = i * 6.283 / 26 + rng.uniform(-0.1, 0.1)
        ring = 0.36 + rng.uniform(-0.03, 0.05)
        base = Vector((math.cos(a) * ring, -0.33 + math.sin(a) * ring * 0.85, 1.95 + rng.uniform(-0.05, 0.08)))
        out = Vector((math.cos(a), math.sin(a) * 0.8, 0)).normalized()
        front = math.sin(a) < -0.3
        tip = base + out * rng.uniform(0.16, 0.28) + Vector((0, 0.12 if not front else -0.02, -rng.uniform(0.18, 0.34)))
        eb.add(spike(base, tip, rng.uniform(0.07, 0.1), 4, 0.55), solid("cream" if front else rng.choice(["fur", "fur_l"])), neck_w)
    for i in range(9):  # «борода» — длинные кремовые пряди под мордой
        x = -0.2 + i * 0.05
        base = Vector((x, -0.55, 1.95))
        eb.add(spike(base, base + Vector((x * 0.4, -0.08, -rng.uniform(0.3, 0.45))), 0.06, 4, 0.5), solid(rng.choice(["cream", "cream_l"])), "Chest")
    for i in range(8):  # иглы вдоль спины
        t = i / 7
        base = Vector((rng.uniform(-0.05, 0.05), 0.1 + 0.1 * t, 2.0 - 0.75 * t))
        eb.add(spike(base, base + Vector((0, 0.22, 0.05)), 0.08, 4, 0.5), solid(rng.choice(["fur", "fur_d"])), torso_w)
    # ---------------- голова
    H = "Head"
    eb.add(ico(1.0, (0, -0.64, 2.13), (0.24, 0.27, 0.22), 2, 0.03), grad("fur_d", "fur_l", 1.95, 2.35), H)          # череп
    eb.add(ico(1.0, (0, -0.85, 2.21), (0.19, 0.08, 0.05), 1, 0.02, (0.25, 0, 0)), solid("fur_d"), H)                # надбровье
    sn = limb((0, -0.8, 2.08), (0, -1.1, 2.03), 0.12, 0.08, 6)                                                     # морда
    for v in sn.verts:
        v.co.x *= 1.15
    eb.add(sn, two_tone("fur", "cream", -0.86, 0.06), H)
    eb.add(ico(1.0, (0, -1.11, 2.07), (0.06, 0.05, 0.045), 1), solid("nose"), H)                                    # нос
    for sx in (-1, 1):                                                                                             # верхние клыки и зубы
        eb.add(spike((sx * 0.07, -1.02, 1.98), (sx * 0.075, -1.03, 1.88), 0.022, 4), solid("teeth"), H)
        for k in range(3):
            y = -0.92 + k * 0.06
            eb.add(spike((sx * 0.08, y, 1.99), (sx * 0.08, y, 1.94), 0.014, 3), solid("teeth"), H)
    eb.add(box((0.16, 0.26, 0.05), (0, -0.92, 1.97), (0.15, 0, 0)), solid("mouth"), H)                              # нёбо
    for sx in (-1, 1):                                                                                             # уши
        eb.add(spike((sx * 0.14, -0.55, 2.27), (sx * 0.22, -0.46, 2.56), 0.09, 4, 0.55), solid("fur_d"), H)
        eb.add(spike((sx * 0.14, -0.58, 2.28), (sx * 0.2, -0.5, 2.48), 0.05, 3, 0.5), solid("cream_d"), H)
        for k in range(3):                                                                                         # шерсть на щеках
            base = Vector((sx * 0.2, -0.66 + k * 0.05, 2.07 - k * 0.04))
            eb.add(spike(base, base + Vector((sx * 0.22, 0.12, -0.08)), 0.06, 4, 0.5), solid(rng.choice(["cream", "cream_l"])), H)
        # глаза — злой прищур, светятся бирюзой
        eb.add(ico(1.0, (sx * 0.105, -0.885, 2.165), (0.05, 0.022, 0.024), 1, 0.0, (0, 0, -sx * 0.3)), solid("eye", 0), H, "M_Glow_Eye")
    for k in range(5):                                                                                             # хохолок
        base = Vector((rng.uniform(-0.08, 0.08), -0.62 + k * 0.06, 2.3 - k * 0.02))
        eb.add(spike(base, base + Vector((0, 0.2, 0.12)), 0.07, 4, 0.5), solid(rng.choice(["fur", "fur_l"])), H)
    # нижняя челюсть (открыта)
    J = "Jaw"
    jw = limb((0, -0.72, 1.96), (0, -1.02, 1.86), 0.1, 0.06, 6)
    for v in jw.verts:
        v.co.x *= 1.1
    eb.add(jw, solid("cream"), J)
    eb.add(box((0.12, 0.22, 0.03), (0, -0.88, 1.92), (-0.3, 0, 0)), solid("tongue"), J)
    for sx in (-1, 1):
        eb.add(spike((sx * 0.06, -0.98, 1.89), (sx * 0.065, -0.99, 1.97), 0.018, 4), solid("teeth"), J)
        for k in range(2):
            y = -0.88 + k * 0.06
            eb.add(spike((sx * 0.07, y, 1.92), (sx * 0.07, y, 1.96), 0.013, 3), solid("teeth"), J)
    # ---------------- руки (L = +X): мощное плечо, мохнатое предплечье, большая когтистая лапа
    for sx, s in ((1, "L"), (-1, "R")):
        sh = Vector((sx * 0.5, -0.22, 1.83))
        el = Vector((sx * 0.58, -0.3, 1.32))
        wr = Vector((sx * 0.6, -0.5, 0.9))
        eb.add(ico(1.0, sh, (0.22, 0.2, 0.2), 1, 0.03), grad(*FUR, 1.6, 2.05), "Shoulder_" + s)
        eb.add(limb(sh, el, 0.16, 0.12, 7), grad(*FUR, 1.2, 1.9), "UpperArm_" + s)
        eb.add(ico(1.0, sh.lerp(el, 0.45) + Vector((0, -0.06, 0)), (0.13, 0.13, 0.2), 1, 0.03), grad(*FUR, 1.2, 1.9), "UpperArm_" + s)
        eb.add(limb(el, wr, 0.13, 0.1, 7), two_tone("fur", "cream", -0.47, 0.06), "LowerArm_" + s)
        for k in range(7):  # длинная шерсть на тыльной стороне предплечья (иглы назад и наружу)
            t = k / 6
            base = el.lerp(wr, t) + Vector((sx * 0.08, 0.06, 0))
            tip = base + Vector((sx * rng.uniform(0.12, 0.22), rng.uniform(0.18, 0.3), rng.uniform(0.0, 0.12)))
            eb.add(spike(base, tip, rng.uniform(0.07, 0.1), 4, 0.5), solid(rng.choice(["fur", "fur_l", "fur_d"])), "LowerArm_" + s)
        for k in range(3):  # шерсть на локте
            base = el + Vector((sx * 0.05, 0.1, 0.02 * k))
            eb.add(spike(base, base + Vector((sx * 0.1, 0.25, -0.05 + 0.06 * k)), 0.07, 4, 0.5), solid("fur_l"), "UpperArm_" + s)
        palm = wr + Vector((0, -0.06, -0.12))
        eb.add(ico(1.0, palm, (0.13, 0.09, 0.14), 1, 0.03), grad("fur_d", "fur", 0.6, 0.95), "Hand_" + s)
        for k in range(4):  # пальцы с когтями
            dx = (k - 1.5) * 0.06
            f0 = palm + Vector((sx * dx, -0.05, -0.08))
            f1 = f0 + Vector((sx * dx * 0.3, -0.06, -0.16))
            eb.add(limb(f0, f1, 0.035, 0.028, 5), solid("fur"), "Hand_" + s)
            eb.add(spike(f1, f1 + Vector((0, -0.06, -0.1)), 0.026, 4), solid("claw"), "Hand_" + s)
        th0 = palm + Vector((-sx * 0.1, -0.06, -0.02))                       # большой палец
        th1 = th0 + Vector((-sx * 0.04, -0.08, -0.1))
        eb.add(limb(th0, th1, 0.035, 0.03, 5), solid("fur"), "Hand_" + s)
        eb.add(spike(th1, th1 + Vector((0, -0.07, -0.06)), 0.025, 4), solid("claw"), "Hand_" + s)
    # ---------------- ноги (волчьи): бедро вперёд, голень назад, плюсна вниз, пальцы вперёд
    for sx, s in ((1, "L"), (-1, "R")):
        hip = Vector((sx * 0.22, 0.02, 1.02))
        knee = Vector((sx * 0.27, -0.28, 0.62))
        hock = Vector((sx * 0.27, 0.12, 0.32))
        ball = Vector((sx * 0.27, 0.02, 0.07))
        eb.add(ico(1.0, hip.lerp(knee, 0.45), (0.21, 0.24, 0.3), 1, 0.03, (-0.8, 0, 0)), grad(*FUR, 0.6, 1.15), "Thigh_" + s)
        eb.add(limb(hip, knee, 0.18, 0.13, 7), grad(*FUR, 0.6, 1.15), "Thigh_" + s)
        eb.add(ico(1.0, knee, (0.13, 0.13, 0.13), 1), solid("fur"), "Thigh_" + s)
        eb.add(limb(knee, hock, 0.12, 0.09, 7), grad("fur_d", "fur", 0.3, 0.65), "Shin_" + s)
        for k in range(3):  # шерсть на голени сзади
            base = knee.lerp(hock, 0.3 + 0.25 * k) + Vector((0, 0.06, 0))
            eb.add(spike(base, base + Vector((sx * 0.05, 0.18, -0.06)), 0.06, 4, 0.5), solid("fur_l"), "Shin_" + s)
        eb.add(limb(hock, ball, 0.085, 0.08, 6), grad("cream_d", "cream", 0.05, 0.32), "Foot_" + s)
        paw = ball + Vector((0, -0.1, -0.02))
        eb.add(ico(1.0, paw, (0.13, 0.15, 0.07), 1, 0.03), solid("cream"), "Toe_" + s)
        for k in range(4):
            dx = (k - 1.5) * 0.065
            t0 = paw + Vector((dx, -0.1, 0.0))
            eb.add(ico(1.0, t0, (0.04, 0.06, 0.04), 1), solid("cream"), "Toe_" + s)
            eb.add(spike(t0 + Vector((0, -0.04, 0.01)), t0 + Vector((0, -0.14, -0.04)), 0.025, 4), solid("claw"), "Toe_" + s)
        eb.add(spike(hock + Vector((0, 0.04, 0.0)), hock + Vector((0, 0.1, -0.12)), 0.03, 4), solid("claw"), "Foot_" + s)   # шпора
    # ---------------- хвост: пышный, тёмно-синий, светлые кончики игл
    pts = [Vector((0, 0.25, 1.12)), Vector((0, 0.65, 0.98)), Vector((0, 1.0, 0.72)), Vector((0, 1.3, 0.45))]
    radii = [0.12, 0.22, 0.24, 0.16]
    bones = ["Tail1", "Tail2", "Tail3"]
    for k in range(3):
        a, b = pts[k], pts[k + 1]
        d = (b - a).normalized()
        side = d.cross(Vector((1, 0, 0))).normalized()
        for j in range(4):
            t = (j + 0.5) / 4
            c = a.lerp(b, t)
            r = radii[k] + (radii[k + 1] - radii[k]) * t
            eb.add(ico(r, c, (0.9, 1.15, 0.9), 1, 0.06), grad("tail_d", "tail", 0.4, 1.1), bones[k])
            for i in range(6):
                ang = i * 6.283 / 6 + j * 0.5 + rng.uniform(-0.2, 0.2)
                radial = (Vector((1, 0, 0)) * math.cos(ang) + side * math.sin(ang)).normalized()
                base = c + radial * r * 0.7
                tip = base + radial * r * rng.uniform(0.7, 1.1) + d * rng.uniform(0.18, 0.3)
                eb.add(spike(base, tip, r * 0.42, 4, 0.55),
                       lambda cen, n, kk=k: jit(mix(lin("tail"), lin("tail_l"), 0.25 + 0.3 * kk), 0.06), bones[k])
    tip0 = pts[-1]
    eb.add(spike(tip0 - Vector((0, 0.05, -0.03)), tip0 + Vector((0, 0.3, -0.25)), 0.12, 5, 0.6), solid("tail_l"), "Tail3")

    mesh = eb.build("Werewolf_Mesh", coll)
    # ---------------- риг
    arm = bpy.data.armatures.new("WerewolfRig")
    rig = bpy.data.objects.new("WerewolfRig", arm)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = [
        ("Root", (0, 0, 0), (0, 0, 0.3), None),
        ("Hips", (0, 0.05, 1.0), (0, 0.0, 1.3), "Root"),
        ("Spine", (0, 0.0, 1.3), (0, -0.12, 1.62), "Hips"),
        ("Chest", (0, -0.12, 1.62), (0, -0.32, 1.95), "Spine"),
        ("Neck", (0, -0.32, 1.95), (0, -0.55, 2.08), "Chest"),
        ("Head", (0, -0.55, 2.08), (0, -0.95, 2.1), "Neck"),
        ("Jaw", (0, -0.7, 1.97), (0, -1.0, 1.87), "Head"),
        ("Tail1", (0, 0.25, 1.12), (0, 0.65, 0.98), "Hips"),
        ("Tail2", (0, 0.65, 0.98), (0, 1.0, 0.72), "Tail1"),
        ("Tail3", (0, 1.0, 0.72), (0, 1.3, 0.45), "Tail2"),
    ]
    for sx, s in ((1, "L"), (-1, "R")):
        bones += [
            ("Shoulder_" + s, (sx * 0.15, -0.25, 1.85), (sx * 0.48, -0.22, 1.85), "Chest"),
            ("UpperArm_" + s, (sx * 0.5, -0.22, 1.83), (sx * 0.58, -0.3, 1.32), "Shoulder_" + s),
            ("LowerArm_" + s, (sx * 0.58, -0.3, 1.32), (sx * 0.6, -0.5, 0.9), "UpperArm_" + s),
            ("Hand_" + s, (sx * 0.6, -0.5, 0.9), (sx * 0.6, -0.64, 0.58), "LowerArm_" + s),
            ("Thigh_" + s, (sx * 0.22, 0.02, 1.02), (sx * 0.27, -0.28, 0.62), "Hips"),
            ("Shin_" + s, (sx * 0.27, -0.28, 0.62), (sx * 0.27, 0.12, 0.32), "Thigh_" + s),
            ("Foot_" + s, (sx * 0.27, 0.12, 0.32), (sx * 0.27, 0.02, 0.07), "Shin_" + s),
            ("Toe_" + s, (sx * 0.27, 0.02, 0.07), (sx * 0.27, -0.25, 0.04), "Foot_" + s),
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
ORDER = ["Root", "Hips", "Spine", "Chest", "Neck", "Head", "Jaw", "Tail1", "Tail2", "Tail3",
         "Shoulder_L", "UpperArm_L", "LowerArm_L", "Hand_L", "Shoulder_R", "UpperArm_R", "LowerArm_R", "Hand_R",
         "Thigh_L", "Shin_L", "Foot_L", "Toe_L", "Thigh_R", "Shin_R", "Foot_R", "Toe_R"]
X, Y, Z = "X", "Y", "Z"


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


def bake_action(rig, name, keys):
    """Позы считаются без действия на риге (NLA заглушены), потом пишутся ключами в новое действие."""
    rig.animation_data_create()
    rig.animation_data.action = None
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    poses = []
    for frame, ops in keys:
        rest_reset(rig)
        for op in sorted(ops, key=lambda o: ORDER.index(o[1])):
            if op[0] == "rot":
                rw(rig, op[1], op[2], op[3])
            else:
                mv(rig, op[1], op[2])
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
    return [("rot", "Tail1", Z, a), ("rot", "Tail2", Z, a * 1.2), ("rot", "Tail3", Z, a * 1.4),
            ("rot", "Tail1", X, b), ("rot", "Tail2", X, b), ("rot", "Tail3", X, b)]


def animate(rig):
    # покой: дыхание, хвост, пасть чуть дышит, лапы покачиваются
    bake_action(rig, "Idle-loop", [
        (1, tail(0.12) + [("rot", "Jaw", X, -0.05)]),
        (11, tail(0.0, -0.05) + [("mov", "Root", (0, 0, -0.02)), ("rot", "Chest", X, -0.04), ("rot", "Jaw", X, 0.08),
                                 ("rot", "Head", Z, 0.08)] + arm_("L", 0.04, 0.0) + arm_("R", -0.04, 0.0)),
        (21, tail(-0.12) + [("rot", "Jaw", X, -0.05)]),
        (31, tail(0.0, -0.05) + [("mov", "Root", (0, 0, -0.02)), ("rot", "Chest", X, -0.04), ("rot", "Jaw", X, 0.08),
                                 ("rot", "Head", Z, -0.08)] + arm_("L", -0.04, 0.0) + arm_("R", 0.04, 0.0)),
        (41, tail(0.12) + [("rot", "Jaw", X, -0.05)]),
    ])
    # бег: тело наклонено, лапы — в противофазе с ногами, хвост вытянут
    lean = [("rot", "Spine", X, 0.25), ("rot", "Neck", X, -0.25), ("rot", "Jaw", X, 0.05)]
    A = leg("L", -0.8, 0.55, -0.2, 0.3) + leg("R", 0.55, -0.1, 0.35, -0.2)       # левая вперёд, правая назад
    Bp = leg("L", 0.1, 0.9, 0.2, 0.0) + leg("R", -0.2, 0.2, -0.1, 0.0)           # перенос
    Am = leg("R", -0.8, 0.55, -0.2, 0.3) + leg("L", 0.55, -0.1, 0.35, -0.2)
    Bm = leg("R", 0.1, 0.9, 0.2, 0.0) + leg("L", -0.2, 0.2, -0.1, 0.0)
    bake_action(rig, "Move-loop", [
        (1, lean + A + arm_("L", 0.6, -0.4) + arm_("R", -0.7, -0.5) + tail(0.08, 0.35) + [("mov", "Root", (0, 0, -0.03))]),
        (6, lean + Bp + arm_("L", 0.1, -0.3) + arm_("R", -0.1, -0.3) + tail(0.0, 0.3) + [("mov", "Root", (0, 0, 0.08))]),
        (11, lean + Am + arm_("R", 0.6, -0.4) + arm_("L", -0.7, -0.5) + tail(-0.08, 0.35) + [("mov", "Root", (0, 0, -0.03))]),
        (16, lean + Bm + arm_("R", 0.1, -0.3) + arm_("L", -0.1, -0.3) + tail(0.0, 0.3) + [("mov", "Root", (0, 0, 0.08))]),
        (21, lean + A + arm_("L", 0.6, -0.4) + arm_("R", -0.7, -0.5) + tail(0.08, 0.35) + [("mov", "Root", (0, 0, -0.03))]),
    ])
    # удар когтями правой лапой: замах — рывок с ударом сверху наискосок — довод
    bake_action(rig, "Attack", [
        (1, []),
        (8, [("rot", "Chest", Z, -0.45), ("rot", "Spine", X, -0.15), ("rot", "Head", X, -0.15), ("rot", "Jaw", X, 0.35),
             ("mov", "Root", (0, 0.15, 0.05))] + arm_("R", -2.3, -0.6, 0.4) + arm_("L", -0.3, -0.3) + tail(-0.2, -0.1)
         + leg("L", -0.3, 0.2, 0.0) + leg("R", 0.3, 0.1, 0.1)),
        (12, [("rot", "Chest", Z, 0.5), ("rot", "Spine", X, 0.35), ("rot", "Head", X, 0.1), ("rot", "Jaw", X, 0.4),
              ("mov", "Root", (0, -0.6, -0.05))] + arm_("R", -1.0, -0.2, -0.5) + arm_("L", 0.3, -0.2) + tail(0.25, 0.2)
         + leg("L", -0.6, 0.4, -0.1) + leg("R", 0.5, 0.0, 0.3)),
        (16, [("rot", "Chest", Z, 0.6), ("rot", "Spine", X, 0.3), ("rot", "Jaw", X, 0.2), ("mov", "Root", (0, -0.65, -0.05))]
         + arm_("R", -0.4, -0.2, -0.7) + arm_("L", 0.3, -0.2) + tail(0.2, 0.15) + leg("L", -0.6, 0.4, -0.1) + leg("R", 0.5, 0.0, 0.3)),
        (25, []),
    ])
    bake_action(rig, "Hit", [
        (1, []),
        (4, [("rot", "Spine", X, -0.3), ("rot", "Chest", X, -0.15), ("rot", "Head", X, -0.35), ("rot", "Jaw", X, 0.3),
             ("mov", "Root", (0, 0.25, 0.0))] + arm_("L", -0.4, -0.3, 0.3) + arm_("R", -0.4, -0.3, 0.3) + tail(0.0, -0.3)),
        (11, []),
    ])
    # гибель: отшатывается, вой, падает на спину
    bake_action(rig, "Death", [
        (1, []),
        (8, [("rot", "Spine", X, -0.35), ("rot", "Head", X, -0.6), ("rot", "Jaw", X, 0.5), ("mov", "Root", (0, 0.2, 0.05))]
         + arm_("L", -0.6, -0.4, 0.5) + arm_("R", -0.6, -0.4, 0.5)),
        (22, [("rot", "Root", X, -0.9), ("mov", "Root", (0, 0.4, -0.25)), ("rot", "Head", X, -0.4), ("rot", "Jaw", X, 0.4)]
         + arm_("L", -1.2, -0.3, 0.8) + arm_("R", -1.2, -0.3, 0.8) + leg("L", -0.6, 0.3, 0.0) + leg("R", -0.3, 0.6, 0.0) + tail(0.3, -0.4)),
        (34, [("rot", "Root", X, -1.45), ("mov", "Root", (0, 0.5, -0.05)), ("rot", "Head", X, -0.2), ("rot", "Head", Z, 0.5),
              ("rot", "Jaw", X, 0.2)] + arm_("L", -1.6, -0.2, 1.0) + arm_("R", -1.4, -0.3, 0.9)
         + leg("L", -0.9, 0.5, 0.1) + leg("R", -0.6, 0.8, 0.1) + tail(0.4, -0.2)),
    ])


# ================================================================ BUILD + EXPORT
coll = bpy.data.collections.new("Werewolf")
scene.collection.children.link(coll)
rig, mesh = build_werewolf(coll)
animate(rig)
for t in rig.animation_data.nla_tracks:
    t.mute = False
bpy.context.view_layer.update()
for o in bpy.context.view_layer.objects:
    o.select_set(False)
rig.select_set(True); mesh.select_set(True)
bpy.context.view_layer.objects.active = rig
kw = dict(filepath=os.path.join(OUT, "Godot", "Werewolf.glb"), export_format="GLB", use_selection=True, export_yup=True,
          export_apply=False, export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True,
          export_def_bones=False, export_reset_pose_bones=True, export_lights=False, export_cameras=False)
try:
    bpy.ops.export_scene.gltf(export_vertex_color="MATERIAL", **kw)
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
scene.frame_start, scene.frame_end = 1, 41
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Enemies", "Werewolf.blend"))
print("WEREWOLF verts", len(mesh.data.vertices), "tris", sum(len(p.vertices) - 2 for p in mesh.data.polygons))
