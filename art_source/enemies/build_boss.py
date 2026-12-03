"""Тинозуб — босс подземелья. Своё существо «в духе» референса Art (зелёный рыболюд с оранжевым
плавником-гребнем, огромной зубастой пастью и коричневыми обмотками на руках), но не копия:
два выпученных глаза на макушке, нижняя челюсть-ковш с двумя рядами зубов, жаберные плавники на щеках,
спинной плавник, короткий хвост с плавником, перепончатые лапы и ракушки-наросты на плечах.

Запуск:  python3 art_source/enemies/build_boss.py [--preview]
Результат: art_source/enemies/Boss.blend и assets/enemies/boss/Boss.glb
Анимации: Idle, Walk (циклы), Swipe (удар лапой), Dive (нырок в землю), Emerge (выскок из-под земли),
Prep (присед перед прыжком), Leap (прыжок-захват), Grab (держит героя, цикл), Slam (бросок в пол),
Summon (рёв — призыв мальков), Hurt (оглушён, когда герой вырвался), Death.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rigkit as rk  # noqa: E402
from rigkit import c, cycle, merge, s, sym  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_BLEND = os.path.join(HERE, "Boss.blend")
OUT_GLB = os.path.join(REPO, "assets", "enemies", "boss", "Boss.glb")

PALETTE = {
    "Green": "62b04c",
    "GreenDark": "3f7f35",
    "Belly": "b5d673",
    "Crest": "f28d2e",
    "CrestDark": "d4621d",
    "Mouth": "7c2b2a",
    "Tongue": "c8584f",
    "Teeth": "f3ead2",
    "EyeWhite": "f6f0e6",
    "Iris": "ea6f22",
    "Pupil": "2a1a18",
    "Wrap": "6e3b2c",
    "WrapDark": "4d281f",
    "Claw": "e8dcc0",
    "Shell": "c9b28f",
}


def build():
    rk.reset_scene()
    b = rk.Creature("Boss", PALETTE)
    b.bone("Hips", (0, 0.1, 1.0), (0, 0.0, 1.32))
    b.bone("Spine", (0, 0.0, 1.32), (0, -0.2, 1.82), "Hips")
    b.bone("Head", (0, -0.2, 1.82), (0, -0.75, 2.0), "Spine")
    b.bone("Jaw", (0, -0.3, 1.72), (0, -0.88, 1.55), "Head")
    b.bone("Crest", (0, -0.35, 2.2), (0, 0.1, 2.38), "Head")
    b.bone("Tail", (0, 0.3, 1.0), (0, 0.75, 0.62), "Hips")
    for sx, sd in ((1, "L"), (-1, "R")):
        b.bone("UpperArm_" + sd, (0.44 * sx, -0.22, 1.75), (0.64 * sx, -0.28, 1.30), "Spine")
        b.bone("Forearm_" + sd, (0.64 * sx, -0.28, 1.30), (0.74 * sx, -0.48, 0.92), "UpperArm_" + sd)
        b.bone("Hand_" + sd, (0.74 * sx, -0.48, 0.92), (0.76 * sx, -0.66, 0.64), "Forearm_" + sd)
        b.bone("Thigh_" + sd, (0.24 * sx, 0.08, 1.0), (0.32 * sx, -0.16, 0.56), "Hips")
        b.bone("Shin_" + sd, (0.32 * sx, -0.16, 0.56), (0.32 * sx, 0.1, 0.16), "Thigh_" + sd)
        b.bone("Foot_" + sd, (0.32 * sx, 0.1, 0.16), (0.32 * sx, -0.18, 0.04), "Shin_" + sd)
    b.legs = {"L": ("Thigh_L", "Shin_L", "Foot_L"), "R": ("Thigh_R", "Shin_R", "Foot_R")}

    # ---------------- тело
    b.blob("Hips", "Green", (0, 0.03, 1.12), radii=(0.32, 0.28, 0.24))
    b.blob("Spine", "Green", (0, -0.08, 1.48), radii=(0.4, 0.34, 0.4), soft=0.35)
    b.blob("Spine", "Belly", (0, -0.27, 1.40), radii=(0.28, 0.17, 0.32))
    for i in range(4):  # складки на брюхе
        b.blob("Spine", "Green", (0, -0.36 + i * 0.005, 1.22 + i * 0.12), radii=(0.24 - i * 0.02, 0.05, 0.02))
    # ракушки-наросты на плечах
    for sx in (1, -1):
        for k, (dx, dy, dz, r) in enumerate(((0.36, -0.05, 1.8, 0.07), (0.3, 0.08, 1.74, 0.055),
                                              (0.42, 0.04, 1.68, 0.05))):
            b.spike("Spine", "Shell", (dx * sx, dy, dz - 0.03), (dx * sx * 1.12, dy + 0.03, dz + 0.09), r, seg=7)
    # спинной плавник: лучи + перепонка
    for i in range(6):
        y = -0.02 + i * 0.07
        z = 1.82 - i * 0.12
        bone = "Spine" if i < 4 else "Hips"
        b.tuft(bone, "Crest" if i % 2 == 0 else "CrestDark", (0, y + 0.18, z), (0, 1.0, 0.5 - i * 0.08),
               0.28 - i * 0.02, 0.12, normal=(1, 0, 0), flat=0.18)
    # ---------------- голова (большая, переходит в тело)
    b.blob("Head", "Green", (0, -0.42, 1.98), radii=(0.38, 0.36, 0.3), soft=0.25)
    b.blob("Head", "Green", (0, -0.66, 1.9), radii=(0.32, 0.2, 0.16))
    b.blob("Head", "Mouth", (0, -0.62, 1.76), radii=(0.27, 0.2, 0.1))
    b.blob("Head", "GreenDark", (0, -0.79, 1.9), radii=(0.24, 0.06, 0.08))
    # верхние зубы (два ряда, неровные)
    for i in range(11):
        a = math.radians(-75 + 15 * i)
        r = 0.27
        x, y = math.sin(a) * r, -0.6 - math.cos(a) * 0.2
        ln = 0.09 if i in (2, 8) else 0.06 + 0.015 * (i % 2)
        b.spike("Head", "Teeth", (x, y, 1.79), (x * 1.02, y - 0.015, 1.79 - ln), 0.028, seg=5)
    # глаза на макушке
    for sx in (1, -1):
        b.blob("Head", "Green", (0.2 * sx, -0.52, 2.2), radii=(0.14, 0.13, 0.12))
        b.blob("Head", "EyeWhite", (0.21 * sx, -0.58, 2.26), radii=(0.12, 0.11, 0.12))
        b.blob("Head", "Iris", (0.235 * sx, -0.675, 2.285), radii=(0.065, 0.03, 0.065), rot=(10, 0, 18 * sx))
        b.blob("Head", "Pupil", (0.24 * sx, -0.698, 2.29), radii=(0.03, 0.012, 0.04), rot=(10, 0, 18 * sx))
        b.blob("Head", "Green", (0.21 * sx, -0.58, 2.33), radii=(0.12, 0.1, 0.05), rot=(-15, 0, 0))   # веко
        # жаберные плавники на щеках
        for k in range(3):
            b.tuft("Head", "Crest" if k != 1 else "CrestDark", (0.34 * sx, -0.3 + k * 0.04, 1.95 - k * 0.08),
                   (sx * 1.0, 0.5, 0.25 - k * 0.25), 0.3 - k * 0.04, 0.12, normal=(0, 0, 1), flat=0.18)
        # жабры
        for k in range(3):
            b.box("Head", "GreenDark", (0.33 * sx, -0.18 + k * 0.06, 1.78), (0.02, 0.018, 0.16), rot=(0, 0, 0))
    # гребень (на кости Crest — колышется)
    for i in range(7):
        y = -0.4 + i * 0.09
        z = 2.24 - abs(i - 2) * 0.03
        ln = 0.42 - abs(i - 2) * 0.04
        b.tuft("Crest", "Crest" if i % 2 == 0 else "CrestDark", (0, y, z), (0, 0.8, 0.9 - i * 0.05), ln, 0.15,
               normal=(1, 0, 0), flat=0.16)
    for sx in (1, -1):
        for i in range(3):
            b.tuft("Crest", "Crest", (0.08 * sx, -0.2 + i * 0.12, 2.2), (0.4 * sx, 0.9, 0.6), 0.33, 0.13,
                   normal=(1, 0, 0.6 * sx), flat=0.16)
    # нижняя челюсть-ковш
    b.blob("Jaw", "Green", (0, -0.58, 1.6), radii=(0.33, 0.3, 0.12), soft=0.0)
    b.blob("Jaw", "Mouth", (0, -0.6, 1.67), radii=(0.27, 0.24, 0.05))
    b.blob("Jaw", "Tongue", (0, -0.55, 1.69), radii=(0.15, 0.16, 0.04))
    for i in range(12):
        a = math.radians(-80 + 160 * i / 11)
        x, y = math.sin(a) * 0.29, -0.6 - math.cos(a) * 0.25
        ln = 0.12 if i in (1, 10) else 0.07 + 0.02 * (i % 2)
        b.spike("Jaw", "Teeth", (x, y, 1.66), (x, y - 0.02, 1.66 + ln), 0.03, seg=5)
    # ---------------- руки
    for sx, sd in ((1, "L"), (-1, "R")):
        b.limb("UpperArm_" + sd, "Green", (0.44 * sx, -0.22, 1.78), (0.64 * sx, -0.28, 1.30), 0.12, 0.08)
        b.tuft("UpperArm_" + sd, "Crest", (0.6 * sx, -0.22, 1.42), (0.5 * sx, 1.0, -0.2), 0.22, 0.09,
               normal=(0, 0, 1), flat=0.2)
        b.limb("Forearm_" + sd, "Green", (0.64 * sx, -0.28, 1.32), (0.74 * sx, -0.48, 0.92), 0.08, 0.075)
        # обмотки на запястьях
        b.limb("Forearm_" + sd, "Wrap", (0.705 * sx, -0.4, 1.07), (0.745 * sx, -0.5, 0.89), 0.11, 0.1, soft=0.0)
        b.limb("Forearm_" + sd, "WrapDark", (0.69 * sx, -0.37, 1.13), (0.705 * sx, -0.4, 1.07), 0.1, 0.11,
               soft=0.0)
        b.blob("Hand_" + sd, "Wrap", (0.76 * sx, -0.56, 0.8), radii=(0.12, 0.1, 0.13))
        for k in range(4):
            a = math.radians(-50 + 33 * k)
            fx = 0.76 * sx + math.sin(a) * 0.09 * sx
            fy = -0.6 - math.cos(a) * 0.05
            tip = (fx * 1.03, fy - 0.12, 0.5)
            b.limb("Hand_" + sd, "Wrap", (fx, fy, 0.75), tip, 0.04, 0.03, seg=6, soft=0.0)
            b.spike("Hand_" + sd, "Claw", tip, (tip[0], tip[1] - 0.06, tip[2] - 0.1), 0.03, seg=5)
        b.limb("Hand_" + sd, "Wrap", (0.68 * sx, -0.6, 0.82), (0.62 * sx, -0.72, 0.66), 0.04, 0.03, seg=6, soft=0.0)
        # ---------------- ноги
        b.limb("Thigh_" + sd, "Green", (0.24 * sx, 0.08, 1.02), (0.32 * sx, -0.16, 0.56), 0.12, 0.08)
        b.limb("Shin_" + sd, "Green", (0.32 * sx, -0.16, 0.56), (0.32 * sx, 0.1, 0.16), 0.08, 0.06)
        b.limb("Foot_" + sd, "Green", (0.32 * sx, 0.1, 0.16), (0.32 * sx, -0.18, 0.04), 0.06, 0.06)
        b.blob("Foot_" + sd, "GreenDark", (0.32 * sx, -0.22, 0.035), radii=(0.14, 0.15, 0.035))
        for k in range(3):
            a = math.radians(-35 + 35 * k)
            p = (0.32 * sx + math.sin(a) * 0.1, -0.3 - math.cos(a) * 0.05, 0.03)
            b.spike("Foot_" + sd, "Claw", p, (p[0] + math.sin(a) * 0.04, p[1] - 0.1, 0.0), 0.025, seg=5)
    # ---------------- хвост
    b.limb("Tail", "Green", (0, 0.2, 1.05), (0, 0.72, 0.64), 0.17, 0.06)
    b.tuft("Tail", "Crest", (0, 0.68, 0.68), (0, 1.0, 0.1), 0.35, 0.18, normal=(1, 0, 0), flat=0.16)
    b.build()
    animate(b)
    return b


def walk_pose(ph):
    p = {"Hips": (0, 6 * s(ph), 8 * s(ph)), "Spine": (10, -6 * s(ph), -6 * s(ph)), "Head": (-8, 3 * s(ph), 0),
         "Jaw": (10 + 4 * s(ph, 0.25), 0, 0), "Crest": (4 * s(ph, 0.25), 0, 0),
         "UpperArm_L": (-25 * s(ph, 0.25), 12, 0), "UpperArm_R": (25 * s(ph, 0.25), -12, 0),
         **sym("Forearm", -25, 0, 0), "Tail": (0, 0, 15 * s(ph)),
         "loc": {"Hips": (0, 0, -0.06 + 0.05 * c(2 * ph))}}
    ik = {}
    for leg, off in (("L", 0.0), ("R", 0.5)):
        q = ph + off
        ik[leg] = (0, -0.3 * c(q), 0.18 * max(0.0, -s(q)), 15 * max(0.0, -s(q)))
    p["ik"] = ik
    return p


def animate(b):
    base = {"Spine": (8, 0, 0), "Head": (-6, 0, 0), "Jaw": (12, 0, 0), **sym("UpperArm", 0, 8, 0),
            **sym("Forearm", -20, 0, 0)}
    b.action("Idle", cycle(4, 60, lambda ph: merge(base, {
        "Spine": (8 + 2 * s(ph), 0, 2 * s(ph, 0.2)), "Head": (-6 - 2 * s(ph, 0.1), 0, 4 * s(ph)),
        "Jaw": (14 + 6 * s(ph), 0, 0), "Crest": (6 * s(ph, 0.3), 0, 0), "Tail": (0, 0, 10 * s(ph)),
        **sym("UpperArm", 3 * s(ph), 10, 0), **sym("Forearm", -22 - 5 * s(ph, 0.2), 0, 0),
        "loc": {"Hips": (0, 0, -0.04 + 0.015 * s(ph))}})), loop=True)
    b.action("Walk", cycle(8, 30, walk_pose), loop=True)
    wind = merge(base, {"UpperArm_R": (0, 105, -40), "Forearm_R": (-70, 0, 0), "Spine": (4, 0, -25),
                        "Head": (-10, 0, 10), "Jaw": (35, 0, 0), "loc": {"Hips": (0, 0.08, -0.05)}})
    hit = merge(base, {"UpperArm_R": (-85, 0, 40), "Forearm_R": (-15, 0, 0), "Spine": (20, 0, 30),
                       "Jaw": (40, 0, 0), "loc": {"Hips": (0, -0.25, -0.1)}})
    follow = merge(hit, {"UpperArm_R": (-60, 0, 80), "Forearm_R": (-35, 0, 0), "Spine": (20, 0, 38)})
    b.action("Swipe", [(0, base), (9, wind), (12, hit), (16, follow), (26, base)])
    crouch = merge(base, {"Spine": (25, 0, 0), "Head": (-20, 0, 0), "Jaw": (20, 0, 0),
                          **sym("UpperArm", 30, 20, 0), **sym("Forearm", -40, 0, 0),
                          "loc": {"Hips": (0, 0.1, -0.32)}})
    dive = merge(base, {"Spine": (55, 0, 0), "Head": (20, 0, 0), "Jaw": (0, 0, 0), "Crest": (-25, 0, 0),
                        **sym("UpperArm", -175, -10, 0), **sym("Forearm", -5, 0, 0), "Tail": (40, 0, 0),
                        "loc": {"Hips": (0, -0.2, 0.2)}})
    b.action("Dive", [(0, base), (8, crouch), (13, dive), (21, dive)])
    burst = merge(base, {"Spine": (-20, 0, 0), "Head": (-30, 0, 0), "Jaw": (55, 0, 0), "Crest": (20, 0, 0),
                         **sym("UpperArm", -165, -15, 0), **sym("Forearm", -10, 0, 0), "loc": {"Hips": (0, 0, 0.1)}})
    spread = merge(base, {"Spine": (-10, 0, 0), "Head": (-25, 0, 0), "Jaw": (50, 0, 0),
                          **sym("UpperArm", -20, -100, 0), **sym("Forearm", -40, 0, 0)})
    b.action("Emerge", [(0, burst), (8, spread), (14, spread), (22, base)])
    prep = merge(crouch, {**sym("UpperArm", 50, -40, 0), **sym("Forearm", -50, 0, 0), "Jaw": (30, 0, 0)})
    b.action("Prep", [(0, base), (8, prep), (12, merge(prep, {"loc": {"Hips": (0, 0.12, -0.36)}})), (16, prep)])
    leap = merge(base, {"Spine": (15, 0, 0), "Head": (-20, 0, 0), "Jaw": (55, 0, 0), "Crest": (-20, 0, 0),
                        **sym("UpperArm", -85, -45, 0), **sym("Forearm", -20, 0, 0), "Tail": (30, 0, 0),
                        "ik": {"L": (0, 0.15, 0.4, -20), "R": (0, 0.25, 0.32, -20)}})
    b.action("Leap", [(0, prep), (4, leap), (10, leap)])
    hold = merge(base, {"Spine": (10, 0, 0), "Head": (-15, 0, 0), "Jaw": (40, 0, 0),
                        **sym("UpperArm", -70, 0, -25), **sym("Forearm", -45, 0, -10)})
    b.action("Grab", cycle(4, 20, lambda ph: merge(hold, {
        "Spine": (10 + 3 * s(ph), 0, 6 * s(ph)), "Jaw": (40 + 10 * s(ph, 0.25), 0, 0),
        "Crest": (10 * s(ph), 0, 0)})), loop=True)
    lift = merge(base, {"Spine": (-15, 0, 0), "Head": (-25, 0, 0), "Jaw": (50, 0, 0),
                        **sym("UpperArm", -170, 0, -10), **sym("Forearm", -25, 0, 0),
                        "loc": {"Hips": (0, 0.05, 0.05)}})
    slam = merge(base, {"Spine": (50, 0, 0), "Head": (-10, 0, 0), "Jaw": (30, 0, 0),
                        **sym("UpperArm", -40, 0, -15), **sym("Forearm", -10, 0, 0),
                        "loc": {"Hips": (0, -0.2, -0.3)}})
    b.action("Slam", [(0, hold), (10, lift), (13, lift), (16, slam), (24, slam), (32, base)])
    roar = merge(base, {"Spine": (-15, 0, 0), "Head": (-30, 0, 0), "Jaw": (60, 0, 0), "Crest": (25, 0, 0),
                        **sym("UpperArm", -30, -110, 0), **sym("Forearm", -30, 0, 0), "Tail": (30, 0, 0)})
    b.action("Summon", [(0, base), (8, roar), (12, merge(roar, {"Head": (-30, 0, 8)})),
                        (18, merge(roar, {"Head": (-30, 0, -8)})), (24, merge(roar, {"Head": (-30, 0, 8)})),
                        (30, roar), (38, base)])
    dazed = merge(base, {"Spine": (-12, 0, 10), "Head": (-20, 0, -10), "Jaw": (30, 0, 0),
                         **sym("UpperArm", 20, 30, 0), "loc": {"Hips": (0, 0.18, -0.05)}})
    b.action("Hurt", [(0, base), (3, dazed), (10, merge(dazed, {"Head": (-15, 0, 12)})), (16, base)])
    fallen = {"Hips": (-80, 0, 0), "Spine": (-10, 0, 0), "Head": (-10, 0, 15), "Jaw": (50, 0, 0),
              **sym("UpperArm", -60, -70, 0), **sym("Thigh", -60, 10, 0), **sym("Shin", 30, 0, 0),
              "Tail": (-60, 0, 0), "loc": {"Hips": (0, 0.3, -0.62)}}
    b.action("Death", [(0, base), (8, merge(roar, {"Jaw": (60, 0, 0)})), (18, merge(roar, {"Spine": (-30, 0, 0)})),
                       (30, merge(fallen, {"Hips": (-60, 0, 0), "loc": {"Hips": (0, 0.2, -0.4)}})),
                       (38, fallen), (46, fallen)], plant=False)


if __name__ == "__main__":
    b = build()
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    b.export(OUT_BLEND, OUT_GLB, "Idle")
    if "--preview" in sys.argv:
        rk.render_sheet(b, [("Idle", 0), ("Walk", 8), ("Swipe", 9), ("Swipe", 12), ("Dive", 13), ("Emerge", 8),
                            ("Prep", 12), ("Leap", 6), ("Grab", 0), ("Slam", 11), ("Slam", 18), ("Summon", 12),
                            ("Hurt", 6), ("Death", 46)],
                        os.path.join(HERE, "boss_preview.png"), cam_dist=6.5, look_h=1.3, cam_h=2.0)
