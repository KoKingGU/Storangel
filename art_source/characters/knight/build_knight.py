"""Рыцарь — второй персонаж игрока (по листу персонажа от Art).

Строит модель процедурно в Blender на скелете демоницы (те же кости и те же анимации Idle / Walk / Run),
сохраняет KnightCharacter.blend и экспортирует assets/characters/knight/KnightCharacter.glb.

Запуск (Blender 5.3 или модуль bpy 5.3):
    blender -b --python art_source/characters/knight/build_knight.py
    python3 art_source/characters/knight/build_knight.py      # если установлен pip-пакет bpy

Что берётся у демоницы (art_source/characters/demon/DemonCharacter.blend):
- скелет CharacterRig (кости крыльев и хвоста убраны, добавлены плащ Cape1-3, табард TabardF,
  меч в руке SwordHand и меч в ножнах SwordSheath);
- анимации Idle-loop / Walk-loop / Run-loop (бег — та же Mixamo Running);
- голова и глаза из тела Body (всё остальное тело закрыто доспехом);
- веса костей: каждый кусок доспеха получает веса от ближайшей точки тела демоницы.
Поверх анимаций добавлены ключи плаща (развевается назад на бегу) и табарда (уходит вперёд
вместе с ногой, чтобы бедро не протыкало ткань).
"""
import math
import os
import sys

import bpy  # bpy первым: в pip-модуле bmesh доступен только после него
import bmesh
from mathutils import Euler, Matrix, Vector, interpolate

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DEMON_BLEND = os.path.join(REPO, "art_source", "characters", "demon", "DemonCharacter.blend")
OUT_BLEND = os.path.join(HERE, "KnightCharacter.blend")
OUT_GLB = os.path.join(REPO, "assets", "characters", "knight", "KnightCharacter.glb")

bpy.ops.wm.open_mainfile(filepath=DEMON_BLEND)


# ---------------------------------------------------------------- материалы
def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


PALETTE = {  # sRGB, как в листе персонажа
    "Steel": "c9cdd8",
    "SteelDark": "8e93a6",
    "Gold": "d9a443",
    "Cape": "d0a03a",
    "CapeLight": "f0cd68",
    "Navy": "3e4f87",
    "Cream": "e7e1d2",
    "Leather": "6e4328",
    "LeatherDark": "3f2b1f",
    "Hair": "c9c7da",
    "Skin": "f3d6c2",
    "Eye": "45465a",
    "EyeWhite": "f2f2f2",
}
ORDER = list(PALETTE.keys())
MATS = {}
for name, hexcol in PALETTE.items():
    rgb = [srgb_to_lin(int(hexcol[i:i + 2], 16) / 255.0) for i in (0, 2, 4)]
    m = bpy.data.materials.new("K_" + name)
    m.diffuse_color = (*rgb, 1.0)
    m.use_backface_culling = False
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.8
    MATS[name] = m


def M(name):
    return ORDER.index(name)


# ---------------------------------------------------------------- скелет
demon_rig = bpy.data.objects["CharacterRig"]
demon_body = bpy.data.objects["Body"]
demon_eyes = bpy.data.objects["Eyes"]

coll = bpy.data.collections.new("Knight")
bpy.context.scene.collection.children.link(coll)

rig = demon_rig.copy()
rig.data = demon_rig.data.copy()
rig.animation_data_clear()
coll.objects.link(rig)

bpy.context.view_layer.objects.active = rig
for o in bpy.context.view_layer.objects:
    o.select_set(False)
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
eb = rig.data.edit_bones
for b in list(eb):
    if b.name.startswith(("LeftWing", "RightWing", "Tail")):
        eb.remove(b)


def add_bone(name, head, tail, parent, connect=False):
    b = eb.new(name)
    b.head, b.tail = Vector(head), Vector(tail)
    b.roll = 0.0
    b.parent = eb[parent]
    b.use_connect = connect
    return b


add_bone("Cape1", (0, 0.07, 1.39), (0, 0.13, 0.98), "Chest")
add_bone("Cape2", (0, 0.13, 0.98), (0, 0.20, 0.58), "Cape1", True)
add_bone("Cape3", (0, 0.20, 0.58), (0, 0.27, 0.16), "Cape2", True)
add_bone("TabardF", (0, -0.115, 0.93), (0, -0.125, 0.42), "Hips")
# Меч в руке и меч в ножнах — на своих костях; ненужный в анимации сжат в точку (масштаб 0):
# на бегу меч в ножнах, в стойке, при ходьбе и ударах — в руке.
add_bone("SwordHand", (-0.715, 0.0, 1.375), (-0.79, 0.0, 1.375), "RightHand")
add_bone("SwordSheath", (0.21, -0.03, 0.96), (0.217, 0.02, 0.874), "Hips")
bpy.ops.object.mode_set(mode="OBJECT")

# ---------------------------------------------------------------- веса от тела демоницы
# Тело демоницы берём в позе покоя (T-поза): иначе closest_point_on_mesh ищет по телу,
# согнутому текущей анимацией (Idle, руки опущены), и предплечья/перчатки рыцаря получают
# веса плеча — локти тогда не сгибаются.
demon_rig.data.pose_position = "REST"
bpy.context.view_layer.update()
SRC_W = []
gnames = {g.index: g.name for g in demon_body.vertex_groups}
for v in demon_body.data.vertices:
    SRC_W.append({gnames[g.group]: g.weight for g in v.groups if g.weight > 0.0})


def body_weights(co, allowed=None):
    ok, loc, _n, idx = demon_body.closest_point_on_mesh(co)
    poly = demon_body.data.polygons[idx]
    coords = [demon_body.data.vertices[i].co for i in poly.vertices]
    ws = interpolate.poly_3d_calc(coords, loc)
    acc = {}
    for vi, w in zip(poly.vertices, ws):
        for g, gw in SRC_W[vi].items():
            if allowed is None or g in allowed:
                acc[g] = acc.get(g, 0.0) + gw * w
    return acc


def normalize(d, keep=4):
    items = sorted(((k, v) for k, v in d.items() if v > 1e-4), key=lambda kv: -kv[1])[:keep]
    s = sum(v for _, v in items)
    return {k: v / s for k, v in items} if s > 0 else {}


def W_transfer(allowed=None):
    def f(co):
        w = normalize(body_weights(co, allowed))
        if not w and allowed:
            w = normalize(body_weights(co, None))
        return w
    return f


def W_rigid(d):
    return lambda co: d


def smooth01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def W_cape(co):
    z = co.z
    w = {}
    # Chest сверху -> Cape1 -> Cape2 -> Cape3 вниз, мягкие переходы на стыках костей.
    a = smooth01((1.40 - z) / 0.12)
    b = smooth01((1.02 - z) / 0.12)
    c = smooth01((0.62 - z) / 0.12)
    w["Chest"] = 1.0 - a
    w["Cape1"] = a * (1.0 - b)
    w["Cape2"] = b * (1.0 - c)
    w["Cape3"] = c
    return normalize(w)


def W_tabard(co):
    t = smooth01((0.93 - co.z) / 0.14)
    return normalize({"Hips": 1.0 - t, "TabardF": t})


def W_skirt(side):
    leg = side_name(side, "UpperLeg")

    def f(co):
        t = smooth01((0.92 - co.z) / 0.12)
        return normalize({"Hips": 1.0 - t, leg: t})
    return f


def side_name(side, bone):
    return ("Left" if side > 0 else "Right") + bone


PIECES = []


def piece(name, weight_fn):
    """Декоратор: функция строит геометрию в bmesh, weight_fn(co) -> {кость: вес}."""
    def deco(build):
        PIECES.append((name, build, weight_fn))
        return build
    return deco


# ---------------------------------------------------------------- геометрия
def ring(c, u, v, n, prof=None, phase=0.0):
    pts = []
    for i in range(n):
        t = phase + 2 * math.pi * i / n
        k = prof[i] if prof else 1.0
        pts.append(Vector(c) + Vector(u) * math.cos(t) * k + Vector(v) * math.sin(t) * k)
    return pts


def loft(bm, rings, mat, caps=True, closed=True):
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    seg = n if closed else n - 1
    for a, b in zip(vs, vs[1:]):
        for i in range(seg):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = mat
    if caps and closed:
        for f in (bm.faces.new(list(reversed(vs[0]))), bm.faces.new(vs[-1])):
            f.material_index = mat
    return vs


