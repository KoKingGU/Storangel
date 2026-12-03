"""Синий оборотень — сильный враг подземелья (по референсу Art: ходит на задних лапах, сутулый,
синяя шерсть с кремовыми пятнами, тёмно-синий пушистый хвост, длинные руки с чёрными когтями).

Тело — цельная гладкая кожа с мышцами (дельты, бицепсы, грудь, пресс, икры), отдельные пальцы с когтями,
грива и шерсть «перьями», уши и хвост на своих костях.

Запуск:  python3 art_source/enemies/build_werewolf.py [--preview]
Результат: art_source/enemies/Werewolf.blend и assets/enemies/werewolf/Werewolf.glb
Анимации: Idle, Run (циклы), Claw1 (правой), Claw2 (левой), Claw3 (двумя сверху), Hurt, Death.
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
OUT_BLEND = os.path.join(HERE, "Werewolf.blend")
OUT_GLB = os.path.join(REPO, "assets", "enemies", "werewolf", "Werewolf.glb")

PALETTE = {
    "Blue": "78a6dc",
    "BlueDark": "3d5f9c",
    "BlueDeep": "2c4677",
    "Cream": "eadcb8",
    "Claw": "1f2232",
    "Nose": "23252f",
    "Mouth": "7e2738",
    "Tongue": "c25067",
    "Teeth": "f3ecdc",
    "Eye": "5ff2e6",
    "Pupil": "10303a",
    "EarIn": "b98a9a",
}


def build():
    rk.reset_scene()
    random.seed(11)
    w = rk.Creature("Werewolf", PALETTE)
    w.fuse_mats = ["Blue", "Cream"]
    w.no_fuse_bones = {"Jaw", "Ear_L", "Ear_R"}
    w.skin_tris = {"Blue": 8000, "Cream": 3000}
    w.voxel = 0.013
    w.bone("Hips", (0, 0.05, 1.05), (0, 0.0, 1.30))
    w.bone("Spine", (0, 0.0, 1.30), (0, -0.12, 1.60), "Hips")
    w.bone("Chest", (0, -0.12, 1.60), (0, -0.28, 1.88), "Spine")
    w.bone("Neck", (0, -0.30, 1.88), (0, -0.45, 2.0), "Chest")
    w.bone("Head", (0, -0.45, 2.0), (0, -0.80, 1.98), "Neck")
    w.bone("Jaw", (0, -0.58, 1.92), (0, -0.84, 1.88), "Head")
    w.bone("Tail1", (0, 0.15, 1.08), (0, 0.42, 0.92), "Hips")
    w.bone("Tail2", (0, 0.42, 0.92), (0, 0.68, 0.7), "Tail1")
    w.bone("Tail3", (0, 0.68, 0.7), (0, 0.9, 0.45), "Tail2")
    for sx, sd in ((1, "L"), (-1, "R")):
        w.bone("Ear_" + sd, (0.08 * sx, -0.49, 2.09), (0.12 * sx, -0.42, 2.3), "Head")
        w.bone("UpperArm_" + sd, (0.36 * sx, -0.22, 1.80), (0.46 * sx, -0.24, 1.36), "Chest")
        w.bone("Forearm_" + sd, (0.46 * sx, -0.24, 1.36), (0.50 * sx, -0.40, 0.98), "UpperArm_" + sd)
        w.bone("Hand_" + sd, (0.50 * sx, -0.40, 0.98), (0.50 * sx, -0.47, 0.76), "Forearm_" + sd)
        w.bone("Thigh_" + sd, (0.17 * sx, 0.05, 1.0), (0.20 * sx, -0.22, 0.62), "Hips")
        w.bone("Shin_" + sd, (0.20 * sx, -0.22, 0.62), (0.20 * sx, 0.12, 0.24), "Thigh_" + sd)
        w.bone("Foot_" + sd, (0.20 * sx, 0.12, 0.24), (0.20 * sx, -0.08, 0.05), "Shin_" + sd)
    w.legs = {"L": ("Thigh_L", "Shin_L", "Foot_L"), "R": ("Thigh_R", "Shin_R", "Foot_R")}

    # ---------------- торс с мышцами
    w.blob("Hips", "Blue", (0, 0.04, 1.1), radii=(0.21, 0.17, 0.18))
    w.mirror(w.blob, "Hips", "Blue", (0.11, 0.12, 1.05), radii=(0.12, 0.12, 0.13))           # ягодицы
    w.blob("Spine", "Blue", (0, -0.04, 1.45), radii=(0.21, 0.17, 0.22), soft=0.3)
    w.blob("Spine", "Cream", (0, -0.15, 1.40), radii=(0.14, 0.08, 0.2))                       # живот
    for k in range(3):
        w.mirror(w.blob, "Spine", "Cream", (0.055, -0.205, 1.30 + k * 0.1), radii=(0.05, 0.03, 0.045))  # пресс
    w.mirror(w.blob, "Spine", "Blue", (0.17, -0.03, 1.5), radii=(0.09, 0.14, 0.18), rot=(-15, 0, 0))   # бока
    w.blob("Chest", "Blue", (0, -0.18, 1.72), radii=(0.32, 0.23, 0.25), soft=0.3)
    w.mirror(w.blob, "Chest", "Cream", (0.12, -0.36, 1.68), radii=(0.13, 0.07, 0.11), rot=(10, 0, 0))  # грудь
    w.mirror(w.blob, "Chest", "Blue", (0.33, -0.2, 1.79), radii=(0.13, 0.14, 0.13))           # плечи
    w.mirror(w.blob, "Chest", "Blue", (0.17, 0.0, 1.78), radii=(0.11, 0.09, 0.15), rot=(-20, 0, 0))    # лопатки
    w.blob("Neck", "Blue", (0, -0.36, 1.93), radii=(0.15, 0.14, 0.14), soft=0.3)
    # ---------------- голова
    w.blob("Head", "Blue", (0, -0.57, 2.03), radii=(0.135, 0.15, 0.12))
    w.mirror(w.blob, "Head", "Blue", (0.08, -0.62, 1.96), radii=(0.07, 0.09, 0.065))
    w.capsule("Head", "Cream", (0, -0.65, 1.99), (0, -0.85, 1.975), 0.07, 0.045, soft=0.0)
    w.blob("Head", "Blue", (0, -0.72, 2.03), radii=(0.04, 0.1, 0.035), rot=(8, 0, 0))
    w.mirror(w.blob, "Head", "Blue", (0.06, -0.67, 2.07), radii=(0.05, 0.065, 0.028), rot=(0, -15, -10))
    w.blob("Head", "Nose", (0, -0.875, 1.99), radii=(0.034, 0.03, 0.026), fuse=False)
    w.blob("Head", "Mouth", (0, -0.76, 1.925), radii=(0.058, 0.115, 0.02), fuse=False)
    for sx in (1, -1):
        w.blob("Head", "Eye", (0.066 * sx, -0.70, 2.045), radii=(0.02, 0.027, 0.015), rot=(0, -10 * sx, -15 * sx),
               fuse=False)
        w.blob("Head", "Pupil", (0.076 * sx, -0.714, 2.047), radii=(0.006, 0.009, 0.012), rot=(0, 0, -15 * sx),
               fuse=False)
        for i in range(4):
            y = -0.70 - i * 0.04
            w.spike("Head", "Teeth", (sx * 0.05, y, 1.93), (sx * 0.05, y, 1.895), 0.012, seg=4)
        w.spike("Head", "Teeth", (sx * 0.038, -0.85, 1.935), (sx * 0.04, -0.855, 1.865), 0.016, seg=5)
        for i in range(4):   # щёки — кремовые пучки назад
            w.tuft("Head", "Cream", (sx * 0.115, -0.64 + i * 0.045, 1.95 + i * 0.03),
                   (sx * 0.7, 1.0, -0.3 + i * 0.22), 0.19, 0.08, normal=(sx, 0, 0.2))
    for i in range(5):   # затылок
        a = math.radians(-50 + 25 * i)
        w.tuft("Head", "Blue" if i % 2 else "BlueDark", (math.sin(a) * 0.09, -0.5, 2.1),
               (math.sin(a) * 0.3, 1.0, 0.35), 0.22, 0.09, normal=(math.sin(a), 0, 1))
    for sx, sd in ((1, "L"), (-1, "R")):
        w.tuft("Ear_" + sd, "Blue", (0.08 * sx, -0.48, 2.07), (0.2 * sx, 0.35, 1.0), 0.24, 0.07, flat=0.45,
               normal=(0, -1, 0), curl=0.05)
        w.tuft("Ear_" + sd, "EarIn", (0.083 * sx, -0.5, 2.09), (0.2 * sx, 0.35, 1.0), 0.18, 0.045, flat=0.3,
               normal=(0, -1, 0), curl=0.05)
    w.capsule("Jaw", "Cream", (0, -0.62, 1.89), (0, -0.82, 1.88), 0.048, 0.033, soft=0.0, fuse=False)
    w.blob("Jaw", "Mouth", (0, -0.72, 1.905), radii=(0.044, 0.095, 0.015), fuse=False)
    w.blob("Jaw", "Tongue", (0, -0.72, 1.912), radii=(0.03, 0.08, 0.011), fuse=False)
    for sx in (1, -1):
        for i in range(3):
            y = -0.72 - i * 0.04
            w.spike("Jaw", "Teeth", (sx * 0.04, y, 1.9), (sx * 0.04, y, 1.93), 0.011, seg=4)
        w.spike("Jaw", "Teeth", (sx * 0.032, -0.82, 1.9), (sx * 0.032, -0.825, 1.945), 0.013, seg=5)
    # ---------------- грива: спереди кремовая, сзади синяя
    for ring, (z0, rad, ln) in enumerate(((2.05, 0.21, 0.26), (1.96, 0.28, 0.32), (1.86, 0.33, 0.34),
                                          (1.76, 0.35, 0.3))):
        n = 13
        for i in range(n):
            a = math.radians(-155 + 310 * i / (n - 1) + ring * 8 + random.uniform(-5, 5))
            sx, sy = math.sin(a), math.cos(a)        # sy>0 — назад
            base = (sx * rad * 0.9, -0.26 + sy * rad * 0.75, z0)
            d = (sx * 0.45, 0.35 + sy * 0.45, -1.0 + max(0, sy) * 0.5)
            front = sy < -0.25
            mat = "Cream" if front else ("BlueDark" if (i + ring) % 3 == 0 else "Blue")
            bone = "Neck" if ring == 0 else "Chest"
            w.tuft(bone, mat, base, d, ln * random.uniform(0.9, 1.15), 0.11, normal=(sx, sy, 0.3), curl=-0.15)
    for i in range(7):   # гребень по спине
        w.tuft("Spine" if i > 2 else "Chest", ("BlueDark", "BlueDeep")[i % 2],
               (0, 0.02 + i * 0.02, 1.86 - i * 0.1), (0, 1.0, -0.35), 0.22, 0.09, normal=(0, 1, 0.5))
    # ---------------- руки
    for sx, sd in ((1, "L"), (-1, "R")):
        ua, fa, hd = "UpperArm_" + sd, "Forearm_" + sd, "Hand_" + sd
        w.capsule(ua, "Blue", (0.36 * sx, -0.22, 1.82), (0.46 * sx, -0.24, 1.36), 0.11, 0.075)
        w.blob(ua, "Blue", (0.42 * sx, -0.3, 1.58), radii=(0.075, 0.08, 0.13), soft=0.3)          # бицепс
        w.blob(ua, "Blue", (0.45 * sx, -0.17, 1.6), radii=(0.07, 0.07, 0.12), soft=0.3)          # трицепс
        w.capsule(fa, "Blue", (0.46 * sx, -0.24, 1.36), (0.50 * sx, -0.40, 0.99), 0.085, 0.06)
        w.blob(fa, "Blue", (0.475 * sx, -0.29, 1.24), radii=(0.075, 0.075, 0.12), rot=(20, 0, 0))
        w.blob(fa, "Cream", (0.485 * sx, -0.37, 1.07), radii=(0.06, 0.05, 0.08))
        for k in range(5):   # шипы шерсти на предплечье
            t = 0.1 + k * 0.17
            px = (0.46 + 0.04 * t) * sx
            py = -0.24 - 0.16 * t + 0.06
            pz = 1.36 - 0.37 * t
            w.tuft(fa, ("BlueDark", "BlueDeep")[k % 2], (px + 0.03 * sx, py, pz), (0.55 * sx, 1.0, 0.25), 0.17,
                   0.06, normal=(sx, 0.3, 0), curl=0.15)
        # кисть: ладонь, 4 пальца по 2 фаланги, большой палец, чёрные когти
        w.blob(hd, "Blue", (0.5 * sx, -0.44, 0.88), radii=(0.075, 0.065, 0.09))
        for k in range(4):
            fx = (0.5 + (k - 1.5) * 0.034) * sx
            ln = 0.07 + (0.015 if k in (1, 2) else 0.0)
            p1 = (fx, -0.47, 0.82)
            p2 = (fx * 1.01, -0.51, 0.82 - ln)
            p3 = (fx * 1.02, -0.56, 0.82 - ln * 1.7)
            w.capsule(hd, "Blue", p1, p2, 0.022, 0.019, seg=8, soft=0.0)
            w.capsule(hd, "Blue", p2, p3, 0.019, 0.016, seg=8, soft=0.0)
            w.spike(hd, "Claw", p3, (p3[0], p3[1] - 0.06, p3[2] - 0.07), 0.016, seg=6, smooth=True)
        tb = (0.44 * sx, -0.48, 0.9)
        w.capsule(hd, "Blue", tb, (0.42 * sx, -0.54, 0.84), 0.022, 0.018, seg=8, soft=0.0)
        w.spike(hd, "Claw", (0.42 * sx, -0.54, 0.84), (0.41 * sx, -0.6, 0.8), 0.015, seg=6, smooth=True)
        # ---------------- ноги (стопоходящие на пальцах)
        th, sh, ft = "Thigh_" + sd, "Shin_" + sd, "Foot_" + sd
        w.capsule(th, "Blue", (0.17 * sx, 0.06, 1.05), (0.20 * sx, -0.22, 0.62), 0.15, 0.09)
        w.blob(th, "Blue", (0.2 * sx, -0.06, 0.86), radii=(0.12, 0.13, 0.17), rot=(-30, 0, 0))
        w.capsule(sh, "Blue", (0.20 * sx, -0.22, 0.62), (0.20 * sx, 0.12, 0.24), 0.085, 0.055)
        w.blob(sh, "Blue", (0.2 * sx, -0.11, 0.5), radii=(0.075, 0.09, 0.1), rot=(40, 0, 0))      # икра
        for k in range(3):
            w.tuft(sh, ("BlueDark", "BlueDeep", "BlueDark")[k], (0.2 * sx, -0.04 + k * 0.06, 0.48 - k * 0.08),
                   (0, 1.0, 0.1), 0.15, 0.06, normal=(sx, 0, 0))
        w.capsule(ft, "Cream", (0.20 * sx, 0.12, 0.24), (0.20 * sx, -0.08, 0.06), 0.06, 0.05)
        w.blob(ft, "Cream", (0.2 * sx, -0.12, 0.045), radii=(0.08, 0.09, 0.045))
        for k in range(4):
            fx = (0.2 + (k - 1.5) * 0.038) * sx
            w.blob(ft, "Cream", (fx, -0.19, 0.03), radii=(0.022, 0.04, 0.028))
            w.spike(ft, "Claw", (fx, -0.22, 0.035), (fx * 1.02, -0.29, 0.0), 0.017, seg=5, smooth=True)
    # ---------------- хвост
    w.blob("Tail1", "Blue", (0, 0.28, 1.0), radii=(0.085, 0.16, 0.085), rot=(-30, 0, 0), soft=0.3)
    w.blob("Tail2", "BlueDark", (0, 0.55, 0.82), radii=(0.12, 0.17, 0.12), rot=(-40, 0, 0), soft=0.3)
    w.blob("Tail3", "BlueDark", (0, 0.78, 0.58), radii=(0.1, 0.16, 0.1), rot=(-50, 0, 0), soft=0.3)
    for i in range(16):
        a = i * 2.3
        t = i / 15
        bone = "Tail1" if t < 0.3 else ("Tail2" if t < 0.65 else "Tail3")
        y = 0.22 + t * 0.66
        z = 1.02 - t * 0.55
        w.tuft(bone, ("BlueDark", "BlueDeep", "Blue", "BlueDark")[i % 4],
               (math.sin(a) * 0.07, y, z + math.cos(a) * 0.07),
               (math.sin(a) * 0.35, 1.0, -0.8 + math.cos(a) * 0.35), 0.25 + 0.05 * math.sin(t * math.pi), 0.1,
               normal=(math.sin(a), 0, math.cos(a)))
    w.build()
    animate(w)
    return w


# ------------------------------------------------------------------ анимации
HUNCH = {"Spine": (8, 0, 0), "Neck": (-8, 0, 0)}
EARS_BACK = sym("Ear", -35, -10, 0)


def run_pose(ph):
    p = {"Hips": (0, 0, 6 * s(ph)), "Spine": (16, 0, -7 * s(ph)), "Chest": (6 + 3 * s(2 * ph, 0.1), 0, -6 * s(ph)),
         "Neck": (-16, 0, 4 * s(ph)), "Head": (-5 + 4 * s(2 * ph, 0.2), 0, 0), "Jaw": (14 + 5 * s(2 * ph), 0, 0),
         "Tail1": (8 + 6 * s(2 * ph, -0.1), 0, 12 * s(ph, -0.05)), "Tail2": (0, 0, 15 * s(ph, -0.15)),
         "Tail3": (0, 0, 18 * s(ph, -0.25)), **sym("Ear", -30 + 5 * s(2 * ph), -6, 0),
         "loc": {"Hips": (0, 0, -0.04 + 0.05 * c(2 * ph))}}
    p["UpperArm_L"] = (-40 * s(ph, 0.25), 12, 0)
    p["UpperArm_R"] = (40 * s(ph, 0.25), -12, 0)
    p["Forearm_L"] = (-40 - 15 * s(ph, 0.3), 0, 0)
    p["Forearm_R"] = (-40 + 15 * s(ph, 0.3), 0, 0)
    p["Hand_L"] = (-10 + 10 * s(ph, 0.4), 0, 0)
    p["Hand_R"] = (-10 - 10 * s(ph, 0.4), 0, 0)
    ik = {}
    for leg, off in (("L", 0.0), ("R", 0.5)):
        q = ph + off
        dy = -0.36 * c(q)
        lift = 0.22 * max(0.0, -s(q)) ** 0.8
        ik[leg] = (0, dy, lift, 25 * max(0.0, -s(q)))
    p["ik"] = ik
    return p


def idle(ph):
    flick_l = 28 * math.exp(-((ph - 0.25) / 0.03) ** 2)
    flick_r = 28 * math.exp(-((ph - 0.65) / 0.03) ** 2)
    return merge(HUNCH, {
        "Chest": (4 * s(2 * ph), 0, 2 * s(ph)), "Spine": (8 + 2 * s(2 * ph, 0.1), 0, 0),
        "Neck": (-8, 0, 12 * s(ph)), "Head": (-4 * s(2 * ph, 0.1), 0, 6 * s(ph, 0.08)),
        "Jaw": (10 + 6 * s(2 * ph), 0, 0),
        "Ear_L": (-flick_l, 0, flick_l * 0.4), "Ear_R": (-flick_r, 0, -flick_r * 0.4),
        **sym("UpperArm", 5 * s(2 * ph), 7, 0), **sym("Forearm", -18 - 5 * s(2 * ph, 0.1), 0, 0),
        **sym("Hand", -10 - 6 * s(2 * ph, 0.2), 0, 0),
        "Tail1": (5, 0, 10 * s(ph)), "Tail2": (0, 0, 12 * s(ph, -0.08)), "Tail3": (0, 0, 14 * s(ph, -0.16)),
        "loc": {"Hips": (0.02 * s(ph), 0, -0.03 + 0.012 * s(2 * ph))}})


def animate(w):
    w.action("Idle", cycle(24, 90, idle), loop=True)
    w.action("Run", cycle(16, 18, run_pose), loop=True)

    def swipe(right):
        k = 1 if right else -1    # зеркало для левой руки
        arm, fore, hand = ("UpperArm_R", "Forearm_R", "Hand_R") if right else ("UpperArm_L", "Forearm_L", "Hand_L")
        other = "UpperArm_L" if right else "UpperArm_R"
        antic = merge(HUNCH, EARS_BACK, {arm: (0, 80 * k, -20 * k), fore: (-50, 0, 0), "Chest": (0, 0, -15 * k),
                                         "Jaw": (20, 0, 0), "loc": {"Hips": (0, 0.03, -0.03)}})
        wind = merge(HUNCH, EARS_BACK, {arm: (0, 115 * k, -40 * k), fore: (-65, 0, 0), hand: (-30, 0, 0),
                                        other: (-30, 0, 0), "Chest": (0, 0, -28 * k), "Spine": (2, 0, -12 * k),
                                        "Jaw": (30, 0, 0), "loc": {"Hips": (0, 0.06, -0.05)}})
        hit = merge(HUNCH, EARS_BACK, {arm: (-80, 0, 35 * k), fore: (-12, 0, 0), hand: (20, 0, 0),
                                       other: (20, 0, 0), "Chest": (10, 0, 30 * k), "Spine": (18, 0, 14 * k),
                                       "Jaw": (38, 0, 0), "Tail2": (0, 0, -20 * k),
                                       "loc": {"Hips": (0, -0.22, -0.09)}})
        follow = merge(hit, {arm: (-60, 0, 80 * k), fore: (-30, 0, 0), "Chest": (10, 0, 40 * k),
                             "Tail2": (0, 0, -30 * k), "Tail3": (0, 0, -25 * k)})
        settle = merge(HUNCH, {arm: (-15, 0, 25 * k), fore: (-25, 0, 0), "Chest": (4, 0, 12 * k),
                               "loc": {"Hips": (0, -0.12, -0.05)}})
        return [(0, HUNCH), (3, antic), (6, wind), (9, hit), (12, follow), (15, settle), (20, HUNCH)]
    w.action("Claw1", swipe(True))
    w.action("Claw2", swipe(False))
    up = merge(HUNCH, EARS_BACK, {**sym("UpperArm", -165, -15, 0), **sym("Forearm", -35, 0, 0),
                                  **sym("Hand", -25, 0, 0), "Spine": (-14, 0, 0), "Chest": (-10, 0, 0),
                                  "Neck": (-12, 0, 0), "Jaw": (45, 0, 0), "Tail1": (25, 0, 0),
                                  "loc": {"Hips": (0, 0.06, 0.02)}})
    down = merge(HUNCH, EARS_BACK, {**sym("UpperArm", -45, 10, 0), **sym("Forearm", -5, 0, 0),
                                    **sym("Hand", 25, 0, 0), "Spine": (30, 0, 0), "Chest": (14, 0, 0),
                                    "Neck": (-26, 0, 0), "Jaw": (12, 0, 0), "Tail1": (-10, 0, 0),
                                    "loc": {"Hips": (0, -0.3, -0.16)}})
    w.action("Claw3", [(0, HUNCH), (5, merge(up, {**sym("UpperArm", -120, -10, 0)})), (9, up),
                       (12, merge(up, {"loc": {"Hips": (0, 0.0, 0.05)}})), (15, down),
                       (18, merge(down, {"loc": {"Hips": (0, -0.32, -0.19)}})), (22, down), (28, HUNCH)])
    w.action("Hurt", [(0, HUNCH),
                      (2, merge(HUNCH, EARS_BACK, {"Spine": (-12, 0, 10), "Chest": (-6, 0, 6), "Neck": (-28, 0, 10),
                                                   "Jaw": (34, 0, 0), **sym("UpperArm", 15, 25, 0),
                                                   "loc": {"Hips": (0, 0.1, 0)}})),
                      (5, merge(HUNCH, EARS_BACK, {"Spine": (-4, 0, 4), "Neck": (-14, 0, 4), "Jaw": (20, 0, 0),
                                                   "loc": {"Hips": (0, 0.06, 0)}})),
                      (10, HUNCH)])
    fallen = {"Hips": (88, 0, 10), "Spine": (5, 0, 0), "Neck": (-30, 0, 20), "Jaw": (30, 0, 0),
              **sym("UpperArm", -150, -20, 0), **sym("Thigh", 15, 5, 0), **sym("Shin", 10, 0, 0),
              **sym("Ear", -30, 0, 0), "Tail1": (-95, 0, 0), "Tail2": (-25, 0, 0),
              "loc": {"Hips": (0, -0.35, -0.86)}}
    w.action("Death", [(0, HUNCH),
                       (6, merge(HUNCH, EARS_BACK, {"Spine": (-18, 0, 0), "Neck": (-34, 0, 0), "Jaw": (48, 0, 0),
                                                    **sym("UpperArm", -40, 35, 0)})),
                       (11, merge(HUNCH, {"Spine": (10, 0, 10), "Neck": (-10, 0, 0), "Jaw": (30, 0, 0),
                                          **sym("UpperArm", 10, 20, 0), "loc": {"Hips": (0, -0.05, -0.15)}})),
                       (17, merge(fallen, {"Hips": (60, 0, 5), "loc": {"Hips": (0, -0.25, -0.5)}})),
                       (21, merge(fallen, {"Hips": (92, 0, 10), "loc": {"Hips": (0, -0.36, -0.84)}})),
                       (25, merge(fallen, {"Neck": (-24, 0, 20)})), (32, fallen)], plant=False)


if __name__ == "__main__":
    w = build()
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    w.export(OUT_BLEND, OUT_GLB, "Idle")
    if "--preview" in sys.argv:
        rk.render_beauty(w, "Idle", 0, os.path.join(HERE, "werewolf_closeup.png"), cam_dist=4.2, look_h=1.2,
                         cam_h=1.7, yaw=-40)
        rk.render_sheet(w, [("Idle", 0), ("Run", 0), ("Run", 5), ("Claw1", 6), ("Claw1", 9), ("Claw2", 12),
                            ("Claw3", 9), ("Claw3", 16), ("Hurt", 2), ("Death", 32)],
                        os.path.join(HERE, "werewolf_preview.png"), cam_dist=5.5, look_h=1.1, cam_h=1.5)
