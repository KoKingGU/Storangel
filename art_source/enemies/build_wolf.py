"""Белый волк — обычный враг подземелья (по референсу Art: белая «перьевая» шерсть, пышная грива,
серые лапы, светлые когти, бирюзовые глаза, оскал).

Запуск:  python3 art_source/enemies/build_wolf.py [--preview]
Результат: art_source/enemies/Wolf.blend и assets/enemies/wolf/Wolf.glb
Анимации: Idle, Run (циклы), Bite (укус), Crouch (присед перед рывком), Leap (рывок в прыжке),
Hurt, Death.
"""
import math
import os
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
    "FurShade": "cdc6bb",
    "Leg": "a9a4a3",
    "Claw": "dcc07f",
    "Nose": "6a3d33",
    "Mouth": "b9463b",
    "Teeth": "f3ecdc",
    "Eye": "4ff0dc",
    "Ear": "c7837a",
}


def build():
    rk.reset_scene()
    w = rk.Creature("Wolf", PALETTE)
    # ---------------- скелет (смотрит в −Y)
    w.bone("Hips", (0, 0.38, 0.80), (0, 0.05, 0.84))
    w.bone("Chest", (0, 0.05, 0.84), (0, -0.36, 0.90), "Hips")
    w.bone("Neck", (0, -0.36, 0.92), (0, -0.60, 1.10), "Chest")
    w.bone("Head", (0, -0.60, 1.10), (0, -0.95, 1.06), "Neck")
    w.bone("Jaw", (0, -0.74, 1.01), (0, -1.00, 0.98), "Head")
    w.bone("Tail1", (0, 0.46, 0.86), (0, 0.78, 0.86), "Hips")
    w.bone("Tail2", (0, 0.78, 0.86), (0, 1.08, 0.74), "Tail1")
    for sx, sd in ((1, "L"), (-1, "R")):
        x = 0.17 * sx
        w.bone("FrontUp_" + sd, (x, -0.28, 0.76), (x, -0.25, 0.42), "Chest")
        w.bone("FrontLow_" + sd, (x, -0.25, 0.42), (x, -0.30, 0.08), "FrontUp_" + sd)
        w.bone("FrontPaw_" + sd, (x, -0.30, 0.08), (x, -0.42, 0.04), "FrontLow_" + sd)
        w.bone("BackUp_" + sd, (x, 0.34, 0.76), (x, 0.20, 0.44), "Hips")
        w.bone("BackLow_" + sd, (x, 0.20, 0.44), (x, 0.40, 0.17), "BackUp_" + sd)
        w.bone("BackPaw_" + sd, (x, 0.40, 0.17), (x, 0.36, 0.06), "BackLow_" + sd)
    w.legs = {
        "FL": ("FrontUp_L", "FrontLow_L", "FrontPaw_L"), "FR": ("FrontUp_R", "FrontLow_R", "FrontPaw_R"),
        "BL": ("BackUp_L", "BackLow_L", "BackPaw_L"), "BR": ("BackUp_R", "BackLow_R", "BackPaw_R"),
    }

    # ---------------- тело
    w.blob("Hips", "Fur", (0, 0.28, 0.81), radii=(0.20, 0.27, 0.22))
    w.blob("Chest", "Fur", (0, -0.12, 0.86), radii=(0.26, 0.36, 0.29), soft=0.3)
    w.blob("Chest", "Fur", (0, -0.32, 0.74), radii=(0.20, 0.16, 0.24))
    w.blob("Neck", "Fur", (0, -0.47, 1.00), radii=(0.21, 0.19, 0.23), soft=0.3)
    # грива: кольца «перьев» шерсти назад и наружу
    for ring, (y0, rad, bone, ln) in enumerate(((-0.60, 0.20, "Neck", 0.24), (-0.46, 0.25, "Neck", 0.30),
                                                (-0.28, 0.28, "Chest", 0.30), (-0.10, 0.27, "Chest", 0.24))):
        n = 11
        for i in range(n):
            a = math.radians(-120 + 240 * i / (n - 1) + ring * 9)
            sx, sz = math.sin(a), math.cos(a)
            base = (sx * rad * 0.85, y0, 0.98 - ring * 0.05 + sz * rad * 0.9)
            d = (sx * 0.4, 1.0, sz * 0.3 - 0.2)
            mat = "Fur" if (i + ring) % 3 else "FurShade"
            w.tuft(bone, mat, base, d, ln, 0.12, normal=(sx, 0, sz))
    # грудь — пучки вниз
    for i in range(5):
        x = (i - 2) * 0.07
        w.tuft("Chest", "Fur", (x, -0.42, 0.68), (x * 0.8, 0.3, -1.0), 0.24, 0.09, normal=(x, -1, 0))
    # гребень по спине
    for i in range(6):
        y = -0.05 + i * 0.09
        bone = "Chest" if y < 0.05 else "Hips"
        w.tuft(bone, "FurShade" if i % 2 else "Fur", (0, y, 1.06 - i * 0.025), (0, 1.0, 0.4), 0.22, 0.09)
    # бока
    for side in (1, -1):
        for i in range(4):
            y = -0.05 + i * 0.12
            w.tuft("Chest" if y < 0.05 else "Hips", "FurShade", (side * 0.2, y, 0.76), (side * 0.3, 1.0, -0.5),
                   0.2, 0.09, normal=(side, 0, -0.3))

    # ---------------- голова
    w.blob("Head", "Fur", (0, -0.72, 1.14), radii=(0.15, 0.17, 0.13))
    w.blob("Head", "Fur", (0, -0.91, 1.085), radii=(0.075, 0.15, 0.06), rot=(6, 0, 0))
    w.blob("Head", "Nose", (0, -1.045, 1.095), radii=(0.04, 0.035, 0.03))
    w.blob("Head", "Mouth", (0, -0.90, 1.035), radii=(0.068, 0.13, 0.02))
    w.mirror(w.blob, "Head", "Fur", (0.07, -0.82, 1.195), radii=(0.06, 0.07, 0.03), rot=(0, -15, -10))
    w.mirror(w.blob, "Head", "Eye", (0.075, -0.855, 1.165), radii=(0.022, 0.03, 0.017), rot=(0, -10, -15))
    w.mirror(w.spike, "Head", "Fur", (0.085, -0.66, 1.22), (0.13, -0.60, 1.43), 0.065, flat=0.45)
    w.mirror(w.spike, "Head", "Ear", (0.088, -0.675, 1.235), (0.125, -0.625, 1.39), 0.042, flat=0.3)
    for side in (1, -1):
        for i in range(3):
            w.tuft("Head", "Fur", (side * 0.12, -0.76 + i * 0.05, 1.08 + i * 0.04), (side * 0.7, 1.0, -0.2 + i * 0.3),
                   0.18, 0.08, normal=(side, 0, 0.2))
        # верхние зубы и клыки
        for i in range(4):
            y = -0.85 - i * 0.045
            w.spike("Head", "Teeth", (side * 0.055, y, 1.04), (side * 0.055, y, 1.0), 0.014, seg=4)
        w.spike("Head", "Teeth", (side * 0.045, -1.0, 1.045), (side * 0.045, -1.0, 0.975), 0.018, seg=4)
    # затылок
    for i in range(5):
        a = math.radians(-60 + 30 * i)
        w.tuft("Head", "Fur", (math.sin(a) * 0.1, -0.66, 1.2 + math.cos(a) * 0.04), (math.sin(a) * 0.4, 1.0, 0.45),
               0.22, 0.09, normal=(math.sin(a), 0, 1))
    # нижняя челюсть
    w.blob("Jaw", "Fur", (0, -0.875, 0.985), radii=(0.06, 0.13, 0.035))
    w.blob("Jaw", "Mouth", (0, -0.875, 1.005), radii=(0.05, 0.11, 0.018))
    for side in (1, -1):
        for i in range(3):
            y = -0.86 - i * 0.045
            w.spike("Jaw", "Teeth", (side * 0.045, y, 1.0), (side * 0.045, y, 1.035), 0.012, seg=4)
    for i in range(3):
        w.tuft("Jaw", "Fur", ((i - 1) * 0.035, -0.82, 0.96), ((i - 1) * 0.3, 0.3, -1.0), 0.11, 0.035)

    # ---------------- хвост
    w.blob("Tail1", "Fur", (0, 0.62, 0.88), radii=(0.08, 0.19, 0.08), soft=0.3)
    w.blob("Tail2", "Fur", (0, 0.92, 0.81), radii=(0.11, 0.2, 0.11), soft=0.3)
    for i in range(7):
        a = i * 2.3
        bone = "Tail1" if i < 3 else "Tail2"
        y = 0.6 + i * 0.075
        z = 0.9 - max(0, i - 3) * 0.035
        w.tuft(bone, "Fur" if i % 2 else "FurShade", (math.sin(a) * 0.06, y, z + math.cos(a) * 0.06),
               (math.sin(a) * 0.35, 1.0, math.cos(a) * 0.35), 0.24, 0.1, normal=(math.sin(a), 0, math.cos(a)))

    # ---------------- лапы
    for sx, sd in ((1, "L"), (-1, "R")):
        x = 0.17 * sx
        w.limb("FrontUp_" + sd, "Leg", (x, -0.28, 0.80), (x, -0.25, 0.42), 0.1, 0.07)
        w.limb("FrontLow_" + sd, "Leg", (x, -0.25, 0.43), (x, -0.30, 0.08), 0.065, 0.05)
        w.tuft("FrontUp_" + sd, "Fur", (x, -0.2, 0.52), (0, 1.0, -0.6), 0.16, 0.07, normal=(sx, 0, 0))
        w.blob("FrontPaw_" + sd, "Leg", (x, -0.355, 0.045), radii=(0.07, 0.09, 0.045))
        w.limb("BackUp_" + sd, "Leg", (x, 0.34, 0.80), (x, 0.20, 0.44), 0.12, 0.075)
        w.blob("BackUp_" + sd, "Fur", (x * 1.05, 0.33, 0.66), radii=(0.09, 0.15, 0.17))
        w.limb("BackLow_" + sd, "Leg", (x, 0.20, 0.44), (x, 0.40, 0.17), 0.07, 0.05)
        w.limb("BackPaw_" + sd, "Leg", (x, 0.40, 0.17), (x, 0.37, 0.06), 0.05, 0.05)
        w.blob("BackPaw_" + sd, "Leg", (x, 0.32, 0.045), radii=(0.065, 0.085, 0.045))
        for paw, py in (("FrontPaw_" + sd, -0.42), ("BackPaw_" + sd, 0.25)):
            for k in range(4):
                cx = x + (k - 1.5) * 0.032
                w.spike(paw, "Claw", (cx, py, 0.045), (cx, py - 0.07, 0.0), 0.016, seg=4)
            # «манжеты» шерсти над лапой
            for k in range(5):
                a = math.radians(-100 + 50 * k)
                yb = py + (0.08 if paw.startswith("Front") else 0.06)
                w.tuft(paw, "FurShade", (x + math.sin(a) * 0.05, yb + math.cos(a) * 0.04, 0.12),
                       (math.sin(a) * 0.6, math.cos(a) * 0.6, -1.0), 0.11, 0.06,
                       normal=(math.sin(a), math.cos(a), 0))
    rig, obj = w.build()
    animate(w)
    return w