def tube_z(bm, specs, mat, n=8, cx=0.0, cy=0.0, prof=None, phase=0.0):
    """specs: [(z, rx, ry, dx, dy)] — кольца вдоль вертикали."""
    rings = []
    for s in specs:
        z, rx, ry = s[0], s[1], s[2]
        dx = s[3] if len(s) > 3 else 0.0
        dy = s[4] if len(s) > 4 else 0.0
        rings.append(ring((cx + dx, cy + dy, z), (0, -ry, 0), (rx, 0, 0), n, prof, phase))
    return loft(bm, rings, mat)


def tube_x(bm, specs, mat, n=8, cy=0.0, cz=1.38, side=1):
    """specs: [(x, ry, rz)] — кольца вдоль руки (T-поза, рука по оси X)."""
    rings = []
    for x, ry, rz, *rest in specs:
        dz = rest[0] if rest else 0.0
        rings.append(ring((side * x, cy, cz + dz), (0, ry, 0), (0, 0, rz), n))
    if side < 0:
        rings = rings  # порядок колец не важен — нормали пересчитываются
    return loft(bm, rings, mat)


def tube_path(bm, pts, radii, mat, n=6, flat=1.0):
    """Трубка по ломаной pts (для ножен, рукояти, пальцев)."""
    rings = []
    for i, p in enumerate(pts):
        p = Vector(p)
        d = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
        up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        u = d.cross(up).normalized()
        v = d.cross(u).normalized()
        rings.append(ring(p, u * radii[i], v * radii[i] * flat, n))
    return loft(bm, rings, mat)


def ellipsoid(bm, c, r, mat, seg=8, rings_n=6, zmin=-1.0, zmax=1.0, rot=None, phase=0.0):
    """Эллипсоид (или его часть по «широте»: zmin/zmax от -1 до 1)."""
    rot = rot or Matrix.Identity(3)
    lat0, lat1 = math.asin(zmin), math.asin(zmax)
    rows = []
    for k in range(rings_n + 1):
        lat = lat0 + (lat1 - lat0) * k / rings_n
        rr = math.cos(lat)
        pts = []
        for i in range(seg):
            t = phase + 2 * math.pi * i / seg
            p = Vector((math.cos(t) * rr * r[0], math.sin(t) * rr * r[1], math.sin(lat) * r[2]))
            pts.append(Vector(c) + rot @ p)
        rows.append(pts)
    vs = loft(bm, rows, mat, caps=False)
    for row, need in ((vs[0], zmin > -0.999), (vs[-1], zmax < 0.999)):
        f = bm.faces.new(row if row is vs[-1] else list(reversed(row)))
        f.material_index = mat
    return vs


