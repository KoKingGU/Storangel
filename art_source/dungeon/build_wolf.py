"""
Storangel — враг «Лютоволк» (по референсу пользователя: огромный белый волк на четырёх лапах,
пышная грива из перьевидных прядей вокруг головы, шеи и груди, серые лапы с пучками шерсти,
большие кремовые когти, пушистый хвост, светящиеся бирюзовые глаза, оскал с красными дёснами,
розовые уши, коричневый нос).

Тот же стиль, что у остальных врагов: фасетные формы, цвет в вершинах по ролям палитры, свечение —
отдельным материалом. Пряди шерсти — приплюснутые иглы, уложенные слоями назад и вниз.

Риг (смотрит вдоль −Y, левая сторона — +X): Root, Hips, Spine, Chest, Neck, Head, Jaw, Tail1–3,
FrontUpper/FrontLower/FrontPaw _L/_R, Thigh/Shin/Foot/Paw _L/_R.
Анимации (30 к/с), каждая — своя NLA-дорожка: Idle-loop, Move-loop (галоп), Attack (прыжок с укусом,
укус на кадре 12 ≈ 0,4 с), Hit, Death.

Запуск в открытом Blender 5.x (пустая сцена — скрипт удаляет все объекты):
    exec(open(r"<папка>/build_wolf.py", encoding="utf-8").read(), {"OUT_DIR": r"<папка>"})
Результат: <папка>/Godot/Wolf.glb и <папка>/Enemies/Wolf.blend.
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

rng = random.Random(4242)

PALETTE = {
    "white_d": "#d8d3cc", "white": "#ebe7e1", "white_l": "#f8f6f2",
    "grey_l": "#c3beb7", "grey": "#9f9a94", "grey_d": "#77726d",
    "claw": "#e3cc93", "claw_d": "#b49a5e",
    "nose": "#7a4a3a", "gum": "#c4524a", "mouth": "#45191d", "teeth": "#f3ebd7", "ear_in": "#e3a39a",
    "eye": "#5ef0e0",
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


def grad(c0, c1, z0, z1, amt=0.04, top=0.1):
    c0, c1 = lin(c0), lin(c1)
    return lambda cen, n: jit(mul(mix(c0, c1, (cen.z - z0) / max(1e-6, z1 - z0)), 1 + top * max(0.0, n.z) - 0.1 * max(0.0, -n.z)), amt)


def solid(h, amt=0.04):
    c = lin(h)
    return lambda cen, n: jit(mul(c, 1 + 0.08 * max(0.0, n.z) - 0.1 * max(0.0, -n.z)), amt)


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


def feather(base, tip, w=0.08, flat=0.35, segs=4):
    """Прядь шерсти: приплюснутая игла (плоскость пряди — вдоль «наружу»)."""
    base, tip = Vector(base), Vector(tip)
    d = tip - base
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=segs, radius1=w, radius2=0.0, depth=d.length,
                          matrix=Matrix.Translation(base) @ q.to_matrix().to_4x4() @ Matrix.Diagonal((1.0, flat, 1.0, 1.0)) @ Matrix.Translation((0, 0, d.length / 2)))
    return bm


class EB:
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


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene
scene.render.fps = 30
make_mat("M_Stylized")
make_mat("M_Glow_Eye", "#5ef0e0", 6.0)


def body_w(co):
    """Туловище вдоль оси Y: зад (Hips) → середина (Spine) → грудь (Chest)."""
    y = co.y
    if y > 0.35:
        return {"Hips": 1.0}
    if y > 0.05:
        t = (0.35 - y) / 0.3
        return {"Hips": 1 - t, "Spine": t}
    if y > -0.3:
        t = (0.05 - y) / 0.35
        return {"Spine": 1 - t, "Chest": t}
    return {"Chest": 1.0}


def neck_w(co):
    t = max(0.0, min(1.0, (-co.y - 0.62) / 0.25))
    return {"Chest": 1 - t, "Neck": t}


WHITE = lambda: rng.choice(["white", "white_l", "white", "white_d"])


def build_wolf(coll):
    eb = EB()
    # ---------------- туловище: мощная грудь, поджарый живот, круп
    eb.add(ico(1.0, (0, -0.42, 1.0), (0.33, 0.4, 0.37), 2, 0.03), grad("white_d", "white_l", 0.65, 1.35), body_w)
    eb.add(ico(1.0, (0, 0.02, 1.02), (0.27, 0.42, 0.27), 2, 0.03), grad("grey_l", "white", 0.75, 1.25), body_w)
    eb.add(ico(1.0, (0, 0.48, 1.03), (0.27, 0.3, 0.28), 2, 0.03), grad("grey_l", "white", 0.75, 1.3), body_w)
    for sx in (-1, 1):  # бёдра задних лап (мышцы)
        eb.add(ico(1.0, (sx * 0.18, 0.5, 0.86), (0.13, 0.22, 0.25), 1, 0.03, (0.3, 0, 0)), grad("grey", "white_d", 0.6, 1.1), "Thigh_" + ("L" if sx > 0 else "R"))
    # шея
    eb.add(limb((0, -0.55, 1.12), (0, -0.86, 1.36), 0.21, 0.17, 8), solid("white"), neck_w)
    # ---------------- грива: слоистые пряди вокруг шеи, загривка и груди
    for layer in range(3):
        n = 22 - layer * 4
        for i in range(n):
            a = i * 6.283 / n + layer * 0.3 + rng.uniform(-0.08, 0.08)
            cy = -0.78 + layer * 0.17
            cz = 1.3 - layer * 0.08
            rr = 0.27 + layer * 0.06
            base = Vector((math.cos(a) * rr, cy, cz + math.sin(a) * rr * 0.95))
            out = Vector((math.cos(a), 0, math.sin(a))).normalized()
            length = rng.uniform(0.26, 0.42) + layer * 0.05
            tip = base + out * length * 0.45 + Vector((0, length * 0.8, 0)) + Vector((0, 0, -0.12 if math.sin(a) < 0.2 else 0.05))
            eb.add(feather(base, tip, rng.uniform(0.12, 0.17), 0.45), solid(WHITE()), neck_w if layer == 0 else "Chest")
    for i in range(14):  # «манишка» — длинные пряди вниз с груди
        x = -0.26 + i * 0.04 + rng.uniform(-0.01, 0.01)
        base = Vector((x, -0.72 + abs(x) * 0.3, 1.02 - abs(x) * 0.3))
        tip = base + Vector((x * 0.3, 0.12, -rng.uniform(0.35, 0.5)))
        eb.add(feather(base, tip, 0.11, 0.45), solid(WHITE()), "Chest")
    for i in range(9):  # пряди вдоль спины до хвоста
        t = i / 8
        base = Vector((rng.uniform(-0.06, 0.06), -0.3 + 0.95 * t, 1.33 - 0.08 * t))
        eb.add(feather(base, base + Vector((0, 0.3, 0.08)), 0.1, 0.35), solid(WHITE()), body_w)
    for i in range(8):  # пряди на животе (свисают)
        y = -0.15 + i * 0.07
        for sx in (-1, 1):
            base = Vector((sx * 0.14, y, 0.8))
            eb.add(feather(base, base + Vector((sx * 0.05, 0.06, -0.16)), 0.06, 0.35), solid("grey_l"), body_w)
    # ---------------- голова
    H = "Head"
    eb.add(ico(1.0, (0, -0.94, 1.43), (0.21, 0.24, 0.18), 2, 0.03), grad("white_d", "white_l", 1.28, 1.62), H)
    for sx in (-1, 1):  # нахмуренные брови
        eb.add(ico(1.0, (sx * 0.09, -1.1, 1.52), (0.09, 0.05, 0.035), 1, 0.02, (0.3, 0, -sx * 0.45)), solid("white_l"), H)
        eb.add(ico(1.0, (sx * 0.098, -1.13, 1.47), (0.045, 0.02, 0.024), 1, 0.0, (0, 0, -sx * 0.35)), solid("eye", 0), H, "M_Glow_Eye")
    sn = limb((0, -1.06, 1.38), (0, -1.38, 1.31), 0.11, 0.07, 6)
    for v in sn.verts:
        v.co.x *= 1.1
    eb.add(sn, grad("grey_l", "white_l", 1.25, 1.45), H)
    eb.add(ico(1.0, (0, -1.39, 1.34), (0.055, 0.05, 0.042), 1), solid("nose"), H)
    for sx in (-1, 1):  # оскал: красные дёсны и зубы сверху
        eb.add(box((0.03, 0.26, 0.04), (sx * 0.075, -1.22, 1.29), (0.2, 0, 0)), solid("gum"), H)
        eb.add(feather((sx * 0.07, -1.3, 1.28), (sx * 0.072, -1.31, 1.18), 0.022, 1.0), solid("teeth"), H)   # клык
        for k in range(4):
            y = -1.25 + k * 0.05
            eb.add(feather((sx * 0.078, y, 1.28), (sx * 0.078, y, 1.23), 0.014, 1.0, 3), solid("teeth"), H)
    eb.add(box((0.14, 0.22, 0.03), (0, -1.2, 1.29), (0.2, 0, 0)), solid("mouth"), H)
    for sx in (-1, 1):  # большие уши
        base = Vector((sx * 0.13, -0.86, 1.56))
        eb.add(feather(base, base + Vector((sx * 0.1, 0.1, 0.3)), 0.12, 0.45), solid("white"), H)
        eb.add(feather(base + Vector((0, -0.02, 0.02)), base + Vector((sx * 0.08, 0.06, 0.24)), 0.07, 0.4), solid("ear_in"), H)
        for k in range(4):  # бакенбарды — пряди со щёк назад
            b0 = Vector((sx * 0.17, -1.02 + k * 0.05, 1.37 - k * 0.03))
            eb.add(feather(b0, b0 + Vector((sx * 0.16, 0.22, -0.05)), 0.07, 0.35), solid(WHITE()), H)
    for k in range(5):  # хохол на макушке
        b0 = Vector((rng.uniform(-0.08, 0.08), -0.98 + k * 0.05, 1.58))
        eb.add(feather(b0, b0 + Vector((0, 0.18, 0.12)), 0.08, 0.35), solid(WHITE()), H)
    # нижняя челюсть: приоткрыта, зубы, бородка
    J = "Jaw"
    jw = limb((0, -1.04, 1.27), (0, -1.33, 1.21), 0.08, 0.05, 6)
    for v in jw.verts:
        v.co.x *= 1.05
    eb.add(jw, solid("grey_l"), J)
    for sx in (-1, 1):
        eb.add(box((0.025, 0.22, 0.03), (sx * 0.06, -1.2, 1.25), (0.2, 0, 0)), solid("gum"), J)
        eb.add(feather((sx * 0.06, -1.29, 1.24), (sx * 0.062, -1.3, 1.31), 0.018, 1.0), solid("teeth"), J)
    for k in range(4):
        b0 = Vector((-0.04 + k * 0.025, -1.18, 1.2))
        eb.add(feather(b0, b0 + Vector((0, 0.04, -0.14)), 0.03, 0.4), solid("white_l"), J)
    # ---------------- лапы: серые, с пучками шерсти у запястий и скакательных суставов, кремовые когти
    def paw(eb, center, bone, s_):
        eb.add(ico(1.0, center, (0.14, 0.16, 0.07), 1, 0.03), solid("grey"), bone)
        for k in range(4):
            dx = (k - 1.5) * 0.068
            t0 = center + Vector((dx, -0.11 + abs(k - 1.5) * 0.025, 0.0))
            eb.add(ico(1.0, t0, (0.045, 0.06, 0.05), 1), solid("grey_d"), bone)
            eb.add(feather(t0 + Vector((0, -0.04, 0.01)), t0 + Vector((0, -0.17, -0.06)), 0.038, 0.8), grad("claw_d", "claw", 0.0, 0.1), bone)

    def tuft(eb, center, bone, n=7, r=0.1):
        for k in range(n):
            a = k * 6.283 / n + rng.uniform(-0.2, 0.2)
            out = Vector((math.cos(a), math.sin(a) * 0.8, 0))
            base = center + out * r
            eb.add(feather(base, base + out * 0.09 + Vector((0, 0.03, -0.19)), 0.08, 0.45), solid(rng.choice(["grey_l", "white_d"])), bone)

    for sx, s in ((1, "L"), (-1, "R")):
        sh = Vector((sx * 0.2, -0.48, 1.0))
        el = Vector((sx * 0.21, -0.44, 0.58))
        wr = Vector((sx * 0.21, -0.5, 0.18))
        eb.add(ico(1.0, sh.lerp(el, 0.35), (0.14, 0.18, 0.24), 1, 0.03), grad("grey", "white_d", 0.6, 1.1), "FrontUpper_" + s)
        eb.add(limb(sh, el, 0.17, 0.12, 7), grad("grey", "grey_l", 0.5, 1.0), "FrontUpper_" + s)
        eb.add(limb(el, wr, 0.11, 0.09, 7), grad("grey_d", "grey", 0.15, 0.6), "FrontLower_" + s)
        tuft(eb, wr + Vector((0, 0, 0.06)), "FrontLower_" + s, 8, 0.12)
        eb.add(limb(wr, wr + Vector((0, -0.1, -0.12)), 0.09, 0.09, 6), solid("grey_d"), "FrontPaw_" + s)
        paw(eb, wr + Vector((0, -0.14, -0.13)), "FrontPaw_" + s, s)
        # задние
        hip = Vector((sx * 0.2, 0.5, 0.98))
        knee = Vector((sx * 0.22, 0.33, 0.55))
        hock = Vector((sx * 0.22, 0.6, 0.28))
        ball = Vector((sx * 0.22, 0.55, 0.07))
        eb.add(limb(hip, knee, 0.19, 0.13, 7), grad("grey", "grey_l", 0.5, 1.0), "Thigh_" + s)
        eb.add(limb(knee, hock, 0.115, 0.09, 7), grad("grey_d", "grey", 0.25, 0.6), "Shin_" + s)
        tuft(eb, hock + Vector((0, 0.02, 0.02)), "Shin_" + s, 7, 0.1)
        eb.add(limb(hock, ball, 0.09, 0.085, 6), solid("grey_d"), "Foot_" + s)
        paw(eb, ball + Vector((0, -0.05, -0.02)), "Paw_" + s, s)
    # ---------------- хвост: пушистый, загнут вверх, пряди назад
    pts = [Vector((0, 0.7, 1.12)), Vector((0, 1.0, 1.28)), Vector((0, 1.28, 1.28)), Vector((0, 1.48, 1.12))]
    radii = [0.08, 0.14, 0.15, 0.08]
    tb = ["Tail1", "Tail2", "Tail3"]
    for k in range(3):
        a, b = pts[k], pts[k + 1]
        d = (b - a).normalized()
        side = d.cross(Vector((1, 0, 0))).normalized()
        for j in range(3):
            t = (j + 0.5) / 3
            c = a.lerp(b, t)
            r = radii[k] + (radii[k + 1] - radii[k]) * t
            eb.add(ico(r, c, (1.0, 1.2, 1.0), 1, 0.05), solid("white"), tb[k])
            for i in range(6):
                ang = i * 6.283 / 6 + j * 0.5 + rng.uniform(-0.2, 0.2)
                radial = (Vector((1, 0, 0)) * math.cos(ang) + side * math.sin(ang)).normalized()
                base = c + radial * r * 0.6
                tip = base + radial * r * rng.uniform(0.9, 1.4) + d * rng.uniform(0.15, 0.24)
                eb.add(feather(base, tip, r * 0.6, 0.4), solid(WHITE()), tb[k])
    eb.add(feather(pts[-1], pts[-1] + Vector((0, 0.22, -0.12)), 0.1, 0.5), solid("white_l"), "Tail3")

    mesh = eb.build("Wolf_Mesh", coll)
    arm = bpy.data.armatures.new("WolfRig")
    rig = bpy.data.objects.new("WolfRig", arm)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = [
        ("Root", (0, 0, 0), (0, 0, 0.3), None),
        ("Hips", (0, 0.5, 1.0), (0, 0.1, 1.02), "Root"),
        ("Spine", (0, 0.1, 1.02), (0, -0.3, 1.05), "Hips"),
        ("Chest", (0, -0.3, 1.05), (0, -0.6, 1.12), "Spine"),
        ("Neck", (0, -0.6, 1.12), (0, -0.86, 1.36), "Chest"),
        ("Head", (0, -0.86, 1.36), (0, -1.3, 1.36), "Neck"),
        ("Jaw", (0, -1.02, 1.28), (0, -1.33, 1.2), "Head"),
        ("Tail1", (0, 0.7, 1.12), (0, 1.0, 1.28), "Hips"),
        ("Tail2", (0, 1.0, 1.28), (0, 1.28, 1.28), "Tail1"),
        ("Tail3", (0, 1.28, 1.28), (0, 1.48, 1.12), "Tail2"),
    ]
    for sx, s in ((1, "L"), (-1, "R")):
        bones += [
            ("FrontUpper_" + s, (sx * 0.2, -0.48, 1.0), (sx * 0.21, -0.44, 0.58), "Chest"),
            ("FrontLower_" + s, (sx * 0.21, -0.44, 0.58), (sx * 0.21, -0.5, 0.18), "FrontUpper_" + s),
            ("FrontPaw_" + s, (sx * 0.21, -0.5, 0.18), (sx * 0.21, -0.68, 0.04), "FrontLower_" + s),
            ("Thigh_" + s, (sx * 0.2, 0.5, 0.98), (sx * 0.22, 0.33, 0.55), "Hips"),
            ("Shin_" + s, (sx * 0.22, 0.33, 0.55), (sx * 0.22, 0.6, 0.28), "Thigh_" + s),
            ("Foot_" + s, (sx * 0.22, 0.6, 0.28), (sx * 0.22, 0.55, 0.07), "Shin_" + s),
            ("Paw_" + s, (sx * 0.22, 0.55, 0.07), (sx * 0.22, 0.38, 0.04), "Foot_" + s),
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
         "FrontUpper_L", "FrontLower_L", "FrontPaw_L", "FrontUpper_R", "FrontLower_R", "FrontPaw_R",
         "Thigh_L", "Shin_L", "Foot_L", "Paw_L", "Thigh_R", "Shin_R", "Foot_R", "Paw_R"]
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


def front(s, up, low, paw=0.0):
    """Передняя лапа: вперёд = поворот вокруг X со знаком минус (кости смотрят вниз)."""
    return [("rot", "FrontUpper_" + s, X, up), ("rot", "FrontLower_" + s, X, low), ("rot", "FrontPaw_" + s, X, paw)]


def hind(s, thigh, shin, foot=0.0, paw=0.0):
    return [("rot", "Thigh_" + s, X, thigh), ("rot", "Shin_" + s, X, shin), ("rot", "Foot_" + s, X, foot), ("rot", "Paw_" + s, X, paw)]


def tail(a, b=0.0):
    return [("rot", "Tail1", Z, a), ("rot", "Tail2", Z, a * 1.2), ("rot", "Tail3", Z, a * 1.3),
            ("rot", "Tail1", X, b), ("rot", "Tail2", X, b * 0.8), ("rot", "Tail3", X, b * 0.6)]


def animate(rig):
    # покой: стоит в боевой стойке, дышит, рычит (челюсть), хвост покачивается
    bake_action(rig, "Idle-loop", [
        (1, tail(0.15) + [("rot", "Jaw", X, 0.05)]),
        (11, tail(0.0, 0.05) + [("mov", "Root", (0, 0, -0.015)), ("rot", "Chest", X, 0.03), ("rot", "Jaw", X, 0.14), ("rot", "Head", Z, 0.06)]),
        (21, tail(-0.15) + [("rot", "Jaw", X, 0.05)]),
        (31, tail(0.0, 0.05) + [("mov", "Root", (0, 0, -0.015)), ("rot", "Chest", X, 0.03), ("rot", "Jaw", X, 0.14), ("rot", "Head", Z, -0.06)]),
        (41, tail(0.15) + [("rot", "Jaw", X, 0.05)]),
    ])
    # галоп: вытянулся (передние вперёд, задние назад) — собрался (передние назад, задние под себя)
    ext = front("L", -0.75, 0.2, 0.3) + front("R", -0.6, 0.15, 0.25) + hind("L", 0.7, -0.2, 0.3) + hind("R", 0.6, -0.15, 0.25)
    gat = front("L", 0.6, -0.5, -0.4) + front("R", 0.5, -0.45, -0.35) + hind("L", -0.6, 0.6, -0.3) + hind("R", -0.5, 0.55, -0.25)
    mid1 = front("L", -0.1, -0.6, -0.2) + front("R", 0.0, -0.5, -0.2) + hind("L", 0.2, 0.3, 0.0) + hind("R", 0.1, 0.25, 0.0)
    mid2 = front("L", 0.2, 0.0, 0.0) + front("R", 0.3, 0.0, 0.0) + hind("L", -0.2, 0.3, -0.1) + hind("R", -0.1, 0.25, -0.1)
    bake_action(rig, "Move-loop", [
        (1, ext + tail(0.0, -0.35) + [("rot", "Neck", X, 0.2), ("mov", "Root", (0, 0, 0.1)), ("rot", "Jaw", X, 0.12)]),
        (5, mid1 + tail(0.05, -0.25) + [("rot", "Neck", X, 0.1), ("mov", "Root", (0, 0, 0.02)), ("rot", "Chest", X, -0.08)]),
        (9, gat + tail(0.0, -0.15) + [("rot", "Neck", X, 0.05), ("mov", "Root", (0, 0, -0.04)), ("rot", "Chest", X, 0.1),
                                       ("rot", "Hips", X, -0.08)]),
        (13, mid2 + tail(-0.05, -0.25) + [("rot", "Neck", X, 0.1), ("mov", "Root", (0, 0, 0.04))]),
        (17, ext + tail(0.0, -0.35) + [("rot", "Neck", X, 0.2), ("mov", "Root", (0, 0, 0.1)), ("rot", "Jaw", X, 0.12)]),
    ])
    # атака: присел — прыжок вперёд с распахнутой пастью — укус (кадр 12) — назад в стойку
    bake_action(rig, "Attack", [
        (1, []),
        (7, [("mov", "Root", (0, 0.25, -0.12)), ("rot", "Neck", X, 0.15), ("rot", "Jaw", X, 0.1)]
         + front("L", 0.3, -0.3) + front("R", 0.3, -0.3) + hind("L", -0.3, 0.4, -0.2) + hind("R", -0.3, 0.4, -0.2) + tail(0.0, 0.2)),
        (10, [("mov", "Root", (0, -0.55, 0.18)), ("rot", "Neck", X, 0.25), ("rot", "Head", X, -0.15), ("rot", "Jaw", X, 0.6)]
         + front("L", -0.9, 0.3) + front("R", -0.8, 0.3) + hind("L", 0.7, -0.2, 0.3) + hind("R", 0.6, -0.2, 0.3) + tail(0.0, -0.3)),
        (12, [("mov", "Root", (0, -0.8, 0.0)), ("rot", "Neck", X, 0.2), ("rot", "Head", X, 0.1), ("rot", "Jaw", X, 0.0)]
         + front("L", -0.5, 0.2) + front("R", -0.4, 0.2) + hind("L", 0.4, -0.1) + hind("R", 0.35, -0.1) + tail(0.2, -0.1)),
        (15, [("mov", "Root", (0, -0.75, 0.0)), ("rot", "Head", Z, 0.25), ("rot", "Jaw", X, 0.05)]      # треплет добычу
         + front("L", -0.3, 0.1) + front("R", -0.3, 0.1) + tail(-0.2)),
        (21, []),
    ])
    bake_action(rig, "Hit", [
        (1, []),
        (4, [("mov", "Root", (0, 0.25, 0.04)), ("rot", "Neck", X, -0.35), ("rot", "Head", Z, 0.3), ("rot", "Jaw", X, 0.4)]
         + front("L", 0.3, 0.0) + front("R", 0.3, 0.0) + tail(0.0, 0.4)),
        (11, []),
    ])
    # гибель: взвивается и заваливается на бок
    bake_action(rig, "Death", [
        (1, []),
        (8, [("rot", "Root", X, -0.25), ("mov", "Root", (0, 0.15, 0.05)), ("rot", "Neck", X, -0.4), ("rot", "Jaw", X, 0.5)]
         + front("L", -0.5, 0.4) + front("R", -0.4, 0.4) + tail(0.0, 0.3)),
        (20, [("rot", "Root", Y, 1.0), ("mov", "Root", (-0.3, 0.0, 0.1)), ("rot", "Neck", X, 0.2), ("rot", "Jaw", X, 0.4)]
         + front("L", -0.3, 0.3) + front("R", 0.2, 0.2) + hind("L", 0.3, -0.2) + hind("R", -0.2, 0.2) + tail(0.3, 0.2)),
        (30, [("rot", "Root", Y, 1.5), ("mov", "Root", (-0.55, 0.0, 0.22)), ("rot", "Neck", X, 0.3), ("rot", "Head", Y, 0.2),
              ("rot", "Jaw", X, 0.25)] + front("L", -0.4, 0.4) + front("R", 0.3, 0.3) + hind("L", 0.4, -0.3) + hind("R", -0.3, 0.3)
         + tail(0.35, 0.3)),
    ])


coll = bpy.data.collections.new("Wolf")
scene.collection.children.link(coll)
rig, mesh = build_wolf(coll)
animate(rig)
for t in rig.animation_data.nla_tracks:
    t.mute = False
bpy.context.view_layer.update()
for o in bpy.context.view_layer.objects:
    o.select_set(False)
rig.select_set(True); mesh.select_set(True)
bpy.context.view_layer.objects.active = rig
kw = dict(filepath=os.path.join(OUT, "Godot", "Wolf.glb"), export_format="GLB", use_selection=True, export_yup=True,
          export_apply=False, export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True,
          export_def_bones=False, export_reset_pose_bones=True, export_lights=False, export_cameras=False)
try:
    bpy.ops.export_scene.gltf(export_vertex_color="MATERIAL", **kw)
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
scene.frame_start, scene.frame_end = 1, 41
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Enemies", "Wolf.blend"))
print("WOLF verts", len(mesh.data.vertices), "tris", sum(len(p.vertices) - 2 for p in mesh.data.polygons))
