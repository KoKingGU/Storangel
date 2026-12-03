"""Синий оборотень — сильный враг подземелья (по референсу Art: ходит на задних лапах, сутулый,
синяя шерсть с кремовыми пятнами, тёмно-синий пушистый хвост, длинные руки с чёрными когтями).

Запуск:  python3 art_source/enemies/build_werewolf.py [--preview]
Результат: art_source/enemies/Werewolf.blend и assets/enemies/werewolf/Werewolf.glb
Анимации: Idle, Run (циклы), Claw1 (правой), Claw2 (левой), Claw3 (двумя сверху), Hurt, Death.
"""
import math
import os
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
    "Cream": "eadcb8",
    "Claw": "1f2232",
    "Nose": "23252f",
    "Mouth": "a3354a",
    "Teeth": "f3ecdc",
    "Eye": "5ff2e6",
}


def build():
    rk.reset_scene()
    w = rk.Creature("Werewolf", PALETTE)
    w.bone("Hips", (0, 0.05, 1.05), (0, 0.0, 1.30))
    w.bone("Spine", (0, 0.0, 1.30), (0, -0.12, 1.60), "Hips")
    w.bone("Chest", (0, -0.12, 1.60), (0, -0.28, 1.88), "Spine")
    w.bone("Neck", (0, -0.30, 1.88), (0, -0.45, 2.0), "Chest")
    w.bone("Head", (0, -0.45, 2.0), (0, -0.80, 1.98), "Neck")
    w.bone("Jaw", (0, -0.58, 1.92), (0, -0.84, 1.88), "Head")
    w.bone("Tail1", (0, 0.15, 1.08), (0, 0.5, 0.85), "Hips")
    w.bone("Tail2", (0, 0.5, 0.85), (0, 0.85, 0.5), "Tail1")
    for sx, sd in ((1, "L"), (-1, "R")):
        w.bone("UpperArm_" + sd, (0.36 * sx, -0.22, 1.80), (0.46 * sx, -0.24, 1.36), "Chest")
        w.bone("Forearm_" + sd, (0.46 * sx, -0.24, 1.36), (0.50 * sx, -0.40, 0.98), "UpperArm_" + sd)
        w.bone("Hand_" + sd, (0.50 * sx, -0.40, 0.98), (0.50 * sx, -0.47, 0.76), "Forearm_" + sd)
        w.bone("Thigh_" + sd, (0.17 * sx, 0.05, 1.0), (0.20 * sx, -0.22, 0.62), "Hips")
        w.bone("Shin_" + sd, (0.20 * sx, -0.22, 0.62), (0.20 * sx, 0.12, 0.24), "Thigh_" + sd)
        w.bone("Foot_" + sd, (0.20 * sx, 0.12, 0.24), (0.20 * sx, -0.08, 0.05), "Shin_" + sd)
    w.legs = {"L": ("Thigh_L", "Shin_L", "Foot_L"), "R": ("Thigh_R", "Shin_R", "Foot_R")}

    # ---------------- торс
    w.blob("Hips", "Blue", (0, 0.04, 1.1), radii=(0.21, 0.17, 0.18))
    w.blob("Spine", "Blue", (0, -0.06, 1.45), radii=(0.22, 0.18, 0.22), soft=0.3)
    w.blob("Spine", "Cream", (0, -0.16, 1.42), radii=(0.15, 0.09, 0.18))
    w.blob("Chest", "Blue", (0, -0.2, 1.72), radii=(0.33, 0.24, 0.25), soft=0.3)
    w.mirror(w.blob, "Chest", "Cream", (0.12, -0.38, 1.67), radii=(0.12, 0.06, 0.11))
    w.mirror(w.blob, "Chest", "Blue", (0.33, -0.2, 1.80), radii=(0.16, 0.16, 0.15))
    w.mirror(w.blob, "Chest", "Cream", (0.4, -0.26, 1.72), radii=(0.07, 0.07, 0.06))
    # грива: спереди кремовая, сзади синяя и тёмно-синяя
    for ring, (z0, rad, ln) in enumerate(((2.02, 0.2, 0.26), (1.9, 0.27, 0.3), (1.78, 0.3, 0.28))):
        n = 12
        for i in range(n):
            a = math.radians(-150 + 300 * i / (n - 1) + ring * 8)
            sx, sy = math.sin(a), math.cos(a)        # sy>0 — назад
            base = (sx * rad, -0.26 + sy * rad * 0.8, z0)
            d = (sx * 0.5, 0.3 + sy * 0.5, -1.0 + max(0, sy) * 0.6)
            front = sy < -0.2
            mat = "Cream" if front else ("BlueDark" if (i + ring) % 3 == 0 else "Blue")
            bone = "Neck" if ring == 0 else "Chest"
            w.tuft(bone, mat, base, d, ln, 0.11, normal=(sx, sy, 0.3))
    for i in range(5):   # гребень по спине
        w.tuft("Spine" if i > 1 else "Chest", "BlueDark", (0, -0.05 + i * 0.03, 1.85 - i * 0.12),
               (0, 1.0, -0.4), 0.22, 0.1, normal=(0, 1, 0.5))
    # ---------------- голова
    w.blob("Neck", "Blue", (0, -0.38, 1.93), radii=(0.15, 0.14, 0.14), soft=0.3)
    w.blob("Head", "Blue", (0, -0.58, 2.03), radii=(0.14, 0.15, 0.12))
    w.blob("Head", "Cream", (0, -0.76, 1.97), radii=(0.065, 0.13, 0.055), rot=(4, 0, 0))
    w.blob("Head", "Nose", (0, -0.885, 1.99), radii=(0.035, 0.03, 0.027))
    w.blob("Head", "Mouth", (0, -0.75, 1.925), radii=(0.06, 0.12, 0.02))
    w.mirror(w.blob, "Head", "Blue", (0.065, -0.67, 2.07), radii=(0.055, 0.07, 0.028), rot=(0, -15, -10))
    w.mirror(w.blob, "Head", "Eye", (0.07, -0.70, 2.04), radii=(0.02, 0.028, 0.015), rot=(0, -10, -15))
    w.mirror(w.spike, "Head", "Blue", (0.08, -0.5, 2.1), (0.12, -0.42, 2.32), 0.06, flat=0.45)
    w.mirror(w.spike, "Head", "Cream", (0.083, -0.513, 2.11), (0.115, -0.445, 2.27), 0.038, flat=0.3)
    for side in (1, -1):
        for i in range(3):
            w.tuft("Head", "Cream", (side * 0.12, -0.62 + i * 0.05, 1.95 + i * 0.03), (side * 0.7, 1.0, -0.3 + i * 0.25),
                   0.2, 0.09, normal=(side, 0, 0.2))
        for i in range(4):
            y = -0.7 - i * 0.04
            w.spike("Head", "Teeth", (side * 0.05, y, 1.93), (side * 0.05, y, 1.895), 0.013, seg=4)
        w.spike("Head", "Teeth", (side * 0.04, -0.85, 1.935), (side * 0.04, -0.85, 1.87), 0.016, seg=4)
    for i in range(4):
        a = math.radians(-45 + 30 * i)
        w.tuft("Head", "Blue", (math.sin(a) * 0.09, -0.5, 2.1), (math.sin(a) * 0.3, 1.0, 0.4), 0.22, 0.1,
               normal=(math.sin(a), 0, 1))
    w.blob("Jaw", "Cream", (0, -0.72, 1.885), radii=(0.055, 0.12, 0.03))
    w.blob("Jaw", "Mouth", (0, -0.72, 1.905), radii=(0.045, 0.1, 0.016))
    for side in (1, -1):
        for i in range(3):
            y = -0.72 - i * 0.04
            w.spike("Jaw", "Teeth", (side * 0.04, y, 1.9), (side * 0.04, y, 1.93), 0.011, seg=4)
    # ---------------- руки
    for sx, sd in ((1, "L"), (-1, "R")):
        w.limb("UpperArm_" + sd, "Blue", (0.36 * sx, -0.22, 1.83), (0.46 * sx, -0.24, 1.36), 0.12, 0.085)
        w.limb("Forearm_" + sd, "Blue", (0.46 * sx, -0.24, 1.37), (0.50 * sx, -0.40, 0.98), 0.09, 0.07)
        w.blob("Forearm_" + sd, "Cream", (0.48 * sx, -0.36, 1.08), radii=(0.07, 0.06, 0.1))
        for k in range(4):   # шипы шерсти на предплечье
            t = 0.2 + k * 0.2
            px = (0.46 + 0.04 * t) * sx
            py = -0.24 - 0.16 * t + 0.07
            pz = 1.36 - 0.38 * t
            w.tuft("Forearm_" + sd, "BlueDark", (px + 0.04 * sx, py, pz), (0.6 * sx, 1.0, 0.2), 0.18, 0.06,
                   normal=(0, 0, 1))
        w.blob("Hand_" + sd, "Blue", (0.50 * sx, -0.45, 0.85), radii=(0.085, 0.075, 0.1))
        for k in range(4):
            fx = (0.5 + (k - 1.5) * 0.035) * sx
            w.limb("Hand_" + sd, "Blue", (fx, -0.47, 0.8), (fx, -0.53, 0.7), 0.028, 0.022, seg=6, soft=0.0)
            w.spike("Hand_" + sd, "Claw", (fx, -0.53, 0.71), (fx, -0.6, 0.6), 0.02, seg=5)
        # ---------------- ноги
        w.limb("Thigh_" + sd, "Blue", (0.17 * sx, 0.06, 1.05), (0.20 * sx, -0.22, 0.62), 0.15, 0.09)
        w.blob("Thigh_" + sd, "Blue", (0.2 * sx, -0.04, 0.85), radii=(0.12, 0.14, 0.17))
        w.limb("Shin_" + sd, "Blue", (0.20 * sx, -0.22, 0.62), (0.20 * sx, 0.12, 0.24), 0.08, 0.06)
        w.tuft("Shin_" + sd, "BlueDark", (0.2 * sx, 0.0, 0.42), (0, 1.0, 0.1), 0.16, 0.06, normal=(sx, 0, 0))
        w.limb("Foot_" + sd, "Cream", (0.20 * sx, 0.12, 0.24), (0.20 * sx, -0.08, 0.05), 0.06, 0.05)
        w.blob("Foot_" + sd, "Cream", (0.20 * sx, -0.13, 0.045), radii=(0.085, 0.11, 0.045))
        for k in range(3):
            fx = (0.2 + (k - 1) * 0.04) * sx
            w.spike("Foot_" + sd, "Claw", (fx, -0.22, 0.04), (fx, -0.3, 0.0), 0.018, seg=4)
    # ---------------- хвост
    w.blob("Tail1", "Blue", (0, 0.32, 0.97), radii=(0.09, 0.2, 0.09), rot=(-35, 0, 0), soft=0.3)
    w.blob("Tail2", "BlueDark", (0, 0.66, 0.68), radii=(0.13, 0.26, 0.13), rot=(-45, 0, 0), soft=0.3)
    for i in range(9):
        a = i * 2.2
        t = i / 8
        bone = "Tail1" if t < 0.35 else "Tail2"
        y = 0.25 + t * 0.6
        z = 1.0 - t * 0.48
        w.tuft(bone, "BlueDark" if i % 3 else "Blue", (math.sin(a) * 0.07, y, z + math.cos(a) * 0.07),
               (math.sin(a) * 0.4, 1.0, -0.8 + math.cos(a) * 0.4), 0.26, 0.11, normal=(math.sin(a), 0, math.cos(a)))
    w.build()
    animate(w)
    return w


