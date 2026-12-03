"""
Storangel — враги подземелья «Сад Забвения». Тот же стиль, что у локаций: фасетные формы,
цвет в вершинах по ролям палитры, свечение отдельными материалами.

  Shade  («Тень»)            — призрак в капюшоне с когтями, ближний бой: замах и рывок.
  Keeper («Хранитель чаши»)  — ожившая статуя с моста: держит чашу с зелёным огнём и бросает
                               из неё огненные сгустки издалека.

Оба парят над землёй (ног нет). Риг простой: Root, Body, Chest, Head, Hem (подол),
Arm_L/Fore_L, Arm_R/Fore_R (+ Bowl у Хранителя). Персонаж смотрит вдоль −Y (в Godot — вдоль +Z).
Анимации: Idle-loop, Move-loop, Attack, Hit, Death (30 к/с), каждая — своя NLA-дорожка;
экспорт в режиме NLA_TRACKS, чтобы в .glb врага попадали только его дорожки.

Запуск в открытом Blender 5.x:
    exec(open(r"<папка>/build_enemies.py", encoding="utf-8").read(), {"OUT_DIR": r"<папка>"})
Результат: <папка>/Godot/Shade.glb, Keeper.glb и <папка>/Enemies/Enemies.blend.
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

rng = random.Random(7)

PALETTE = {
    "shade_dark": "#15123a", "shade_mid": "#2e2670", "shade_light": "#5a4cb8", "shade_hem": "#8f80e6",
    "void": "#070614", "claw": "#e6e0ff", "skin_ghost": "#a79ce6",
    "statue_dark": "#23226a", "statue_light": "#5b52cc",
    "gold_dark": "#9a6418", "gold_light": "#f5c851",
    "royal_dark": "#1e2a86", "royal_light": "#3f55d0",
    "mask": "#f2d27a", "cloth": "#eee8f4",
    "eye": "#d9ff5e", "glow_green": "#62ffb4", "spirit": "#b7a6ff",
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
    return lambda cen, n: jit(mul(mix(c0, c1, (cen.z - z0) / max(1e-6, z1 - z0)), 1 + top * max(0.0, n.z) - 0.08 * max(0.0, -n.z)), amt)


def solid(h, amt=0.04):
    c = lin(h)
    return lambda cen, n: jit(mul(c, 1 + 0.1 * max(0.0, n.z) - 0.1 * max(0.0, -n.z)), amt)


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


def spike(base, tip, r=0.04, segs=4):
    """Конус от base к tip."""
    base, tip = Vector(base), Vector(tip)
    d = tip - base
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=True, segments=segs, radius1=r, radius2=0.0, depth=d.length,
                          matrix=Matrix.Translation(base) @ q.to_matrix().to_4x4() @ Matrix.Translation((0, 0, d.length / 2)))
    return bm


def limb(a, b, r1, r2, segs=6):
    a, b = Vector(a), Vector(b)
    d = b - a
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=d.length,
                          matrix=Matrix.Translation(a) @ q.to_matrix().to_4x4() @ Matrix.Translation((0, 0, d.length / 2)))
    return bm


class EB:
    """Сборщик меша персонажа: цвет по граням + веса костей по вершинам."""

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
scene = bpy.context.scene
scene.render.fps = 30
make_mat("M_Stylized")
make_mat("M_Glow_Eye", "#d9ff5e", 6.0)
make_mat("M_Glow_Green", "#5dffb0", 5.0)
make_mat("M_Glow_Spirit", "#b7a6ff", 3.0)


def hem_w(z0, z1, upper="Body"):
    """Подол: выше z1 — Body, ниже z0 — Hem, между — плавно."""
    def f(co):
        t = max(0.0, min(1.0, (co.z - z0) / (z1 - z0)))
        return {upper: t, "Hem": 1 - t}
    return f


def make_rig(name, bones, coll):
    arm = bpy.data.armatures.new(name + "Rig")
    ob = bpy.data.objects.new(name + "Rig", arm)
    coll.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for bn, head, tail, parent in bones:
        eb = arm.edit_bones.new(bn)
        eb.head, eb.tail = Vector(head), Vector(tail)
        eb.roll = 0.0
        if parent:
            eb.parent = arm.edit_bones[parent]
            eb.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return ob


def bind(mesh, rig):
    mesh.parent = rig
    md = mesh.modifiers.new("Armature", "ARMATURE")
    md.object = rig


# ================================================================ SHADE
def build_shade(coll):
    eb = EB()
    # мантия: конус с рваным подолом
    bm = bmesh.new()
    segs, rings = 12, 6
    top_z, bot_z = 1.32, 0.32
    verts = []
    for j in range(rings + 1):
        t = j / rings
        z = top_z + (bot_z - top_z) * t
        r = 0.27 + 0.33 * (t ** 0.8)
        row = []
        for i in range(segs):
            a = i * 6.283 / segs
            zz = z - (0.16 if (j == rings and i % 2 == 0) else 0.0)
            rr = r * (1.0 + (0.08 if j == rings and i % 2 else 0))
            row.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr * 0.9, zz)))
        verts.append(row)
    for j in range(rings):
        for i in range(segs):
            bm.faces.new([verts[j][i], verts[j][(i + 1) % segs], verts[j + 1][(i + 1) % segs], verts[j + 1][i]])
    bm.faces.new(verts[0][::-1])
    bm.faces.new(verts[rings])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    robe = grad("shade_dark", "shade_light", 0.2, 1.35, 0.05, 0.1)
    eb.add(bm, lambda c, n: jit(lin("shade_hem"), 0.05) if c.z < 0.42 else robe(c, n), hem_w(0.5, 0.95))
    # плечи и грудь
    eb.add(ico(0.32, (0, 0.02, 1.33), (1.15, 0.85, 0.6), 1, 0.06), grad("shade_mid", "shade_light", 1.15, 1.5), "Chest")
    # капюшон: вытянут назад-вверх, спереди — тёмный провал
    hood = ico(0.29, (0, 0.03, 1.62), (0.95, 1.05, 1.15), 1, 0.05)
    for v in hood.verts:
        if v.co.y > 0.1 and v.co.z > 1.65:
            v.co.y += 0.12; v.co.z += 0.1
    eb.add(hood, grad("shade_mid", "shade_light", 1.4, 1.95), "Head")
    eb.add(ico(0.2, (0, -0.21, 1.6), (0.95, 0.45, 1.05), 1), solid("void", 0.0), "Head")
    for sx in (-1, 1):
        eb.add(ico(0.045, (sx * 0.075, -0.305, 1.62), (1.0, 0.5, 1.6), 0), solid("eye", 0), "Head", "M_Glow_Eye")
    # рваные ленты за спиной
    for k, x in enumerate((-0.18, 0.0, 0.2)):
        tip_z = 0.35 + 0.1 * k
        bm = bmesh.new()
        p = [bm.verts.new(v) for v in [(x - 0.08, 0.22, 1.3), (x + 0.08, 0.22, 1.3), (x + 0.03, 0.42, tip_z), (x - 0.04, 0.4, tip_z + 0.05)]]
        p2 = [bm.verts.new((v.co.x, v.co.y + 0.03, v.co.z)) for v in p]
        bm.faces.new(p); bm.faces.new(p2[::-1])
        for i in range(4):
            bm.faces.new([p[i], p[(i + 1) % 4], p2[(i + 1) % 4], p2[i]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        eb.add(bm, grad("shade_dark", "shade_hem", 0.3, 1.3), hem_w(0.55, 1.1))
    # руки: широкий рукав + тонкое призрачное предплечье + когти
    for sx, s in ((1, "L"), (-1, "R")):
        sh, el, wr = Vector((sx * 0.3, 0, 1.38)), Vector((sx * 0.55, -0.06, 1.06)), Vector((sx * 0.72, -0.28, 0.84))
        eb.add(limb(sh, el, 0.11, 0.16, 7), grad("shade_mid", "shade_light", 0.9, 1.45), "Arm_" + s)
        eb.add(limb(el, wr, 0.06, 0.045, 6), solid("skin_ghost"), "Fore_" + s)
        for k in range(3):
            a = (k - 1) * 0.45
            d = (wr - el).normalized()
            side = Vector((-d.y, d.x, 0)).normalized()
            tip = wr + d * 0.28 + side * math.sin(a) * 0.12 + Vector((0, 0, -0.06 * abs(k - 1)))
            eb.add(spike(wr + side * math.sin(a) * 0.04, tip, 0.03), solid("claw"), "Fore_" + s)
    # призрачные огоньки по подолу
    for i in range(6):
        a = i * 6.283 / 6 + 0.3
        eb.add(ico(0.05, (math.cos(a) * 0.55, math.sin(a) * 0.5, 0.2), (1, 1, 1.6), 0), solid("spirit", 0), "Hem", "M_Glow_Spirit")
    mesh = eb.build("Shade_Mesh", coll)
    rig = make_rig("Shade", [
        ("Root", (0, 0, 0), (0, 0, 0.3), None),
        ("Body", (0, 0, 0.4), (0, 0, 1.15), "Root"),
        ("Chest", (0, 0, 1.15), (0, 0, 1.45), "Body"),
        ("Head", (0, 0, 1.45), (0, 0, 1.9), "Chest"),
        ("Hem", (0, 0, 0.95), (0, 0, 0.3), "Body"),
        ("Arm_L", (0.3, 0, 1.38), (0.55, -0.06, 1.06), "Chest"),
        ("Fore_L", (0.55, -0.06, 1.06), (0.72, -0.28, 0.84), "Arm_L"),
        ("Arm_R", (-0.3, 0, 1.38), (-0.55, -0.06, 1.06), "Chest"),
        ("Fore_R", (-0.55, -0.06, 1.06), (-0.72, -0.28, 0.84), "Arm_R"),
    ], coll)
    bind(mesh, rig)
    return rig, mesh


# ================================================================ KEEPER
def build_keeper(coll):
    eb = EB()
    S = ("statue_dark", "statue_light")
    bm = cyl(0.72, 0.36, 1.25, 12, (0, 0, 0.32))
    robe = grad(*S, 0.3, 1.6, 0.04, 0.12)
    eb.add(bm, robe, hem_w(0.55, 1.05))
    eb.add(cyl(0.76, 0.74, 0.12, 12, (0, 0, 0.3)), solid("gold_light"), "Hem")      # золотая кайма подола
    eb.add(box((0.14, 0.08, 1.1), (0, -0.56, 0.95), (-0.28, 0, 0)), solid("gold_light"), hem_w(0.55, 1.05))  # полоса спереди
    # мантия-пелерина на плечах
    eb.add(ico(0.45, (0, 0.03, 1.55), (1.15, 0.9, 0.5), 1, 0.05), grad(*S, 1.35, 1.8), "Chest")
    eb.add(cyl(0.5, 0.5, 0.06, 12, (0, 0.03, 1.4)), solid("gold_light"), "Chest")
    # капюшон с гребнем-веером (как у статуй на мосту)
    eb.add(ico(0.3, (0, 0.02, 1.9), (0.95, 1.0, 1.15), 1, 0.04), grad(*S, 1.7, 2.2), "Head")
    eb.add(ico(0.21, (0, -0.235, 1.88), (0.95, 0.4, 1.1), 1), solid("void", 0.0), "Head")
    eb.add(ico(0.17, (0, -0.265, 1.88), (0.95, 0.35, 1.15), 1), solid("mask"), "Head")  # золотая маска
    for sx in (-1, 1):
        eb.add(box((0.08, 0.04, 0.025), (sx * 0.065, -0.33, 1.9), (0, 0, sx * 0.2)), solid("glow_green", 0), "Head", "M_Glow_Green")
    for i in range(7):
        a = -1.2 + i * 0.4
        eb.add(box((0.05, 0.42, 0.11), (math.sin(a) * 0.22, 0.12, 2.12 + math.cos(a) * 0.15), (0.0, 0.0, a)), grad(*S, 1.9, 2.4), "Head")
    # руки держат чашу перед собой
    bowl_c = Vector((0, -0.6, 1.16))
    for sx, s in ((1, "L"), (-1, "R")):
        sh, el, wr = Vector((sx * 0.4, 0, 1.6)), Vector((sx * 0.5, -0.24, 1.26)), Vector((sx * 0.24, -0.52, 1.14))
        eb.add(limb(sh, el, 0.13, 0.17, 7), grad(*S, 1.1, 1.7), "Arm_" + s)
        eb.add(limb(el, wr, 0.08, 0.065, 6), solid("statue_light"), "Fore_" + s)
        eb.add(ico(0.075, wr, (1, 1, 0.8), 0), solid("mask"), "Fore_" + s)
    # чаша с зелёным огнём
    eb.add(cyl(0.12, 0.3, 0.2, 10, bowl_c + Vector((0, 0, -0.1))), solid("royal_dark"), "Bowl")
    eb.add(cyl(0.31, 0.31, 0.05, 10, bowl_c + Vector((0, 0, 0.09))), solid("gold_light"), "Bowl")
    for i in range(6):
        a = i * 1.047
        h = rng.uniform(0.25, 0.45)
        eb.add(spike(bowl_c + Vector((math.cos(a) * 0.11, math.sin(a) * 0.11, 0.1)), bowl_c + Vector((math.cos(a) * 0.05, math.sin(a) * 0.05, 0.1 + h)), 0.07),
               solid("glow_green", 0), "Bowl", "M_Glow_Green")
    for i in range(5):
        a = i * 6.283 / 5
        eb.add(ico(0.06, (math.cos(a) * 0.68, math.sin(a) * 0.6, 0.18), (1, 1, 1.5), 0), solid("glow_green", 0), "Hem", "M_Glow_Green")
    mesh = eb.build("Keeper_Mesh", coll)
    rig = make_rig("Keeper", [
        ("Root", (0, 0, 0), (0, 0, 0.3), None),
        ("Body", (0, 0, 0.4), (0, 0, 1.4), "Root"),
        ("Chest", (0, 0, 1.4), (0, 0, 1.72), "Body"),
        ("Head", (0, 0, 1.72), (0, 0, 2.25), "Chest"),
        ("Hem", (0, 0, 1.05), (0, 0, 0.3), "Body"),
        ("Arm_L", (0.4, 0, 1.6), (0.5, -0.24, 1.26), "Chest"),
        ("Fore_L", (0.5, -0.24, 1.26), (0.24, -0.52, 1.14), "Arm_L"),
        ("Arm_R", (-0.4, 0, 1.6), (-0.5, -0.24, 1.26), "Chest"),
        ("Fore_R", (-0.5, -0.24, 1.26), (-0.24, -0.52, 1.14), "Arm_R"),
        ("Bowl", tuple(bowl_c), tuple(bowl_c + Vector((0, 0, 0.3))), "Chest"),
    ], coll)
    bind(mesh, rig)
    return rig, mesh


# ================================================================ ANIMATION
def rest_reset(rig):
    for pb in rig.pose.bones:
        pb.rotation_quaternion = Quaternion()
        pb.location = Vector()
        pb.scale = Vector((1, 1, 1))
    bpy.context.view_layer.update()


def rw(rig, bone, axis, angle):
    """Повернуть кость вокруг оси (в координатах рига), проходящей через её начало."""
    pb = rig.pose.bones[bone]
    h = pb.head.copy()
    R = Matrix.Rotation(angle, 4, axis)
    pb.matrix = Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()


def mv(rig, bone, offset):
    pb = rig.pose.bones[bone]
    pb.matrix = Matrix.Translation(Vector(offset)) @ pb.matrix
    bpy.context.view_layer.update()


def sc(rig, bone, s):
    pb = rig.pose.bones[bone]
    pb.scale = Vector(s)
    bpy.context.view_layer.update()


ORDER = ["Root", "Body", "Hem", "Chest", "Head", "Arm_L", "Fore_L", "Arm_R", "Fore_R", "Bowl"]


def bake_action(rig, name, keys):
    """keys: [(кадр, [(операция, кость, ...), ...])]. Позы считаются без действия на риге,
    потом записываются ключами в новое действие (иначе пересчёт анимации портит позу)."""
    rig.animation_data_create()
    rig.animation_data.action = None
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    poses = []
    for frame, ops in keys:
        rest_reset(rig)
        ops = sorted(ops, key=lambda o: ORDER.index(o[1]) if o[1] in ORDER else 99)
        for op in ops:
            if op[0] == "rot":
                rw(rig, op[1], op[2], op[3])
            elif op[0] == "mov":
                mv(rig, op[1], op[2])
            elif op[0] == "scl":
                sc(rig, op[1], op[2])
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


X, Y, Z = "X", "Y", "Z"


def shade_anims(rig):
    # вперёд = −Y; наклон вперёд = поворот вокруг X на +угол; подол назад = +угол
    bake_action(rig, "Idle-loop", [
        (1, [("rot", "Hem", X, 0.08), ("rot", "Arm_L", Y, 0.05), ("rot", "Arm_R", Y, -0.05)]),
        (13, [("mov", "Root", (0, 0, 0.07)), ("rot", "Hem", X, -0.05), ("rot", "Head", Z, 0.06)]),
        (25, [("mov", "Root", (0, 0, 0.1)), ("rot", "Hem", X, -0.1), ("rot", "Arm_L", Y, -0.08), ("rot", "Arm_R", Y, 0.08)]),
        (37, [("mov", "Root", (0, 0, 0.04)), ("rot", "Hem", X, 0.02), ("rot", "Head", Z, -0.06)]),
        (49, [("rot", "Hem", X, 0.08), ("rot", "Arm_L", Y, 0.05), ("rot", "Arm_R", Y, -0.05)]),
    ])
    lean = [("rot", "Body", X, 0.32), ("rot", "Head", X, -0.2), ("rot", "Arm_L", X, -0.5), ("rot", "Arm_R", X, -0.5)]
    bake_action(rig, "Move-loop", [
        (1, lean + [("rot", "Hem", X, 0.45), ("mov", "Root", (0, 0, 0.05))]),
        (10, lean + [("rot", "Hem", X, 0.62), ("mov", "Root", (0, 0, 0.12)), ("rot", "Hem", Z, 0.08)]),
        (19, lean + [("rot", "Hem", X, 0.45), ("mov", "Root", (0, 0, 0.05)), ("rot", "Hem", Z, -0.08)]),
        (25, lean + [("rot", "Hem", X, 0.45), ("mov", "Root", (0, 0, 0.05))]),
    ])
    bake_action(rig, "Attack", [
        (1, []),
        (9, [("rot", "Body", X, -0.3), ("rot", "Head", X, 0.15), ("rot", "Hem", X, -0.2),
             ("rot", "Arm_L", Y, -1.1), ("rot", "Arm_R", Y, 1.1), ("rot", "Arm_L", X, 0.4), ("rot", "Arm_R", X, 0.4),
             ("rot", "Fore_L", Y, -0.6), ("rot", "Fore_R", Y, 0.6), ("mov", "Root", (0, 0.15, 0.12))]),
        (13, [("rot", "Body", X, 0.55), ("rot", "Head", X, -0.25), ("rot", "Hem", X, 0.6),
              ("rot", "Arm_L", X, -1.2), ("rot", "Arm_R", X, -1.2), ("rot", "Arm_L", Z, -0.5), ("rot", "Arm_R", Z, 0.5),
              ("mov", "Root", (0, -0.7, 0.05))]),
        (17, [("rot", "Body", X, 0.45), ("rot", "Hem", X, 0.45), ("rot", "Arm_L", X, -1.0), ("rot", "Arm_R", X, -1.0),
              ("rot", "Arm_L", Z, -0.85), ("rot", "Arm_R", Z, 0.85), ("mov", "Root", (0, -0.75, 0.0))]),
        (25, []),
    ])
    bake_action(rig, "Hit", [
        (1, []),
        (4, [("rot", "Body", X, -0.45), ("rot", "Head", X, -0.3), ("rot", "Hem", X, -0.35), ("mov", "Root", (0, 0.25, 0.05)),
             ("rot", "Arm_L", Y, -0.4), ("rot", "Arm_R", Y, 0.4)]),
        (10, []),
    ])
    bake_action(rig, "Death", [
        (1, []),
        (6, [("rot", "Body", X, -0.5), ("rot", "Head", X, -0.4), ("rot", "Arm_L", Y, -0.8), ("rot", "Arm_R", Y, 0.8),
             ("mov", "Root", (0, 0.2, 0.15))]),
        (20, [("rot", "Body", X, 0.9), ("rot", "Head", X, 0.6), ("rot", "Hem", X, -0.6), ("mov", "Root", (0, 0, -0.35)),
              ("rot", "Arm_L", Y, 0.6), ("rot", "Arm_R", Y, -0.6), ("scl", "Hem", (1.3, 0.6, 1.3))]),
        (30, [("rot", "Body", X, 1.0), ("rot", "Head", X, 0.7), ("rot", "Hem", X, -0.7), ("mov", "Root", (0, 0, -0.4)),
              ("rot", "Arm_L", Y, 0.7), ("rot", "Arm_R", Y, -0.7), ("scl", "Hem", (1.35, 0.55, 1.35))]),
    ])


def keeper_anims(rig):
    bake_action(rig, "Idle-loop", [
        (1, [("rot", "Hem", X, 0.05)]),
        (16, [("mov", "Root", (0, 0, 0.06)), ("rot", "Hem", X, -0.04), ("rot", "Head", Z, 0.05), ("mov", "Bowl", (0, 0, 0.03))]),
        (31, [("mov", "Root", (0, 0, 0.09)), ("rot", "Hem", X, -0.07)]),
        (46, [("mov", "Root", (0, 0, 0.04)), ("rot", "Head", Z, -0.05), ("mov", "Bowl", (0, 0, -0.02))]),
        (61, [("rot", "Hem", X, 0.05)]),
    ])
    lean = [("rot", "Body", X, 0.18), ("rot", "Head", X, -0.1)]
    bake_action(rig, "Move-loop", [
        (1, lean + [("rot", "Hem", X, 0.3), ("mov", "Root", (0, 0, 0.04))]),
        (16, lean + [("rot", "Hem", X, 0.42), ("mov", "Root", (0, 0, 0.1)), ("rot", "Hem", Z, 0.06)]),
        (31, lean + [("rot", "Hem", X, 0.3), ("mov", "Root", (0, 0, 0.04))]),
    ])
    up = [("rot", "Body", X, -0.25), ("rot", "Head", X, 0.2), ("rot", "Arm_L", X, -1.3), ("rot", "Arm_R", X, -1.3),
          ("mov", "Bowl", (0, 0.0, 0.8)), ("rot", "Hem", X, -0.15)]
    bake_action(rig, "Attack", [
        (1, []),
        (12, up),
        (15, up + [("mov", "Root", (0, 0, 0.08))]),
        (18, [("rot", "Body", X, 0.3), ("rot", "Head", X, -0.15), ("rot", "Arm_L", X, -0.5), ("rot", "Arm_R", X, -0.5),
              ("mov", "Bowl", (0, -0.15, 0.25)), ("rot", "Hem", X, 0.35), ("mov", "Root", (0, -0.2, 0))]),
        (24, [("rot", "Body", X, 0.15), ("rot", "Arm_L", X, -0.2), ("rot", "Arm_R", X, -0.2), ("mov", "Bowl", (0, -0.05, 0.1)),
              ("rot", "Hem", X, 0.2)]),
        (34, []),
    ])
    bake_action(rig, "Hit", [
        (1, []),
        (4, [("rot", "Body", X, -0.35), ("rot", "Head", X, -0.25), ("rot", "Hem", X, -0.25), ("mov", "Root", (0, 0.2, 0.04))]),
        (11, []),
    ])
    bake_action(rig, "Death", [
        (1, []),
        (7, [("rot", "Body", X, -0.45), ("rot", "Head", X, -0.35), ("mov", "Bowl", (0, 0.2, 0.4)), ("mov", "Root", (0, 0.15, 0.1))]),
        (22, [("rot", "Body", X, 0.8), ("rot", "Head", X, 0.5), ("rot", "Hem", X, -0.5), ("mov", "Root", (0, 0, -0.4)),
              ("mov", "Bowl", (0, -0.3, -0.7)), ("rot", "Arm_L", X, 0.8), ("rot", "Arm_R", X, 0.8), ("scl", "Hem", (1.3, 0.6, 1.3))]),
        (32, [("rot", "Body", X, 0.9), ("rot", "Head", X, 0.6), ("rot", "Hem", X, -0.6), ("mov", "Root", (0, 0, -0.45)),
              ("mov", "Bowl", (0, -0.35, -0.85)), ("rot", "Arm_L", X, 0.9), ("rot", "Arm_R", X, 0.9), ("scl", "Hem", (1.35, 0.55, 1.35))]),
    ])


# ================================================================ BUILD + EXPORT
def export_char(rig, mesh, path):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True); mesh.select_set(True)
    bpy.context.view_layer.objects.active = rig
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
              export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True,
              export_def_bones=False, export_reset_pose_bones=True, export_lights=False, export_cameras=False)
    try:
        bpy.ops.export_scene.gltf(export_vertex_color="MATERIAL", **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)


results = {}
for name, builder, anims, x in (("Shade", build_shade, shade_anims, -1.5), ("Keeper", build_keeper, keeper_anims, 1.5)):
    coll = bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    rig, mesh = builder(coll)
    anims(rig)
    for t in rig.animation_data.nla_tracks:
        t.mute = False
    export_char(rig, mesh, os.path.join(OUT, "Godot", name + ".glb"))
    # имена в .glb уже записаны; в .blend переименовываем, чтобы у следующего врага были те же имена без «.001»
    for tr in rig.animation_data.nla_tracks:
        for st in tr.strips:
            if st.action and not st.action.name.startswith(name + "_"):
                st.action.name = name + "_" + st.action.name
    rig.location.x = x
    results[name] = {"verts": len(mesh.data.vertices), "tris": sum(len(p.vertices) - 2 for p in mesh.data.polygons)}

scene.frame_start, scene.frame_end = 1, 60
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Enemies", "Enemies.blend"))
print("ENEMIES", results)