def gallop(ph):
    p = merge(
        {"Chest": (6 * s(ph), 0, 0), "Hips": (-4 * c(ph), 0, 0),
         "Neck": (-8 * s(ph), 0, 0), "Head": (6 * s(ph), 0, 0), "Jaw": (10, 0, 0),
         "Tail1": (18 + 8 * s(ph), 0, 0), "Tail2": (-8 + 10 * s(ph, 0.15), 0, 0),
         "loc": {"Hips": (0, 0, 0.05 * s(ph, 0.25))}},
    )
    ik = {}
    for leg, off, amp in (("FL", 0.0, 0.24), ("FR", 0.08, 0.24), ("BL", 0.5, 0.22), ("BR", 0.58, 0.22)):
        q = ph + off
        dy = -amp * c(q)                  # вперёд (−Y) в начале цикла
        lift = 0.14 * max(0.0, -s(q))     # лапа поднята, пока идёт вперёд
        ik[leg] = (0, dy, lift - 0.05 * s(ph, 0.25), 25 * max(0.0, -s(q)))
    p["ik"] = ik
    return p


def animate(w):
    w.action("Idle", cycle(4, 60, lambda ph: {
        "Chest": (2 * s(ph), 0, 0), "Neck": (3 * s(ph, 0.1), 0, 4 * s(ph)), "Head": (-2 * s(ph), 0, 3 * s(ph, 0.2)),
        "Jaw": (6 + 4 * s(ph), 0, 0), "Tail1": (8, 0, 10 * s(ph)), "Tail2": (0, 0, 12 * s(ph, 0.2)),
        "loc": {"Hips": (0, 0, 0.01 * s(ph))}}), loop=True)
    w.action("Run", cycle(8, 16, gallop), loop=True)
    w.action("Bite", [
        (0, {"Jaw": (6, 0, 0)}),
        (4, {"Neck": (-18, 0, 0), "Head": (-10, 0, 0), "Jaw": (38, 0, 0), "Chest": (-5, 0, 0),
             "loc": {"Hips": (0, 0.06, 0)}}),
        (8, {"Neck": (22, 0, 0), "Head": (14, 0, 0), "Jaw": (45, 0, 0), "Chest": (6, 0, 0),
             "loc": {"Hips": (0, -0.16, -0.03)}}),
        (10, {"Neck": (20, 0, 0), "Head": (12, 0, 0), "Jaw": (-2, 0, 0), "Chest": (6, 0, 0),
              "loc": {"Hips": (0, -0.18, -0.03)}}),
        (16, {"Jaw": (6, 0, 0)}),
    ])
    crouch = {"Neck": (18, 0, 0), "Head": (-14, 0, 0), "Jaw": (22, 0, 0), "Chest": (4, 0, 0),
              "Tail1": (-10, 0, 0), "Tail2": (-10, 0, 0), "loc": {"Hips": (0, 0.1, -0.2)}}
    w.action("Crouch", [(0, {"Jaw": (6, 0, 0)}), (6, crouch), (9, merge(crouch, {"loc": {"Hips": (0, 0.12, -0.22)}})),
                        (12, crouch)])
    leap = {"Neck": (0, 0, 0), "Head": (-6, 0, 0), "Jaw": (40, 0, 0), "Hips": (-8, 0, 0),
            "Tail1": (20, 0, 0), "Tail2": (10, 0, 0),
            "ik": {"FL": (0, -0.42, 0.38, 40), "FR": (0, -0.36, 0.34, 40),
                   "BL": (0, 0.30, 0.22, -30), "BR": (0, 0.36, 0.25, -30)},
            "loc": {"Hips": (0, 0, 0.05)}}
    w.action("Leap", [(0, crouch), (3, leap), (9, leap), (12, merge(leap, {"Jaw": (-2, 0, 0)}))])
    w.action("Hurt", [
        (0, {}),
        (2, {"Neck": (-20, 0, 10), "Head": (-10, 0, 0), "Jaw": (30, 0, 0), "loc": {"Hips": (0, 0.08, 0.02)}}),
        (8, {}),
    ])
    lie = {"Hips": (0, 82, 0), "loc": {"Hips": (0, 0, -0.56)},
           "Neck": (10, -15, 0), "Head": (0, -10, 0), "Jaw": (25, 0, 0), "Tail1": (-10, 0, 0),
           **sym("FrontUp", -20, 0, 0), **sym("BackUp", 10, 0, 0)}
    w.action("Death", [
        (0, {}),
        (5, {"Neck": (-25, 0, 0), "Jaw": (35, 0, 0), "loc": {"Hips": (0, 0.05, 0.03)}}),
        (14, merge(lie, {"loc": {"Hips": (0, 0, -0.45)}, "Hips": (0, 70, 0)})),
        (20, lie),
        (24, lie),
    ], plant=False)


if __name__ == "__main__":
    w = build()
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    w.export(OUT_BLEND, OUT_GLB, "Idle")
    if "--preview" in sys.argv:
        rk.render_sheet(w, [("Idle", 0), ("Run", 0), ("Run", 4), ("Run", 8), ("Bite", 4), ("Bite", 9),
                            ("Crouch", 9), ("Leap", 6), ("Hurt", 2), ("Death", 24)],
                        os.path.join(HERE, "wolf_preview.png"), cam_dist=4.2, look_h=0.6)
