"""Белый волк — обычный враг подземелья (по референсу Art: белая «перьевая» шерсть, пышная грива,
серые лапы, светлые когти, бирюзовые глаза, оскал).

Тело — цельная гладкая кожа (формы сливаются voxel remesh'ем, веса костей сглажены), поверх —
слои «перьев» шерсти, отдельные пальцы с когтями, зубы, язык, уши на своих костях.

Запуск:  python3 art_source/enemies/build_wolf.py [--preview]
Результат: art_source/enemies/Wolf.blend и assets/enemies/wolf/Wolf.glb
Анимации: Idle, Run (циклы), Bite (укус), Crouch (присед перед рывком), Leap (рывок в прыжке),
Hurt, Death.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigkit as rk  # noqa: E402
from rigkit import c, cycle, merge, s, sym  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_BLEND = os.path.join(HERE, "Wolf.blend")
OUT_GLB = os.path.join(REPO, "assets", "enemies", "wolf", "Wolf.glb")

PALETTE = {
    "Fur": "ece8e0",
    "FurShade": "cfc8bd",
    "FurDeep": "b3aca3",
    "Leg": "a9a4a3",
    "Claw": "dcc07f",
    "Nose": "5e3530",
    "Mouth": "8f2f2b",
    "Tongue": "d0645c",
    "Teeth": "f3ecdc",
    "Eye": "4ff0dc",
    "Pupil": "17323a",
    "Ear": "c7837a",
}


def build():
    rk.reset_scene()
    random.seed(7)
    w = rk.Creature("Wolf", PALETTE)
    w.fuse_mats = ["Fur", "Leg"]
    w.no_fuse_bones = {"Jaw", "Ear_L", "Ear_R"}
    w.skin_tris = {"Fur": 6500, "Leg": 3600}
    w.voxel = 0.011
    # ---------------- скелет (смотрит в −Y)
    w.bone("Hips", (0, 0.40, 0.82), (0, 0.08, 0.86))
    w.bone("Chest", (0, 0.08, 0.86), (0, -0.34, 0.92), "Hips")
    w.bone("Neck", (0, -0.34, 0.94), (0, -0.58, 1.10), "Chest")
    w.bone("Head", (0, -0.58, 1.10), (0, -0.92, 1.07), "Neck")
    w.bone("Jaw", (0, -0.72, 1.02), (0, -0.99, 0.99), "Head")
    w.bone("Tail1", (0, 0.46, 0.88), (0, 0.70, 0.88), "Hips")
    w.bone("Tail2", (0, 0.70, 0.88), (0, 0.93, 0.82), "Tail1")
    w.bone("Tail3", (0, 0.93, 0.82), (0, 1.14, 0.70), "Tail2")
    for sx, sd in ((1, "L"), (-1, "R")):
        x = 0.16 * sx
        w.bone("Ear_" + sd, (0.085 * sx, -0.65, 1.22), (0.125 * sx, -0.61, 1.42), "Head")
        w.bone("FrontUp_" + sd, (x, -0.26, 0.78), (x, -0.22, 0.44), "Chest")
        w.bone("FrontLow_" + sd, (x, -0.22, 0.44), (x, -0.27, 0.10), "FrontUp_" + sd)
        w.bone("FrontPaw_" + sd, (x, -0.27, 0.10), (x, -0.38, 0.03), "FrontLow_" + sd)
        w.bone("BackUp_" + sd, (x, 0.36, 0.78), (x, 0.20, 0.46), "Hips")
        w.bone("BackLow_" + sd, (x, 0.20, 0.46), (x, 0.40, 0.19), "BackUp_" + sd)
        w.bone("BackPaw_" + sd, (x, 0.40, 0.19), (x, 0.35, 0.05), "BackLow_" + sd)
    w.legs = {
        "FL": ("FrontUp_L", "FrontLow_L", "FrontPaw_L"), "FR": ("FrontUp_R", "FrontLow_R", "FrontPaw_R"),
        "BL": ("BackUp_L", "BackLow_L", "BackPaw_L"), "BR": ("BackUp_R", "BackLow_R", "BackPaw_R"),
    }

    # ---------------- тело (цельная кожа)
    w.blob("Hips", "Fur", (0, 0.32, 0.84), radii=(0.18, 0.2, 0.19))
    w.blob("Hips", "Fur", (0, 0.13, 0.83), radii=(0.15, 0.2, 0.16), soft=0.3)
    w.blob("Chest", "Fur", (0, -0.13, 0.87), radii=(0.23, 0.3, 0.27), soft=0.3)
    w.blob("Chest", "Fur", (0, -0.31, 0.75), radii=(0.17, 0.15, 0.2))
    w.mirror(w.blob, "Chest", "Fur", (0.12, -0.24, 0.97), radii=(0.09, 0.14, 0.12), rot=(20, 0, 0))
    w.blob("Neck", "Fur", (0, -0.46, 1.01), radii=(0.17, 0.18, 0.19), soft=0.3)
    # голова
    w.blob("Head", "Fur", (0, -0.69, 1.15), radii=(0.13, 0.15, 0.12))
    w.mirror(w.blob, "Head", "Fur", (0.085, -0.75, 1.085), radii=(0.075, 0.1, 0.065))
    w.capsule("Head", "Fur", (0, -0.78, 1.11), (0, -0.985, 1.078), 0.075, 0.046, soft=0.0)
    w.mirror(w.blob, "Head", "Fur", (0.062, -0.8, 1.175), radii=(0.05, 0.065, 0.03), rot=(0, -15, -10))
    w.blob("Head", "Fur", (0, -0.86, 1.135), radii=(0.04, 0.09, 0.035), rot=(8, 0, 0))
    w.blob("Head", "Nose", (0, -1.035, 1.088), radii=(0.036, 0.03, 0.027), fuse=False)
    w.mirror(w.blob, "Head", "Pupil", (0.018, -1.055, 1.085), radii=(0.009, 0.006, 0.008), fuse=False)
    # глаза: бирюзовые, с тёмным зрачком-щелью и надбровной складкой
    for sx in (1, -1):
        w.blob("Head", "Eye", (0.072 * sx, -0.838, 1.158), radii=(0.022, 0.03, 0.017), rot=(0, -10 * sx, -15 * sx),
               fuse=False)
        w.blob("Head", "Pupil", (0.083 * sx, -0.853, 1.16), radii=(0.006, 0.01, 0.014), rot=(0, 0, -15 * sx),
               fuse=False)
    # пасть: дёсны, зубы, клыки
    w.blob("Head", "Mouth", (0, -0.89, 1.037), radii=(0.064, 0.125, 0.02), fuse=False)
    for sx in (1, -1):
        for i in range(5):
            y = -0.82 - i * 0.035
            ln = 0.03 + 0.006 * (i % 2)
            w.spike("Head", "Teeth", (sx * 0.056, y, 1.04), (sx * 0.056, y, 1.04 - ln), 0.012, seg=4)
        w.spike("Head", "Teeth", (sx * 0.042, -0.985, 1.045), (sx * 0.044, -0.99, 0.968), 0.016, seg=5)
        w.spike("Head", "Teeth", (sx * 0.018, -1.0, 1.04), (sx * 0.018, -1.0, 1.015), 0.009, seg=4)
    # уши на своих костях
    for sx, sd in ((1, "L"), (-1, "R")):
        w.tuft("Ear_" + sd, "Fur", (0.085 * sx, -0.64, 1.19), (0.2 * sx, 0.2, 1.0), 0.22, 0.075, flat=0.45,
               normal=(0, -1, 0), curl=0.05)
        w.tuft("Ear_" + sd, "Ear", (0.088 * sx, -0.66, 1.21), (0.2 * sx, 0.2, 1.0), 0.17, 0.05, flat=0.3,
               normal=(0, -1, 0), curl=0.05)
    # нижняя челюсть, язык
    w.capsule("Jaw", "Fur", (0, -0.76, 0.995), (0, -0.96, 0.985), 0.05, 0.035, soft=0.0, fuse=False)
    w.blob("Jaw", "Mouth", (0, -0.86, 1.008), radii=(0.048, 0.1, 0.016), fuse=False)
    w.blob("Jaw", "Tongue", (0, -0.86, 1.016), radii=(0.034, 0.085, 0.012), fuse=False)
    for sx in (1, -1):
        for i in range(4):
            y = -0.84 - i * 0.035
            w.spike("Jaw", "Teeth", (sx * 0.044, y, 1.0), (sx * 0.044, y, 1.03), 0.011, seg=4)
        w.spike("Jaw", "Teeth", (sx * 0.036, -0.96, 1.0), (sx * 0.036, -0.965, 1.055), 0.014, seg=5)
    for i in range(4):
        w.tuft("Jaw", "Fur", ((i - 1.5) * 0.028, -0.8 - i % 2 * 0.03, 0.97), ((i - 1.5) * 0.3, 0.5, -1.0), 0.11,
               0.045, normal=(0, -1, 0))

    # ---------------- шерсть: грива, «перья» слоями
    for ring, (y0, rad, bone, ln) in enumerate(((-0.62, 0.19, "Neck", 0.22), (-0.52, 0.23, "Neck", 0.28),
                                                (-0.40, 0.26, "Neck", 0.32), (-0.26, 0.28, "Chest", 0.3),
                                                (-0.10, 0.27, "Chest", 0.24))):
        n = 13
        for i in range(n):
            a = math.radians(-125 + 250 * i / (n - 1) + ring * 7 + random.uniform(-5, 5))
            sx, sz = math.sin(a), math.cos(a)
            base = (sx * rad * 0.85, y0, 0.99 - ring * 0.045 + sz * rad * 0.9)
            d = (sx * 0.4, 1.0, sz * 0.3 - 0.2)
            mat = "Fur" if (i + ring) % 3 else ("FurShade" if ring < 3 else "FurDeep")
            w.tuft(bone, mat, base, d, ln * random.uniform(0.9, 1.15), 0.1, normal=(sx, 0, sz))
    for i in range(7):   # «нагрудник»
        x = (i - 3) * 0.055
        w.tuft("Chest", "Fur" if i % 2 else "FurShade", (x, -0.41, 0.72 - abs(x) * 0.3),
               (x * 0.8, 0.3, -1.0), 0.24 - abs(x) * 0.3, 0.085, normal=(x, -1, 0))
    for i in range(8):   # гребень по спине
        y = -0.08 + i * 0.075
        bone = "Chest" if y < 0.08 else "Hips"
        w.tuft(bone, ("FurShade", "Fur", "FurDeep")[i % 3], (0, y, 1.07 - i * 0.022), (0, 1.0, 0.38), 0.21, 0.085)
    for side in (1, -1):
        for i in range(5):   # бока
            y = -0.06 + i * 0.1
            w.tuft("Chest" if y < 0.08 else "Hips", "FurShade" if i % 2 else "FurDeep",
                   (side * 0.19, y, 0.74 + (i % 2) * 0.06), (side * 0.3, 1.0, -0.5), 0.2, 0.085,
                   normal=(side, 0, -0.3))
        for i in range(4):   # щёки
            w.tuft("Head", "Fur", (side * 0.115, -0.77 + i * 0.045, 1.06 + i * 0.035),
                   (side * 0.7, 1.0, -0.25 + i * 0.25), 0.17, 0.075, normal=(side, 0, 0.2))
        for i in range(3):   # ляжки
            w.tuft("BackUp_" + ("L" if side > 0 else "R"), "FurShade", (side * 0.2, 0.36 + i * 0.03, 0.66 - i * 0.07),
                   (side * 0.3, 1.0, -0.6), 0.15, 0.07, normal=(side, 0, 0))
        w.tuft("FrontUp_" + ("L" if side > 0 else "R"), "Fur", (side * 0.16, -0.2, 0.52), (0, 1.0, -0.6), 0.15, 0.065,
               normal=(side, 0, 0))
    for i in range(6):   # затылок
        a = math.radians(-62 + 25 * i)
        w.tuft("Head", "Fur", (math.sin(a) * 0.1, -0.64, 1.2 + math.cos(a) * 0.04), (math.sin(a) * 0.4, 1.0, 0.45),
               0.21, 0.085, normal=(math.sin(a), 0, 1))
    # ---------------- хвост
    w.blob("Tail1", "Fur", (0, 0.6, 0.88), radii=(0.075, 0.17, 0.075), soft=0.3)
    w.blob("Tail2", "Fur", (0, 0.82, 0.85), radii=(0.1, 0.16, 0.1), soft=0.3)
    w.blob("Tail3", "Fur", (0, 1.04, 0.76), radii=(0.09, 0.15, 0.09), rot=(-25, 0, 0), soft=0.3)
    for i in range(14):
        a = i * 2.4
        t = i / 13
        bone = "Tail1" if t < 0.3 else ("Tail2" if t < 0.65 else "Tail3")
        y = 0.56 + t * 0.56
        z = 0.89 - max(0.0, t - 0.4) * 0.3
        w.tuft(bone, ("Fur", "FurShade", "Fur", "FurDeep")[i % 4], (math.sin(a) * 0.07, y, z + math.cos(a) * 0.07),
               (math.sin(a) * 0.35, 1.0, math.cos(a) * 0.35 - 0.15), 0.22 + 0.05 * math.sin(t * math.pi), 0.1,
               normal=(math.sin(a), 0, math.cos(a)))

    # ---------------- лапы: мышцы, пальцы, когти, «манжеты» шерсти
    for sx, sd in ((1, "L"), (-1, "R")):
        x = 0.16 * sx
        w.capsule("FrontUp_" + sd, "Leg", (x, -0.26, 0.8), (x, -0.22, 0.44), 0.095, 0.062)
        w.blob("FrontUp_" + sd, "Leg", (x, -0.25, 0.64), radii=(0.085, 0.095, 0.13), soft=0.3)
        w.capsule("FrontLow_" + sd, "Leg", (x, -0.22, 0.44), (x, -0.27, 0.11), 0.06, 0.045)
        w.blob("FrontLow_" + sd, "Leg", (x, -0.235, 0.35), radii=(0.062, 0.068, 0.09))
        w.capsule("FrontPaw_" + sd, "Leg", (x, -0.27, 0.11), (x, -0.31, 0.05), 0.04, 0.045, soft=0.4)
        w.blob("FrontPaw_" + sd, "Leg", (x, -0.33, 0.038), radii=(0.058, 0.065, 0.038))
        w.capsule("BackUp_" + sd, "Leg", (x, 0.36, 0.8), (x, 0.2, 0.46), 0.11, 0.065)
        w.blob("BackUp_" + sd, "Fur", (x * 1.04, 0.33, 0.68), radii=(0.1, 0.16, 0.18))
        w.capsule("BackLow_" + sd, "Leg", (x, 0.2, 0.46), (x, 0.4, 0.19), 0.065, 0.04)
        w.blob("BackLow_" + sd, "Leg", (x, 0.26, 0.39), radii=(0.06, 0.085, 0.09), rot=(30, 0, 0))
        w.capsule("BackPaw_" + sd, "Leg", (x, 0.4, 0.19), (x, 0.34, 0.05), 0.04, 0.045, soft=0.4)
        w.blob("BackPaw_" + sd, "Leg", (x, 0.31, 0.035), radii=(0.055, 0.062, 0.035))
        for paw, py in (("FrontPaw_" + sd, -0.385), ("BackPaw_" + sd, 0.26)):
            for k in range(4):
                dx = (k - 1.5) * 0.03
                tz = 0.028 if k in (1, 2) else 0.024
                ty = py - (0.008 if k in (1, 2) else 0.0)
                w.blob(paw, "Leg", (x + dx, ty, tz), radii=(0.02, 0.028, tz))
                w.spike(paw, "Claw", (x + dx * 1.1, ty - 0.02, 0.03), (x + dx * 1.15, ty - 0.065, 0.0), 0.012,
                        seg=5, smooth=True)
            for k in range(7):
                a = math.radians(-150 + 50 * k)
                yb = py + (0.115 if paw.startswith("Front") else 0.1)
                w.tuft(paw, "FurShade" if k % 2 else "FurDeep",
                       (x + math.sin(a) * 0.045, yb + math.cos(a) * 0.045, 0.15),
                       (math.sin(a) * 0.25, math.cos(a) * 0.25, -1.0), 0.1, 0.045,
                       normal=(math.sin(a), math.cos(a), 0))
    w.build()
    animate(w)
    return w


# ------------------------------------------------------------------ анимации
EARS_BACK = {**sym("Ear", -35, -10, 0)}


def gallop(ph):
    p = {"Chest": (7 * s(ph), 0, 0), "Hips": (-5 * c(ph), 0, 0),
         "Neck": (-9 * s(ph), 0, 0), "Head": (7 * s(ph, 0.05), 0, 0), "Jaw": (12 + 4 * s(ph, 0.3), 0, 0),
         "Tail1": (14 + 8 * s(ph, -0.1), 0, 0), "Tail2": (-6 + 10 * s(ph, -0.2), 0, 0),
         "Tail3": (-8 + 12 * s(ph, -0.3), 0, 0),
         **sym("Ear", -40 + 6 * s(ph, 0.2), -8, 0),
         "loc": {"Hips": (0, 0, 0.05 * s(ph, 0.25))}}
    ik = {}
    for leg, off, amp in (("FL", 0.0, 0.25), ("FR", 0.08, 0.25), ("BL", 0.5, 0.23), ("BR", 0.58, 0.23)):
        q = ph + off
        dy = -amp * c(q)                  # вперёд (−Y) в начале цикла
        lift = 0.15 * max(0.0, -s(q)) ** 0.8
        ik[leg] = (0, dy, lift - 0.05 * s(ph, 0.25), 30 * max(0.0, -s(q)))
    p["ik"] = ik
    return p


def idle(ph):
    # дыхание, медленный взгляд по сторонам, хвост, подёргивания ушей
    flick_l = 30 * math.exp(-((ph - 0.3) / 0.03) ** 2)
    flick_r = 30 * math.exp(-((ph - 0.72) / 0.03) ** 2)
    return {"Chest": (2.5 * s(2 * ph), 0, 0), "Neck": (4 * s(ph, 0.1), 0, 10 * s(ph)),
            "Head": (-3 * s(ph, 0.2), 0, 6 * s(ph, 0.1)), "Jaw": (7 + 5 * s(2 * ph), 0, 0),
            "Ear_L": (-flick_l, 0, flick_l * 0.4), "Ear_R": (-flick_r, 0, -flick_r * 0.4),
            "Tail1": (6, 0, 9 * s(ph)), "Tail2": (0, 0, 11 * s(ph, -0.08)), "Tail3": (0, 0, 13 * s(ph, -0.16)),
            "loc": {"Hips": (0.015 * s(ph), 0, 0.012 * s(2 * ph))}}


def animate(w):
    w.action("Idle", cycle(24, 90, idle), loop=True)
    w.action("Run", cycle(16, 16, gallop), loop=True)
    w.action("Bite", [
        (0, {"Jaw": (7, 0, 0)}),
        (4, merge(EARS_BACK, {"Neck": (-20, 0, 0), "Head": (-12, 0, 0), "Jaw": (45, 0, 0), "Chest": (-6, 0, 0),
                              "Tail1": (20, 0, 0), "loc": {"Hips": (0, 0.07, 0.01)}})),
        (8, merge(EARS_BACK, {"Neck": (24, 0, 0), "Head": (16, 0, 0), "Jaw": (52, 0, 0), "Chest": (7, 0, 0),
                              "Tail1": (5, 0, 0), "loc": {"Hips": (0, -0.17, -0.04)}})),
        (10, merge(EARS_BACK, {"Neck": (22, 0, 0), "Head": (14, 0, 0), "Jaw": (-3, 0, 0), "Chest": (7, 0, 0),
                               "loc": {"Hips": (0, -0.19, -0.04)}})),
        (13, merge(EARS_BACK, {"Neck": (20, 0, 12), "Head": (12, 0, 14), "Jaw": (-2, 0, 0),
                               "loc": {"Hips": (0, -0.16, -0.03)}})),
        (16, merge(EARS_BACK, {"Neck": (18, 0, -12), "Head": (10, 0, -14), "Jaw": (-2, 0, 0),
                               "loc": {"Hips": (0, -0.12, -0.02)}})),
        (21, {"Jaw": (7, 0, 0), "Neck": (3, 0, 0)}),
        (24, {"Jaw": (7, 0, 0)}),
    ])
    crouch = merge(EARS_BACK, {"Neck": (18, 0, 0), "Head": (-16, 0, 0), "Jaw": (26, 0, 0), "Chest": (5, 0, 0),
                               "Tail1": (-12, 0, 0), "Tail2": (-10, 0, 0), "Tail3": (-6, 0, 0),
                               "loc": {"Hips": (0, 0.1, -0.2)}})
    w.action("Crouch", [(0, {"Jaw": (7, 0, 0)}), (4, merge(crouch, {"loc": {"Hips": (0, 0.06, -0.12)}})),
                        (7, crouch), (9, merge(crouch, {"loc": {"Hips": (0, 0.12, -0.22)}, "Jaw": (32, 0, 0)})),
                        (11, merge(crouch, {"Jaw": (22, 0, 0)})), (13, merge(crouch, {"loc": {"Hips": (0, 0.12, -0.23)}})),
                        (15, crouch)])
    leap = merge(EARS_BACK, {"Neck": (-4, 0, 0), "Head": (-8, 0, 0), "Jaw": (34, 0, 0), "Hips": (-10, 0, 0),
                             "Chest": (-4, 0, 0), "Tail1": (22, 0, 0), "Tail2": (12, 0, 0), "Tail3": (8, 0, 0),
                             "ik": {"FL": (0, -0.44, 0.4, 45), "FR": (0, -0.38, 0.36, 45),
                                    "BL": (0, 0.32, 0.24, -35), "BR": (0, 0.38, 0.27, -35)},
                             "loc": {"Hips": (0, 0, 0.06)}})
    w.action("Leap", [(0, crouch), (3, leap), (8, merge(leap, {"Tail3": (-4, 0, 0), "Jaw": (38, 0, 0)})),
                      (10, merge(leap, {"Jaw": (-3, 0, 0), "Hips": (2, 0, 0)})), (12, merge(leap, {"Jaw": (-3, 0, 0)}))])
    w.action("Hurt", [
        (0, {}),
        (2, merge(EARS_BACK, {"Neck": (-24, 0, 12), "Head": (-12, 0, 8), "Jaw": (34, 0, 0), "Chest": (-5, 0, 6),
                              "Tail1": (-15, 0, 0), "loc": {"Hips": (0, 0.09, 0.02)}})),
        (5, merge(EARS_BACK, {"Neck": (-8, 0, 4), "Jaw": (18, 0, 0), "loc": {"Hips": (0, 0.05, 0.0)}})),
        (10, {"Jaw": (7, 0, 0)}),
    ])
    lie = {"Hips": (0, 84, 0), "loc": {"Hips": (0, 0, -0.56)}, "Chest": (0, 4, 0),
           "Neck": (12, -18, 0), "Head": (2, -12, 0), "Jaw": (28, 0, 0), **sym("Ear", -30, 0, 0),
           "Tail1": (-12, 0, 0), "Tail2": (-6, 0, 0), "Tail3": (-4, 0, 0),
           **sym("FrontUp", -22, 0, 0), **sym("FrontLow", 30, 0, 0), **sym("BackUp", 12, 0, 0),
           **sym("BackLow", 15, 0, 0)}
    w.action("Death", [
        (0, {}),
        (5, merge(EARS_BACK, {"Neck": (-30, 0, 0), "Head": (-10, 0, 0), "Jaw": (40, 0, 0),
                              "loc": {"Hips": (0, 0.06, 0.04)}})),
        (10, merge(EARS_BACK, {"Neck": (-10, 0, -10), "Hips": (0, 20, 0), "Jaw": (30, 0, 0),
                               "loc": {"Hips": (0, 0.04, -0.1)}})),
        (16, merge(lie, {"loc": {"Hips": (0, 0, -0.5)}, "Hips": (0, 92, 0)})),
        (20, merge(lie, {"Neck": (8, -22, 0)})),
        (24, merge(lie, {**sym("BackLow", 35, 0, 0)})),
        (28, lie),
        (32, lie),
    ], plant=False)


if __name__ == "__main__":
    w = build()
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    w.export(OUT_BLEND, OUT_GLB, "Idle")
    if "--preview" in sys.argv:
        rk.render_beauty(w, "Idle", 0, os.path.join(HERE, "wolf_closeup.png"), cam_dist=3.2, look_h=0.75,
                         cam_h=1.25, yaw=-50)
        rk.render_sheet(w, [("Idle", 0), ("Run", 0), ("Run", 4), ("Run", 8), ("Bite", 4), ("Bite", 10),
                            ("Crouch", 9), ("Leap", 6), ("Hurt", 2), ("Death", 32)],
                        os.path.join(HERE, "wolf_preview.png"), cam_dist=4.2, look_h=0.6)