def box(bm, c, size, mat, rot=None):
    rot = rot or Matrix.Identity(3)
    hx, hy, hz = (s / 2 for s in size)
    corners = [Vector((sx * hx, sy * hy, sz * hz)) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    vs = [bm.verts.new(Vector(c) + rot @ p) for p in corners]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        f = bm.faces.new([vs[i] for i in q])
        f.material_index = mat


def rotz(deg):
    return Matrix.Rotation(math.radians(deg), 3, "Z")


def rotx(deg):
    return Matrix.Rotation(math.radians(deg), 3, "X")


def roty(deg):
    return Matrix.Rotation(math.radians(deg), 3, "Y")


# ---- голова и волосы -------------------------------------------------------
HEAD_C = Vector((0.0, 0.002, 1.565))
TORSO_BONES = {"Hips", "Spine", "Chest", "Neck", "LeftShoulder", "RightShoulder"}


@piece("Hair", W_rigid({"Head": 1.0}))
def build_hair(bm):
    hm = M("Hair")
    # «Шапка» волос: верх эллипсоида над головой.
    ellipsoid(bm, HEAD_C + Vector((0, 0.008, 0.012)), (0.097, 0.108, 0.108), hm, seg=12, rings_n=5,
              zmin=0.32, zmax=1.0, phase=math.pi / 12)
    # Пряди: (азимут° — 0 спереди, по часовой к левому плечу; высота°; длина; наклон вниз 0..1; ширина)
    strands = []
    for az, ln in ((-38, 0.05), (-20, 0.058), (-2, 0.062), (16, 0.056), (34, 0.05)):   # чёлка над глазами
        strands.append((az, 24, ln, 0.6, 0.04))
    for az in (-28, -10, 8, 26):                          # второй ряд чёлки
        strands.append((az, 42, 0.06, 0.55, 0.045))
    for s in (1, -1):                                     # пряди у висков до подбородка
        strands.append((s * 72, 18, 0.11, 0.97, 0.036))
        strands.append((s * 90, 18, 0.12, 0.95, 0.042))
        strands.append((s * 110, 20, 0.12, 0.9, 0.046))
        strands.append((s * 132, 20, 0.12, 0.85, 0.05))
    for az in (152, 171, 189, 208):                       # затылок
        strands.append((az, 18, 0.13, 0.85, 0.055))
    for az in (140, 180, 220):
        strands.append((az, 42, 0.09, 0.55, 0.055))
    for az in (-150, -100, 100, 150):                     # небольшие вихры сверху, назад
        strands.append((az, 58, 0.05, 0.35, 0.045))
    rx, ry, rz = 0.097, 0.108, 0.108
    for az, el, ln, droop, wd in strands:
        a, e = math.radians(az), math.radians(el)
        n = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        base = HEAD_C + Vector((0, 0.008, 0.012)) + Vector((n.x * rx, n.y * ry, n.z * rz)) * 0.95
        horiz = Vector((n.x, n.y, 0)).normalized() if abs(n.z) < 0.999 else Vector((0, 1, 0))
        tang = Vector((0, 0, 1)).cross(horiz).normalized()
        down = (horiz * (1.0 - droop) * 0.9 + Vector((0, 0, -1)) * droop + n * 0.25).normalized()
        tip = base + down * ln + horiz * 0.012
        th = n.normalized() * 0.018
        quad = [bm.verts.new(base + tang * wd), bm.verts.new(base + th),
                bm.verts.new(base - tang * wd), bm.verts.new(base - th)]
        t = bm.verts.new(tip)
        for i in range(4):
            f = bm.faces.new((quad[i], quad[(i + 1) % 4], t))
            f.material_index = hm
        f = bm.faces.new(list(reversed(quad)))
        f.material_index = hm


# ---- торс ---------------------------------------------------------------
@piece("Collar", W_transfer({"Neck", "Chest", "Head"}))
def build_collar(bm):
    tube_z(bm, [(1.37, 0.085, 0.082, 0, 0.005), (1.43, 0.074, 0.074, 0, 0.004), (1.485, 0.072, 0.074, 0, 0.006)],
           M("Navy"), n=10)
    tube_z(bm, [(1.475, 0.080, 0.082, 0, 0.006), (1.50, 0.082, 0.084, 0, 0.007)], M("Gold"), n=10)


@piece("Breastplate", W_transfer(TORSO_BONES))
def build_breastplate(bm):
    n = 12
    ridge = [1.13 if i == 0 else (1.04 if i in (1, n - 1) else 1.0) for i in range(n)]
    tube_z(bm, [(0.97, 0.128, 0.098, 0, 0.004), (1.06, 0.13, 0.103, 0, 0.004), (1.17, 0.142, 0.11, 0, 0.002),
                (1.28, 0.158, 0.112, 0, 0.0), (1.36, 0.16, 0.1, 0, 0.004), (1.41, 0.118, 0.082, 0, 0.006)],
           M("Steel"), n=n, prof=ridge)
    # Пластины живота (полосы потемнее) и золотой кант горловины.
    tube_z(bm, [(1.0, 0.132, 0.104, 0, 0.004), (1.04, 0.135, 0.108, 0, 0.004)], M("SteelDark"), n=n, prof=ridge)
    tube_z(bm, [(1.395, 0.13, 0.091, 0, 0.006), (1.415, 0.122, 0.087, 0, 0.006)], M("Gold"), n=n, prof=ridge)
    # Золотой знак-ромб на груди и шевроны.
    box(bm, (0, -0.124, 1.26), (0.034, 0.012, 0.034), M("Gold"), rotx(0) @ roty(45))
    for s in (1, -1):
        box(bm, (s * 0.055, -0.116, 1.31), (0.085, 0.01, 0.012), M("Gold"), rotz(s * -16) @ roty(s * 28))


@piece("Pauldrons", lambda co: normalize(
    {side_name(1 if co.x > 0 else -1, "UpperArm"): 0.55 if abs(co.x) < 0.25 else 1.0,
     side_name(1 if co.x > 0 else -1, "Shoulder"): 0.45 if abs(co.x) < 0.25 else 0.0}))
def build_pauldrons(bm):
    for s in (1, -1):
        tilt = roty(-s * 12)
        ellipsoid(bm, (s * 0.205, 0.0, 1.392), (0.088, 0.092, 0.088), M("Steel"), seg=10, rings_n=4,
                  zmin=-0.45, zmax=1.0, rot=tilt)
        ellipsoid(bm, (s * 0.205, 0.0, 1.392), (0.094, 0.098, 0.05), M("Gold"), seg=10, rings_n=1,
                  zmin=-0.5, zmax=-0.2, rot=tilt)
        ellipsoid(bm, (s * 0.275, 0.0, 1.383), (0.06, 0.084, 0.072), M("Steel"), seg=10, rings_n=3,
                  zmin=-0.4, zmax=1.0, rot=roty(-s * 18))
        ellipsoid(bm, (s * 0.33, 0.0, 1.38), (0.05, 0.075, 0.064), M("SteelDark"), seg=10, rings_n=3,
                  zmin=-0.4, zmax=1.0, rot=roty(-s * 22))
        for dy in (-0.05, 0.05):
            ellipsoid(bm, (s * 0.21, dy, 1.465), (0.012, 0.012, 0.012), M("Gold"), seg=6, rings_n=3)


def build_arm(bm, s):
    tube_x(bm, [(0.14, 0.05, 0.05), (0.30, 0.048, 0.048), (0.43, 0.044, 0.044)], M("LeatherDark"), n=8, side=s)
    ellipsoid(bm, (s * 0.43, 0.0, 1.382), (0.045, 0.058, 0.055), M("Steel"), seg=8, rings_n=4)
    ellipsoid(bm, (s * 0.43, 0.06, 1.382), (0.016, 0.012, 0.016), M("Gold"), seg=6, rings_n=3)
    tube_x(bm, [(0.45, 0.05, 0.05), (0.54, 0.053, 0.051), (0.60, 0.05, 0.048), (0.615, 0.062, 0.058),
                (0.63, 0.062, 0.058)], M("Steel"), n=8, side=s)
    tube_x(bm, [(0.612, 0.064, 0.06), (0.622, 0.064, 0.06)], M("Gold"), n=8, side=s)
    # Перчатка: ладонь сплюснута по вертикали (ладони вниз в T-позе), большой палец вперёд.
    tube_x(bm, [(0.625, 0.042, 0.036), (0.68, 0.052, 0.032), (0.745, 0.054, 0.028), (0.80, 0.042, 0.02)],
           M("Leather"), n=8, side=s)
    tube_path(bm, [(s * 0.665, -0.035, 1.372), (s * 0.70, -0.065, 1.366), (s * 0.73, -0.078, 1.362)],
              [0.018, 0.016, 0.012], M("Leather"), n=6)


@piece("ArmL", W_transfer({"LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand"}))
def build_arm_l(bm):
    build_arm(bm, 1)


@piece("ArmR", W_transfer({"RightShoulder", "RightUpperArm", "RightLowerArm", "RightHand"}))
def build_arm_r(bm):
    build_arm(bm, -1)


@piece("Pelvis", W_transfer({"Hips", "Spine", "LeftUpperLeg", "RightUpperLeg"}))
def build_pelvis(bm):
    tube_z(bm, [(0.80, 0.15, 0.095), (0.88, 0.152, 0.104), (0.98, 0.13, 0.1)], M("Cream"), n=12)


@piece("Belts", W_rigid({"Hips": 1.0}))
def build_belts(bm):
    def band(zc, h, rx, ry, mat, tilt=0.0, n=16, th=0.012):
        R = roty(tilt)
        outer_lo = [R @ p for p in ring((0, 0.004, -h / 2), (0, -ry, 0), (rx, 0, 0), n)]
        outer_hi = [R @ p for p in ring((0, 0.004, h / 2), (0, -ry, 0), (rx, 0, 0), n)]
        inner_hi = [R @ p for p in ring((0, 0.004, h / 2), (0, -(ry - th), 0), (rx - th, 0, 0), n)]
        inner_lo = [R @ p for p in ring((0, 0.004, -h / 2), (0, -(ry - th), 0), (rx - th, 0, 0), n)]
        off = Vector((0, 0, zc))
        loft(bm, [[p + off for p in r] for r in (outer_lo, outer_hi, inner_hi, inner_lo, outer_lo)], mat,
             caps=False)
    band(0.965, 0.045, 0.142, 0.113, M("Leather"))
    band(0.905, 0.04, 0.16, 0.12, M("LeatherDark"), tilt=7.0)
    box(bm, (0, -0.121, 0.965), (0.048, 0.016, 0.05), M("Gold"))
    box(bm, (0, -0.128, 0.965), (0.022, 0.008, 0.024), M("Leather"))
    box(bm, (0.02, -0.128, 0.902), (0.036, 0.014, 0.036), M("Gold"), roty(7))
    for s in (1, -1):  # сумки на бёдрах
        rot = rotz(s * 38)
        c = Vector((s * 0.13, -0.085, 0.9))
        box(bm, c, (0.075, 0.045, 0.085), M("Leather"), rot)
        box(bm, c + rot @ Vector((0, -0.026, 0.022)), (0.08, 0.012, 0.045), M("LeatherDark"), rot)
        box(bm, c + rot @ Vector((0, -0.034, 0.008)), (0.014, 0.008, 0.014), M("Gold"), rot)
        # Сумка сзади-сбоку
        rot2 = rotz(s * 125)
        c2 = Vector((s * 0.14, 0.07, 0.9))
        box(bm, c2, (0.07, 0.04, 0.075), M("Leather"), rot2)
        box(bm, c2 + rot2 @ Vector((0, -0.024, 0.02)), (0.074, 0.01, 0.04), M("LeatherDark"), rot2)


@piece("Tabard", W_tabard)
def build_tabard(bm):
    # Синий табард спереди: от пояса до колен, внизу острый «хвост».
    rows = [(0.94, 0.082, -0.118), (0.80, 0.08, -0.122), (0.62, 0.077, -0.124), (0.45, 0.075, -0.126)]
    front, back = [], []
    for z, w, y in rows:
        front.append([Vector((-w, y, z)), Vector((0, y - 0.004, z)), Vector((w, y, z))])
        back.append([Vector((-w, y + 0.012, z)), Vector((0, y + 0.008, z)), Vector((w, y + 0.012, z))])
    tip_f = Vector((0, -0.127, 0.37))
    tip_b = Vector((0, -0.115, 0.37))
    nav = M("Navy")
    for layer, tip, flip in ((front, tip_f, False), (back, tip_b, True)):
        vs = [[bm.verts.new(p) for p in r] for r in layer]
        for a, b in zip(vs, vs[1:]):
            for i in range(2):
                q = [a[i], a[i + 1], b[i + 1], b[i]]
                f = bm.faces.new(list(reversed(q)) if flip else q)
                f.material_index = nav
        tv = bm.verts.new(tip)
        last = vs[-1]
        for i in range(2):
            tri = [last[i], last[i + 1], tv]
            f = bm.faces.new(list(reversed(tri)) if flip else tri)
            f.material_index = nav
    # Светлая кайма снизу и герб-«лилия».
    st = M("Steel")
    box(bm, (0, -0.131, 0.56), (0.03, 0.006, 0.03), st, roty(45))
    for s in (1, -1):
        box(bm, (s * 0.03, -0.131, 0.545), (0.016, 0.006, 0.036), st, roty(s * 30))
    box(bm, (0, -0.131, 0.515), (0.012, 0.006, 0.04), st)
    box(bm, (0, -0.132, 0.475), (0.11, 0.006, 0.008), M("Cream"))


def build_leg(bm, s):
    cx = s * 0.092
    cr = M("Cream")
    tube_z(bm, [(0.88, 0.09, 0.09), (0.72, 0.075, 0.075, s * 0.003), (0.56, 0.06, 0.06, s * 0.006),
                (0.46, 0.054, 0.054, s * 0.007)], cr, n=8, cx=cx)
    # Наколенник
    ellipsoid(bm, (cx + s * 0.006, -0.045, 0.485), (0.05, 0.032, 0.06), M("Steel"), seg=8, rings_n=4)
    tube_path(bm, [(cx + s * 0.006, -0.07, 0.52), (cx + s * 0.006, -0.085, 0.47), (cx + s * 0.006, -0.08, 0.42)],
              [0.022, 0.02, 0.004], M("Steel"), n=4, flat=0.5)
    ellipsoid(bm, (cx + s * 0.006, -0.078, 0.5), (0.012, 0.01, 0.012), M("Gold"), seg=6, rings_n=3)
    # Поножи
    tube_z(bm, [(0.46, 0.058, 0.058), (0.36, 0.062, 0.066, 0, 0.006), (0.24, 0.054, 0.056), (0.15, 0.05, 0.05)],
           M("Steel"), n=8, cx=cx + s * 0.007, cy=-0.002)
    tube_z(bm, [(0.44, 0.062, 0.062), (0.415, 0.062, 0.062)], M("Gold"), n=8, cx=cx + s * 0.007)
    # Сапог: голенище и стопа вдоль -Y
    lt = M("Leather")
    tube_z(bm, [(0.2, 0.058, 0.058), (0.06, 0.056, 0.058)], lt, n=8, cx=cx + s * 0.008, cy=-0.003)
    rings = []
    for y, w, h, zc in ((0.06, 0.045, 0.05, 0.045), (0.0, 0.056, 0.07, 0.06), (-0.07, 0.056, 0.055, 0.04),
                        (-0.13, 0.05, 0.04, 0.028), (-0.165, 0.035, 0.026, 0.024)):
        rings.append(ring((cx + s * 0.008, y, zc), (w, 0, 0), (0, 0, h / 2 + 0.002), 8))
    loft(bm, rings, lt)
    box(bm, (cx + s * 0.008, -0.05, 0.006), (0.105, 0.22, 0.014), M("LeatherDark"))
    ellipsoid(bm, (cx + s * 0.008, -0.085, 0.06), (0.05, 0.065, 0.03), M("Steel"), seg=8, rings_n=3,
              zmin=-0.2, zmax=1.0, rot=rotx(-18))


@piece("LegL", W_transfer({"LeftUpperLeg", "LeftLowerLeg", "LeftFoot"}))
def build_leg_l(bm):
    build_leg(bm, 1)


@piece("LegR", W_transfer({"RightUpperLeg", "RightLowerLeg", "RightFoot"}))
def build_leg_r(bm):
    build_leg(bm, -1)


def build_skirt(bm, s):
    """Светлые полы камзола по бокам ноги: от пояса до колена, снизу синяя кайма."""
    cx = s * 0.095
    angs = [math.radians(a) for a in (-150, -115, -80, -45, -10, 25, 60)]

    def pt(a, z, r):
        # a: 0 = наружу от центра тела, отрицательные — вперёд
        return Vector((cx + s * math.cos(a) * r, math.sin(a) * r * 1.0, z))
    zs = [(0.93, 0.105), (0.80, 0.112), (0.66, 0.112), (0.56, 0.11)]
    rows = [[pt(a, z, r) for a in angs] for z, r in zs]
    loft(bm, rows, M("Cream"), caps=False, closed=False)
    hem = [[pt(a, 0.56, 0.111) for a in angs], [pt(a, 0.50, 0.109) for a in angs]]
    loft(bm, hem, M("Navy"), caps=False, closed=False)
    gold = [[pt(a, 0.565, 0.113) for a in angs], [pt(a, 0.545, 0.113) for a in angs]]
    loft(bm, gold, M("Gold"), caps=False, closed=False)


@piece("SkirtL", W_skirt(1))
def build_skirt_l(bm):
    build_skirt(bm, 1)


@piece("SkirtR", W_skirt(-1))
def build_skirt_r(bm):
    build_skirt(bm, -1)


CAPE_ROWS = [  # z, полуширина, глубина назад, центр y
    (1.415, 0.15, 0.088, 0.004), (1.36, 0.22, 0.125, 0.02), (1.22, 0.26, 0.15, 0.035), (1.02, 0.30, 0.18, 0.05),
    (0.80, 0.34, 0.21, 0.065), (0.58, 0.38, 0.24, 0.08), (0.36, 0.41, 0.27, 0.095), (0.24, 0.42, 0.28, 0.1),
    (0.17, 0.425, 0.285, 0.102),
]
CAPE_COLS = [math.radians(a) for a in range(-100, 101, 20)]


def cape_point(z, half_w, depth, yc, a, push=0.0):
    p = Vector((half_w * math.sin(a), yc + depth * math.cos(a), z))
    n = Vector((math.sin(a) / max(half_w, 1e-3), math.cos(a) / max(depth, 1e-3), 0)).normalized()
    return p + n * push


@piece("Cape", W_cape)
def build_cape(bm):
    rows = []
    for z, hw, dp, yc in CAPE_ROWS:
        rows.append([cape_point(z, hw, dp, yc, a) for a in CAPE_COLS])
    vs = [[bm.verts.new(p) for p in r] for r in rows]
    for ri, (a, b) in enumerate(zip(vs, vs[1:])):
        mat = M("CapeLight") if ri == len(vs) - 2 else M("Cape")
        for i in range(len(CAPE_COLS) - 1):
            f = bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
            f.material_index = mat
    # Воротник-складка сверху
    col = [cape_point(1.425, 0.155, 0.092, 0.004, a, 0.012) for a in CAPE_COLS]
    col2 = [cape_point(1.33, 0.235, 0.14, 0.022, a, 0.03) for a in CAPE_COLS]
    loft(bm, [col, col2], M("Cape"), caps=False, closed=False)
    gcol = [cape_point(1.335, 0.236, 0.141, 0.022, a, 0.031) for a in CAPE_COLS]
    gcol2 = [cape_point(1.315, 0.24, 0.143, 0.023, a, 0.031) for a in CAPE_COLS]
    loft(bm, [gcol, gcol2], M("Gold"), caps=False, closed=False)
    # Светлый крест на спине и узор у края — чуть позади ткани.
    cl = M("CapeLight")

    def P(z, a, push=0.008):
        r = interp_row(z)
        return cape_point(z, r[0], r[1], r[2], a, push)

    def strip(z0, z1, a0, a1, zsteps=1):
        n = max(1, int(abs(a1 - a0) / 0.08))
        grid = [[bm.verts.new(P(z0 + (z1 - z0) * j / zsteps, a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
                for j in range(zsteps + 1)]
        for ra, rb in zip(grid, grid[1:]):
            for i in range(n):
                f = bm.faces.new((ra[i], ra[i + 1], rb[i + 1], rb[i]))
                f.material_index = cl

    def tri(zb, zt, a, half):
        f = bm.faces.new((bm.verts.new(P(zb, a - half)), bm.verts.new(P(zb, a + half)), bm.verts.new(P(zt, a))))
        f.material_index = cl
    # Крест: длинная вертикаль, перекладина вверху, ромбы-концы.
    strip(1.2, 0.5, -0.045, 0.045, zsteps=5)
    strip(1.07, 1.02, -0.3, 0.3)
    for a in (-0.33, 0.33):
        tri(1.02, 1.07, a, 0.0)
    tri(0.5, 0.42, 0.0, 0.1)
    tri(1.2, 1.26, 0.0, 0.08)
    # Узор «языки пламени» над светлой каймой.
    for a in [x * 0.32 for x in range(-5, 6)]:
        tri(0.24, 0.36 if abs(round(a / 0.32)) % 2 == 0 else 0.31, a, 0.11)


def interp_row(z):
    rows = CAPE_ROWS
    for (z0, w0, d0, y0), (z1, w1, d1, y1) in zip(rows, rows[1:]):
        if z1 <= z <= z0:
            t = (z0 - z) / (z0 - z1)
            return (w0 + (w1 - w0) * t, d0 + (d1 - d0) * t, y0 + (y1 - y0) * t)
    return rows[-1][1:]


SHEATH_TOP = Vector((0.21, -0.03, 0.96))
SHEATH_DIR = Vector((0.07, 0.5, -0.86)).normalized()
SHEATH_LEN = 0.9


@piece("Scabbard", W_rigid({"Hips": 1.0}))
def build_scabbard(bm):
    # Ножны на левом бедре, наклонены назад. Меч в них — на бегу (SheathedSword), в остальное время пустые.
    top, d = SHEATH_TOP, SHEATH_DIR
    bot = top + d * SHEATH_LEN
    pts = [top + d * t for t in (0.0, 0.35, 0.7)] + [bot]
    tube_path(bm, pts, [0.028, 0.027, 0.025, 0.02], M("LeatherDark"), n=6, flat=0.45)
    tube_path(bm, [bot - d * 0.06, bot + d * 0.02], [0.026, 0.012], M("Steel"), n=6, flat=0.5)
    tube_path(bm, [top - d * 0.0, top + d * 0.05], [0.031, 0.031], M("Gold"), n=6, flat=0.5)


# Меч в правой руке. В T-позе кулак смотрит ладонью вниз, клинок выходит со стороны большого пальца
# под 45° к руке (вперёд-наружу), лезвия сверху и снизу (ширина клинка по Z). Как на листе персонажа:
# золотая гарда с загнутыми дужками, синий камень, кожаная рукоять.
GRIP = Vector((-0.715, 0.0, 1.375))
BLADE_LEN = 0.88
GRIP_ROT = rotz(-45)  # клинок по (-0.71, -0.71, 0)
BLADE_REST_DIR = GRIP_ROT @ Vector((0, -1, 0))


class _GripFrame:
    """Точка в системе рукояти: (x — толщина клинка, y — вдоль клинка (минус — к острию), z — ширина)."""
    def __init__(self, origin, rot):
        self.origin, self.rot = origin, rot

    def __add__(self, v):
        return self.origin + self.rot @ Vector(v)


def _sheath_rot():
    y = -SHEATH_DIR                      # минус локального Y — к острию, т.е. вниз по ножнам
    x = Vector((1, 0, 0))
    x = (x - y * x.dot(y)).normalized()  # толщина клинка — поперёк бедра
    z = x.cross(y)
    return Matrix((x, y, z)).transposed()


# Ножны: гарда лежит на устье ножен, клинок (начинается в 0.075 от рукояти) уходит внутрь.
SHEATH_ROT = _sheath_rot()
SHEATH_GRIP = SHEATH_TOP - SHEATH_DIR * 0.075


@piece("Sword", W_rigid({"SwordHand": 1.0}))
def build_sword(bm):
    build_sword_geo(bm, GRIP, GRIP_ROT)


@piece("SheathedSword", W_rigid({"SwordSheath": 1.0}))
def build_sheathed_sword(bm):
    build_sword_geo(bm, SHEATH_GRIP, SHEATH_ROT)


def build_sword_geo(bm, origin, R):
    g = _GripFrame(origin, R)
    # Клинок: ромб в сечении (рёбра по ±Z — лезвия, по ±X — долы), сужается к острию.
    st = M("Steel")
    rows = [(-0.075, 0.044, 0.010), (-0.2, 0.042, 0.010), (-0.55, 0.038, 0.009), (-0.78, 0.034, 0.008),
            (-0.88, 0.022, 0.006), (-0.075 - BLADE_LEN, 0.002, 0.002)]
    rings = []
    for y, w, t in rows:
        rings.append([g + (0, y, w), g + (t, y, 0), g + (0, y, -w), g + (-t, y, 0)])
    loft(bm, rings, st)
    # Дол (тёмная полоса) с обеих сторон клинка
    for sx in (1, -1):
        box(bm, g + (sx * 0.0085, -0.4, 0), (0.003, 0.56, 0.014), M("SteelDark"), R)
    # Гарда: золотые дужки, загнутые к клинку, синий камень в центре
    gd = M("Gold")
    tube_path(bm, [g + (0, -0.045, 0.11), g + (0, -0.07, 0.07), g + (0, -0.075, 0.0),
                   g + (0, -0.07, -0.07), g + (0, -0.045, -0.11)],
              [0.012, 0.016, 0.02, 0.016, 0.012], gd, n=6)
    box(bm, g + (0, -0.09, 0), (0.03, 0.04, 0.06), gd, R)
    for sx in (1, -1):
        ellipsoid(bm, g + (sx * 0.017, -0.08, 0), (0.008, 0.013, 0.013), M("Navy"), seg=6, rings_n=3, rot=R)
    # Рукоять (кожа) и навершие
    tube_path(bm, [g + (0, -0.055, 0), g + (0, 0.075, 0)], [0.017, 0.016], M("Leather"), n=6)
    ellipsoid(bm, g + (0, 0.1, 0), (0.024, 0.026, 0.03), gd, seg=8, rings_n=4, rot=R)
    ellipsoid(bm, g + (0, 0.124, 0), (0.01, 0.01, 0.01), M("Navy"), seg=6, rings_n=3)


# ---------------------------------------------------------------- сборка мешей
objs = []
for name, build, wfn in PIECES:
    bm = bmesh.new()
    build(bm)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    if name not in ("Cape", "Tabard") and not name.startswith("Skirt"):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("K_" + name)
    for mn in ORDER:
        me.materials.append(MATS[mn])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("K_" + name, me)
    coll.objects.link(ob)
    groups = {}
    for v in me.vertices:
        for g, w in wfn(v.co).items():
            if g not in groups:
                groups[g] = ob.vertex_groups.new(name=g)
            groups[g].add([v.index], w, "REPLACE")
    objs.append(ob)

# Голова (из тела демоницы: всё ниже шеи убрано) и глаза.
head = demon_body.copy()
head.data = demon_body.data.copy()
head.modifiers.clear()
head.parent = None
coll.objects.link(head)
bm = bmesh.new()
bm.from_mesh(head.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 1.40], context="VERTS")
bm.to_mesh(head.data)
bm.free()
head.data.materials.clear()
for mn in ORDER:
    head.data.materials.append(MATS[mn])
for p in head.data.polygons:
    p.material_index = M("Skin")
objs.append(head)

eyes = demon_eyes.copy()
eyes.data = demon_eyes.data.copy()
eyes.modifiers.clear()
eyes.parent = None
coll.objects.link(eyes)
old = [m.name for m in eyes.data.materials]
idx_map = [M("EyeWhite") if "White" in n else M("Eye") for n in old]
eye_idx = [idx_map[p.material_index] for p in eyes.data.polygons]
eyes.data.materials.clear()
for mn in ORDER:
    eyes.data.materials.append(MATS[mn])
for p, i in zip(eyes.data.polygons, eye_idx):
    p.material_index = i
objs.append(eyes)

# Удаляем демоницу и манекен — в этом файле только рыцарь.
for c in list(bpy.data.collections):
    if c.name in ("Character", "BaseMesh"):
        for o in list(c.objects):
            if o in (demon_body, demon_eyes, demon_rig):
                continue
            bpy.data.objects.remove(o, do_unlink=True)

# Объединяем всё в один меш «Knight».
bpy.context.view_layer.update()
for o in bpy.context.scene.objects:
    o.select_set(False)
main = objs[0]
with bpy.context.temp_override(active_object=main, object=main, selected_objects=objs,
                               selected_editable_objects=objs):
    bpy.ops.object.join()
main.name = "Knight"
main.data.name = "Knight"
main.parent = rig
mod = main.modifiers.new("Armature", "ARMATURE")
mod.object = rig
# Убираем пустые слоты материалов (в glTF не должно быть лишних поверхностей).
used = sorted({p.material_index for p in main.data.polygons})
remap = {old: new for new, old in enumerate(used)}
mats_used = [main.data.materials[i] for i in used]
poly_idx = [remap[p.material_index] for p in main.data.polygons]
main.data.materials.clear()  # (сбрасывает индексы материалов у граней — восстанавливаем ниже)
for m in mats_used:
    main.data.materials.append(m)
for p, i in zip(main.data.polygons, poly_idx):
    p.material_index = i

# ---------------------------------------------------------------- анимации
from bpy_extras import anim_utils  # noqa: E402

LOOPS = ["Idle-loop", "Walk-loop", "Run-loop"]
ATTACKS = ["Attack1", "Attack2", "Attack3"]
ACTIONS = LOOPS + ATTACKS
WIND = {"Idle-loop": (0.03, 0.015), "Walk-loop": (0.12, 0.04), "Run-loop": (0.3, 0.06),
        "Attack1": (0.14, 0.05), "Attack2": (0.14, 0.05), "Attack3": (0.2, 0.06)}

bpy.data.objects.remove(demon_body, do_unlink=True)
bpy.data.objects.remove(demon_eyes, do_unlink=True)
bpy.data.objects.remove(demon_rig, do_unlink=True)
rig.name = "CharacterRig"
rig.data.name = "KnightRig"

rig.animation_data_create()
rest = {b.name: b.matrix_local.to_3x3() for b in rig.data.bones}
rest_head = {b.name: b.head_local.copy() for b in rig.data.bones}
PB = rig.pose.bones
for pb in PB:
    pb.rotation_mode = "QUATERNION"


def x_rot_in_bone(bone, ang):
    Mr = rest[bone]
    return (Mr.inverted() @ Matrix.Rotation(ang, 3, "X") @ Mr).to_quaternion()


def leg_forward_angle(side):
    hips = PB["Hips"]
    thigh = PB[side + "UpperLeg"]
    d = thigh.tail - thigh.head
    hip_frame = hips.matrix.to_3x3() @ rest["Hips"].inverted()
    d = hip_frame.inverted() @ d
    return math.atan2(-d.y, -d.z)


# ---- позы через матрицы костей (в пространстве скелета: перёд -Y, верх +Z, левая сторона +X)
def upd():
    bpy.context.view_layer.update()


def delta(bone):
    """Поворот кости относительно её T-позы (в пространстве скелета)."""
    return PB[bone].matrix.to_3x3() @ rest[bone].inverted()


def set_rot(bone, R, head=None):
    pb = PB[bone]
    h = head if head is not None else pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ R.to_4x4()
    upd()


def child_base(parent, bone):
    """Кость «как в T-позе» относительно уже повёрнутого родителя."""
    return delta(parent) @ rest[bone]


def aim(R, target_dir):
    """Минимально доворачивает кость (матрица R), чтобы её ось Y смотрела в target_dir."""
    return R.col[1].normalized().rotation_difference(target_dir.normalized()).to_matrix() @ R


def euler(e):
    return Euler([math.radians(v) for v in e], "XYZ").to_matrix()


def two_bone(root, target, l1, l2, hint):
    d = target - root
    dist = max(1e-3, min(d.length, (l1 + l2) * 0.998))
    dn = d.normalized()
    cos_a = max(-1.0, min(1.0, (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)))
    a = math.acos(cos_a)
    h = hint - dn * hint.dot(dn)
    h = h.normalized() if h.length > 1e-5 else Vector((0, 0, -1))
    return root + dn * math.cos(a) * l1 + h * math.sin(a) * l1, root + dn * dist


BLADE_LOCAL = rest["RightHand"].inverted() @ BLADE_REST_DIR
HAND_Y_LOCAL = Vector((0, 1, 0))
GRIP_ANGLE = HAND_Y_LOCAL.angle(BLADE_LOCAL)  # 45°: клинок к оси кисти


def frame_from(y, b):
    """Матрица поворота по двум осям: Y кости и направлению клинка (ортогонализуется Y)."""
    y = (y - b * y.dot(b)).normalized()
    return Matrix((y, b, y.cross(b))).transposed()


def hand_with_blade(F, B):
    """Поворот кисти: клинок точно по B, ось кисти — как можно ближе к предплечью F."""
    R0 = BLADE_LOCAL.rotation_difference(B).to_matrix()
    y0 = R0 @ HAND_Y_LOCAL
    yp = y0 - B * y0.dot(B)
    fp = F - B * F.dot(B)
    if yp.length > 1e-5 and fp.length > 1e-5:
        yp, fp = yp.normalized(), fp.normalized()
        ang = math.atan2(yp.cross(fp).dot(B), yp.dot(fp))
        R0 = Matrix.Rotation(ang, 3, B) @ R0
    return R0


def pose_arm(side, wrist, hint, blade=None):
    up, lo, hand = side + "UpperArm", side + "LowerArm", side + "Hand"
    l1 = (rest_head[lo] - rest_head[up]).length
    l2 = (rest_head[hand] - rest_head[lo]).length
    root = PB[up].head.copy()
    elbow, wr = two_bone(root, wrist, l1, l2, hint)
    if blade is not None:
        # Локоть на окружности возможных положений выбираем так, чтобы кисти не пришлось сильно гнуться
        # (угол предплечье—клинок близок к хвату 45°), но и не уходить далеко от подсказки hint.
        b = blade.normalized()
        dn = (wr - root).normalized()
        c = root + dn * dn.dot(elbow - root)
        r = (elbow - c).length
        e0 = (elbow - c).normalized() if r > 1e-5 else Vector((0, 0, -1))
        e1 = dn.cross(e0)
        best = None
        for k in range(36):
            a = 2 * math.pi * k / 36
            e = c + (e0 * math.cos(a) + e1 * math.sin(a)) * r
            F = (wr - e).normalized()
            dev = abs(F.angle(b) - GRIP_ANGLE)
            score = dev + 0.5 * min(a, 2 * math.pi - a)
            if best is None or score < best[0]:
                best = (score, e)
        elbow = best[1]
    set_rot(up, aim(child_base(side + "Shoulder", up), elbow - root))
    set_rot(lo, aim(child_base(up, lo), wr - elbow))
    if blade is None:
        set_rot(hand, child_base(lo, hand))
        return
    F = (wr - elbow).normalized()
    set_rot(hand, hand_with_blade(F, blade.normalized()))


def pose_leg(side, ankle, yaw):
    up, lo, foot = side + "UpperLeg", side + "LowerLeg", side + "Foot"
    l1 = (rest_head[lo] - rest_head[up]).length
    l2 = (rest_head[foot] - rest_head[lo]).length
    root = PB[up].head.copy()
    sx = 1.0 if side == "Left" else -1.0
    hint = euler((0, 0, yaw)) @ Vector((sx * 0.25, -1, 0))
    knee, an = two_bone(root, ankle, l1, l2, hint)
    set_rot(up, aim(child_base("Hips", up), knee - root))
    set_rot(lo, aim(child_base(up, lo), an - knee))
    fdir = euler((0, 0, yaw)) @ Vector((0, -0.92, -0.39))
    set_rot(foot, aim(child_base(lo, foot), fdir))


def chest_point(side, off):
    """Точка относительно плечевого сустава в системе груди (как если бы грудь стояла прямо)."""
    return PB[side + "UpperArm"].head + delta("Chest") @ Vector(off)


def chest_dir(v):
    return delta("Chest") @ Vector(v)


def fix_quat(bone, prev):
    q = PB[bone].rotation_quaternion
    if bone in prev and prev[bone].dot(q) < 0:
        PB[bone].rotation_quaternion = -q
    prev[bone] = PB[bone].rotation_quaternion.copy()


ARM_BONES = [s + b for s in ("Left", "Right") for b in ("Shoulder", "UpperArm", "LowerArm", "Hand")]
BODY_BONES = ["Hips", "Spine", "Chest", "Neck", "Head"] + ARM_BONES + \
    [s + b for s in ("Left", "Right") for b in ("UpperLeg", "LowerLeg", "Foot")]


def lerp(a, b, t):
    return Vector(a).lerp(Vector(b), t)


def locomotion_arms(an):
    """Руки при ходьбе/беге/в стойке: левая работает в такт шагам (локоть согнут), правая держит меч
    клинком назад-вниз (на бегу) или вперёд-вниз (в стойке)."""
    act = bpy.data.actions[an]
    slot = act.slots[0]
    cb = anim_utils.action_get_channelbag_for_slot(act, slot)
    for fc in list(cb.fcurves):
        if any(('"%s"' % b) in fc.data_path for b in ARM_BONES):
            cb.fcurves.remove(fc)
    rig.animation_data.action = act
    rig.animation_data.action_slot = slot
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    # Фаза шага по ногам: s > 0 — правая нога впереди (значит левая рука впереди).
    raw = []
    for f in range(f0, f1 + 1):
        bpy.context.scene.frame_set(f)
        upd()
        raw.append(leg_forward_angle("Right") - leg_forward_angle("Left"))
    m = max(1e-3, max(abs(r) for r in raw))
    amp = {"Run-loop": 1.0, "Walk-loop": 0.7, "Idle-loop": 0.0}[an]
    prev = {}
    for k, f in enumerate(range(f0, f1 + 1)):
        bpy.context.scene.frame_set(f)
        upd()
        sph = raw[k] / m * amp
        t = (sph + 1.0) / 2.0
        for side in ("Left", "Right"):
            set_rot(side + "Shoulder", child_base("Chest", side + "Shoulder"))
        if an == "Idle-loop":
            pose_arm("Left", chest_point("Left", (0.07, -0.03, -0.43)), chest_dir((0.4, 0.6, 0.0)))
            pose_arm("Right", chest_point("Right", (-0.05, -0.17, -0.37)), chest_dir((-0.5, 0.6, -0.2)),
                     chest_dir((-0.06, -0.72, -0.69)))
        else:
            lift = math.sin(math.pi * t) * 0.03
            lw = lerp((0.06, 0.17, -0.37), (0.0, -0.21, -0.24), t) + Vector((0, 0, lift))
            pose_arm("Left", chest_point("Left", lw), chest_dir((0.3, 0.7, -0.3)))
            rw = lerp((-0.04, -0.13, -0.34), (-0.07, 0.07, -0.39), t)
            blade = lerp((-0.22, 0.62, -0.75), (-0.25, 0.78, -0.57), t).normalized()
            if an == "Walk-loop":
                blade = lerp((-0.1, -0.55, -0.83), (-0.12, -0.35, -0.93), t).normalized()
            pose_arm("Right", chest_point("Right", rw), chest_dir((-0.4, 0.6, -0.3)), chest_dir(blade))
        for b in ARM_BONES:
            fix_quat(b, prev)
            PB[b].keyframe_insert("rotation_quaternion", frame=f, group=b)


GUARD = {
    "hips": (0, 0, -0.03), "hips_rot": (0, 0, 0), "spine": (3, 0, 0), "chest": (0, 0, 0),
    "feet": {"Left": ((0.13, 0.03, 0.08), 12), "Right": ((-0.13, -0.05, 0.08), -12)},
    "Right": ((-0.22, -0.2, 0.96), (-0.5, 0.6, -0.2), (-0.06, -0.72, -0.69)),
    "Left": ((0.24, -0.04, 0.93), (0.4, 0.6, 0.0), None),
}


def P(base=GUARD, **kw):
    d = dict(base)
    d.update(kw)
    return d


# Удар 1 — рывок с горизонтальным взмахом справа налево (как в видео: замах назад, выпад, широкая дуга).
A1_KEYS = [
    (1, GUARD),
    (6, P(hips=(0, 0.05, -0.12), hips_rot=(0, 0, -22), spine=(6, 0, -15), chest=(4, 0, -22),
          feet={"Left": ((0.15, -0.18, 0.08), 15), "Right": ((-0.18, 0.22, 0.08), -35)},
          Right=((-0.42, 0.26, 1.07), (-0.3, 0.2, -1), (-0.3, 0.9, 0.3)),
          Left=((0.12, -0.4, 1.12), (0.6, 0, -0.6), None))),
    (9, P(hips=(0, -0.16, -0.2), hips_rot=(0, 0, -6), spine=(14, 0, 0), chest=(4, 0, 0),
          feet={"Left": ((0.14, 0.28, 0.1), 20), "Right": ((-0.16, -0.4, 0.08), -10)},
          Right=((-0.56, -0.24, 1.06), (-0.2, 0.5, -1), (-0.96, -0.25, 0.02)),
          Left=((0.3, 0.02, 1.0), (0.4, 0.5, -0.6), None))),
    (11, P(hips=(0, -0.28, -0.24), hips_rot=(0, 0, 14), spine=(16, 0, 10), chest=(4, 0, 10),
           feet={"Left": ((0.14, 0.28, 0.1), 20), "Right": ((-0.16, -0.4, 0.08), -10)},
           Right=((-0.05, -0.62, 1.05), (-0.3, 0.3, -1), (0.55, -0.83, 0.02)),
           Left=((0.42, 0.16, 1.1), (0, 1, 0), None))),
    (14, P(hips=(0, -0.28, -0.22), hips_rot=(0, 0, 22), spine=(14, 0, 12), chest=(4, 0, 12),
           feet={"Left": ((0.14, 0.28, 0.1), 20), "Right": ((-0.16, -0.4, 0.08), -10)},
           Right=((0.34, -0.42, 1.0), (0, 0.3, -1), (0.85, 0.45, -0.1)),
           Left=((0.4, 0.26, 1.05), (0, 1, 0), None))),
    (19, P(hips=(0, -0.2, -0.16), hips_rot=(0, 0, 25), spine=(10, 0, 8), chest=(2, 0, 8),
           feet={"Left": ((0.14, 0.22, 0.09), 18), "Right": ((-0.15, -0.32, 0.08), -10)},
           Right=((0.1, -0.4, 0.95), (-0.2, 0.5, -1), (0.4, -0.3, -0.87)),
           Left=((0.34, 0.12, 0.98), (0.3, 1, 0), None))),
    (26, GUARD),
]

# Удар 2 — присед и удар снизу вверх (вертикальная дуга перед собой), меч над головой.
A2_KEYS = [
    (1, GUARD),
    (6, P(hips=(0, 0.0, -0.32), hips_rot=(0, 0, -16), spine=(22, 0, -6), chest=(10, 0, -6),
          feet={"Left": ((0.2, -0.15, 0.08), 20), "Right": ((-0.2, 0.15, 0.08), -30)},
          Right=((-0.32, 0.12, 0.56), (-0.6, 0.3, 0), (-0.3, 0.75, -0.55)),
          Left=((0.28, -0.26, 0.76), (0.6, 0, -0.6), None))),
    (9, P(hips=(0, -0.08, -0.25), hips_rot=(0, 0, -4), spine=(16, 0, 0), chest=(6, 0, 0),
          feet={"Left": ((0.2, -0.15, 0.08), 20), "Right": ((-0.2, 0.15, 0.08), -30)},
          Right=((-0.12, -0.45, 0.62), (-0.6, 0.4, 0), (-0.02, -0.75, -0.65)),
          Left=((0.3, -0.1, 0.8), (0.6, 0.4, -0.4), None))),
    (11, P(hips=(0, -0.12, -0.03), hips_rot=(0, 0, 2), spine=(-4, 0, 0), chest=(-8, 0, 0),
           feet={"Left": ((0.16, 0.14, 0.1), 15), "Right": ((-0.15, -0.24, 0.08), -12)},
           Right=((-0.08, -0.45, 1.45), (-0.8, 0.3, 0), (-0.02, -0.45, 0.89)),
           Left=((0.36, 0.1, 1.0), (0.5, 0.6, -0.3), None))),
    (13, P(hips=(0, -0.12, 0.0), hips_rot=(0, 0, 2), spine=(-10, 0, 0), chest=(-10, 0, 0),
           feet={"Left": ((0.16, 0.14, 0.1), 15), "Right": ((-0.15, -0.24, 0.08), -12)},
           Right=((-0.1, -0.12, 1.74), (-0.8, 0, 0), (-0.02, 0.6, 0.8)),
           Left=((0.38, 0.12, 1.02), (0.5, 0.6, -0.3), None))),
    (18, P(hips=(0, -0.1, -0.04), hips_rot=(0, 0, 0), spine=(-6, 0, 0), chest=(-6, 0, 0),
           feet={"Left": ((0.16, 0.14, 0.1), 15), "Right": ((-0.15, -0.24, 0.08), -12)},
           Right=((-0.12, -0.08, 1.68), (-0.8, 0, 0), (-0.05, 0.7, 0.71)),
           Left=((0.36, 0.1, 1.0), (0.5, 0.6, -0.3), None))),
    (30, GUARD),
]


# Удар 3 (добивающий): из меча над головой — прыжок вперёд и удар сверху вниз в землю двумя руками.
OVERHEAD = P(hips=(0, -0.12, 0.0), hips_rot=(0, 0, 2), spine=(-10, 0, 0), chest=(-10, 0, 0),
             feet={"Left": ((0.16, 0.14, 0.1), 15), "Right": ((-0.15, -0.24, 0.08), -12)},
             Right=((-0.1, -0.12, 1.74), (-0.8, 0, 0), (-0.02, 0.6, 0.8)),
             Left=((0.38, 0.12, 1.02), (0.5, 0.6, -0.3), None))
A3_KEYS = [
    (1, OVERHEAD),
    (5, P(OVERHEAD, hips=(0, -0.1, 0.06), spine=(-14, 0, 0), chest=(-12, 0, 0),
          feet={"Left": ((0.15, 0.2, 0.16), 15), "Right": ((-0.15, -0.3, 0.2), -10)},
          Right=((-0.08, 0.02, 1.8), (-0.8, 0, 0), (0.0, 0.85, 0.5)),
          Left=((0.1, -0.05, 1.7), (0.8, 0, 0), None))),
    (8, P(OVERHEAD, hips=(0, -0.22, -0.08), spine=(14, 0, 0), chest=(8, 0, 0),
          feet={"Left": ((0.15, 0.28, 0.12), 18), "Right": ((-0.16, -0.45, 0.12), -10)},
          Right=((-0.06, -0.52, 1.38), (-0.8, 0.3, 0), (0.0, -0.8, 0.6)),
          Left=((0.04, -0.48, 1.36), (0.8, 0.3, 0), None))),
    (10, P(OVERHEAD, hips=(0, -0.32, -0.34), hips_rot=(0, 0, 0), spine=(30, 0, 0), chest=(10, 0, 0),
           feet={"Left": ((0.15, 0.3, 0.1), 18), "Right": ((-0.16, -0.5, 0.08), -10)},
           Right=((-0.06, -0.66, 0.6), (-0.8, 0.4, 0), (0.0, -0.72, -0.69)),
           Left=((0.03, -0.62, 0.64), (0.8, 0.4, 0), None))),
    (18, P(OVERHEAD, hips=(0, -0.3, -0.32), hips_rot=(0, 0, 0), spine=(26, 0, 0), chest=(8, 0, 0),
           feet={"Left": ((0.15, 0.3, 0.1), 18), "Right": ((-0.16, -0.5, 0.08), -10)},
           Right=((-0.06, -0.64, 0.62), (-0.8, 0.4, 0), (0.0, -0.7, -0.71)),
           Left=((0.03, -0.6, 0.66), (0.8, 0.4, 0), None))),
    (32, GUARD),
]


def apply_pose(spec):
    # Таз: смещение и поворот, позвоночник и грудь — дополнительные повороты относительно родителя.
    set_rot("Hips", euler(spec["hips_rot"]) @ rest["Hips"], rest_head["Hips"] + Vector(spec["hips"]))
    set_rot("Spine", delta("Hips") @ euler(spec["spine"]) @ rest["Spine"])
    set_rot("Chest", delta("Spine") @ euler(spec["chest"]) @ rest["Chest"])
    set_rot("Neck", child_base("Chest", "Neck"))
    z = spec["hips_rot"][2] + spec["spine"][2] + spec["chest"][2]
    x = spec["spine"][0] + spec["chest"][0]
    set_rot("Head", delta("Neck") @ euler((-x * 0.5, 0, -z * 0.6)) @ rest["Head"])
    for side in ("Left", "Right"):
        set_rot(side + "Shoulder", child_base("Chest", side + "Shoulder"))
    for side in ("Left", "Right"):
        ankle, yaw = spec["feet"][side]
        pose_leg(side, Vector(ankle), yaw)
    for side in ("Left", "Right"):
        wrist, hint, blade = spec[side]
        pose_arm(side, Vector(wrist), Vector(hint), Vector(blade) if blade else None)


def make_attack(name, keys):
    act = bpy.data.actions.new(name)
    rig.animation_data.action = act
    for pb in PB:
        pb.location = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
    upd()
    prev = {}
    for f, spec in keys:
        bpy.context.scene.frame_set(f)
        apply_pose(spec)
        for b in BODY_BONES:
            fix_quat(b, prev)
            PB[b].keyframe_insert("rotation_quaternion", frame=f, group=b)
        PB["Hips"].keyframe_insert("location", frame=f, group="Hips")
    act.frame_range = (keys[0][0], keys[-1][0])
    act.use_frame_range = True
    return act


for an in LOOPS:
    act = bpy.data.actions[an]
    cb = anim_utils.action_get_channelbag_for_slot(act, act.slots[0])
    for fc in list(cb.fcurves):
        if any(k in fc.data_path for k in ('"LeftWing', '"RightWing', '"Tail')):
            cb.fcurves.remove(fc)
    if an != "Run-loop":  # бег — Mixamo Running без изменений (меч в ножнах)
        locomotion_arms(an)
make_attack("Attack1", A1_KEYS)
make_attack("Attack2", A2_KEYS)
make_attack("Attack3", A3_KEYS)

for an in ACTIONS:
    act = bpy.data.actions[an]
    slot = act.slots[0]
    rig.animation_data.action = act
    rig.animation_data.action_slot = slot
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    period = f1 - f0
    base, amp = WIND[an]
    for b in ("Cape1", "Cape2", "Cape3", "TabardF"):
        PB[b].rotation_quaternion = (1, 0, 0, 0)
    sheathed = an == "Run-loop"
    for b, on in (("SwordHand", not sheathed), ("SwordSheath", sheathed)):
        PB[b].scale = (1, 1, 1) if on else (0, 0, 0)
        for f in (f0, f1):
            PB[b].keyframe_insert("scale", frame=f, group=b)
    tab_keys = []
    for f in range(f0, f1 + 1):
        bpy.context.scene.frame_set(f)
        upd()
        fwd = max(leg_forward_angle("Left"), leg_forward_angle("Right"))
        tab_keys.append((f, -max(0.0, fwd + 0.04)))
    for f, a in tab_keys:
        pb = PB["TabardF"]
        pb.rotation_quaternion = x_rot_in_bone("TabardF", a)
        pb.keyframe_insert("rotation_quaternion", frame=f, group="TabardF")
    cycles = 2 if an in LOOPS else 1
    for f in range(f0, f1 + 1):
        ph = 2 * math.pi * (f - f0) / period
        # Плащ: поднят ветром назад (+Y) и колышется с частотой шагов (2 шага за цикл).
        a1 = base + amp * math.sin(cycles * ph)
        a2 = base * 0.3 + amp * 1.2 * math.sin(cycles * ph - 0.9)
        a3 = base * 0.2 + amp * 1.4 * math.sin(cycles * ph - 1.8)
        for b, a in (("Cape1", a1), ("Cape2", a2), ("Cape3", a3)):
            pb = PB[b]
            pb.rotation_quaternion = x_rot_in_bone(b, a)
            pb.keyframe_insert("rotation_quaternion", frame=f, group=b)

rig.animation_data.action = bpy.data.actions["Idle-loop"]
rig.animation_data.action_slot = bpy.data.actions["Idle-loop"].slots[0]
bpy.context.scene.frame_set(1)
for a in list(bpy.data.actions):
    if a.name not in ACTIONS:
        bpy.data.actions.remove(a)
    else:
        a.use_fake_user = True

# Чистим лишнее (материалы демоницы и т.п.), сохраняем и экспортируем.
for c in list(bpy.data.collections):
    if c.name in ("Character", "BaseMesh"):
        bpy.data.collections.remove(c)
bpy.ops.outliner.orphans_purge(do_recursive=True)
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)

for o in bpy.context.scene.objects:
    o.select_set(o in (rig, main))
bpy.ops.export_scene.gltf(
    filepath=OUT_GLB, export_format="GLB", use_selection=True,
    export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
    export_apply=False, export_skins=True, export_morph=False, export_yup=True,
)
tris = sum(len(p.vertices) - 2 for p in main.data.polygons)
print("KNIGHT OK: %d verts, %d tris, %d materials, bones %d" % (
    len(main.data.vertices), tris, len(main.data.materials), len(rig.data.bones)))