def run_pose(ph):
    p = {"Hips": (0, 0, 5 * s(ph)), "Spine": (14, 0, -6 * s(ph)), "Chest": (6, 0, -5 * s(ph)),
         "Neck": (-14, 0, 0), "Head": (-4 + 3 * s(ph, 0.25), 0, 0), "Jaw": (12, 0, 0),
         "Tail1": (10 + 6 * s(ph, 0.25), 0, 10 * s(ph)), "Tail2": (0, 0, 14 * s(ph, 0.1)),
         **sym("UpperArm", 0, 0, 0), "loc": {"Hips": (0, 0, -0.04 + 0.05 * c(2 * ph))}}
    p["UpperArm_L"] = (-35 * s(ph, 0.25), 10, 0)
    p["UpperArm_R"] = (35 * s(ph, 0.25), -10, 0)
    p["Forearm_L"] = (-35 - 10 * s(ph, 0.25), 0, 0)
    p["Forearm_R"] = (-35 + 10 * s(ph, 0.25), 0, 0)
    ik = {}
    for leg, off in (("L", 0.0), ("R", 0.5)):
        q = ph + off
        dy = -0.34 * c(q)
        lift = 0.2 * max(0.0, -s(q))
        ik[leg] = (0, dy, lift + 0.0, 20 * max(0.0, -s(q)))
    p["ik"] = ik
    return p


def animate(w):
    hunch = {"Spine": (8, 0, 0), "Neck": (-8, 0, 0)}
    w.action("Idle", cycle(4, 60, lambda ph: merge(hunch, {
        "Chest": (3 * s(ph), 0, 0), "Head": (-3 * s(ph, 0.1), 0, 5 * s(ph)), "Jaw": (8 + 5 * s(ph), 0, 0),
        **sym("UpperArm", 4 * s(ph), 6, 0), **sym("Forearm", -15 - 4 * s(ph, 0.1), 0, 0),
        "Tail1": (5, 0, 8 * s(ph)), "Tail2": (0, 0, 10 * s(ph, 0.2)),
        "loc": {"Hips": (0, 0, -0.03 + 0.012 * s(ph))}})), loop=True)
    w.action("Run", cycle(8, 18, run_pose), loop=True)

    def swipe(right):
        k = 1 if right else -1    # зеркало для левой руки
        arm, fore = ("UpperArm_R", "Forearm_R") if right else ("UpperArm_L", "Forearm_L")
        wind = merge(hunch, {arm: (0, 110 * k, -35 * k), fore: (-60, 0, 0), "Chest": (0, 0, -25 * k),
                             "Spine": (2, 0, -10 * k), "Jaw": (25, 0, 0), "loc": {"Hips": (0, 0.06, -0.04)}})
        hit = merge(hunch, {arm: (-80, 0, 35 * k), fore: (-15, 0, 0), "Chest": (10, 0, 30 * k),
                            "Spine": (16, 0, 12 * k), "Jaw": (35, 0, 0), "loc": {"Hips": (0, -0.2, -0.08)}})
        follow = merge(hit, {arm: (-60, 0, 75 * k), fore: (-30, 0, 0), "Chest": (10, 0, 36 * k)})
        return [(0, hunch), (6, wind), (9, hit), (12, follow), (19, hunch)]
    w.action("Claw1", swipe(True))
    w.action("Claw2", swipe(False))
    up = merge(hunch, {**sym("UpperArm", -165, -15, 0), **sym("Forearm", -30, 0, 0), "Spine": (-12, 0, 0),
                       "Chest": (-8, 0, 0), "Neck": (-10, 0, 0), "Jaw": (40, 0, 0), "loc": {"Hips": (0, 0.05, 0.0)}})
    down = merge(hunch, {**sym("UpperArm", -45, 10, 0), **sym("Forearm", -5, 0, 0), "Spine": (28, 0, 0),
                         "Chest": (12, 0, 0), "Neck": (-25, 0, 0), "Jaw": (10, 0, 0),
                         "loc": {"Hips": (0, -0.28, -0.14)}})
    w.action("Claw3", [(0, hunch), (9, up), (12, merge(up, {"loc": {"Hips": (0, 0.0, 0.03)}})), (15, down),
                       (21, down), (28, hunch)])
    w.action("Hurt", [(0, hunch), (2, merge(hunch, {"Spine": (-10, 0, 8), "Neck": (-25, 0, 0), "Jaw": (30, 0, 0),
                                                     "loc": {"Hips": (0, 0.1, 0)}})), (9, hunch)])
    fallen = {"Hips": (88, 0, 10), "Spine": (5, 0, 0), "Neck": (-30, 0, 20), "Jaw": (30, 0, 0),
              **sym("UpperArm", -150, -20, 0), **sym("Thigh", 15, 5, 0), **sym("Shin", 10, 0, 0),
              "Tail1": (-70, 0, 0), "loc": {"Hips": (0, -0.35, -0.86)}}
    w.action("Death", [(0, hunch),
                       (6, merge(hunch, {"Spine": (-15, 0, 0), "Neck": (-30, 0, 0), "Jaw": (45, 0, 0),
                                         **sym("UpperArm", -40, 30, 0)})),
                       (16, merge(fallen, {"Hips": (60, 0, 5), "loc": {"Hips": (0, -0.25, -0.5)}})),
                       (22, fallen), (30, fallen)], plant=False)


if __name__ == "__main__":
    w = build()
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    w.export(OUT_BLEND, OUT_GLB, "Idle")
    if "--preview" in sys.argv:
        rk.render_sheet(w, [("Idle", 0), ("Run", 0), ("Run", 5), ("Claw1", 6), ("Claw1", 9), ("Claw2", 9),
                            ("Claw3", 9), ("Claw3", 16), ("Hurt", 2), ("Death", 30)],
                        os.path.join(HERE, "werewolf_preview.png"), cam_dist=5.5, look_h=1.1, cam_h=1.5)
