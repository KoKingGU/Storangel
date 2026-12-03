"""Малёк Тинозуба — маленькая рыбка на ножках (миньон босса во 2-й фазе).

Тело — цельная гладкая кожа (voxel remesh), тёмная спинка с пятнами, светлое брюхо, жаберные щели,
грудные плавники на своих костях (машут на бегу), спинной плавник с лучами, хвост из двух костей
с раздвоенным плавником, лягушачьи оранжевые ножки с перепончатыми трёхпалыми ступнями.

Запуск:  python3 art_source/enemies/build_fishling.py [--preview]
Результат: art_source/enemies/Fishling.blend и assets/enemies/fishling/Fishling.glb
Анимации: Run (цикл), Prep (замер перед прыжком, дрожит), Leap (прыжок-укус), Death.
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
OUT_BLEND = os.path.join(HERE, "Fishling.blend")
OUT_GLB = os.path.join(REPO, "assets", "enemies", "fishling", "Fishling.glb")

PALETTE = {
    "Body": "4fae7c",
    "Back": "2f7d63",
    "Spot": "276a54",
    "Belly": "e6e2b0",
    "Fin": "f28d2e",
    "FinDark": "cf5f1f",
    "Mouth": "7c2b2a",
    "Tongue": "c8584f",
    "Teeth": "f3ead2",
    "EyeWhite": "f6f0e6",
    "Iris": "f0b13a",
    "Pupil": "1d1a22",
    "Leg": "e07a2c",
    "Web": "f3a35a",
    "Claw": "f3ead2",
}


def ell(center, radii, d, inset=0.0):
    n = math.sqrt(sum(x * x for x in d))
    d = [x / n for x in d]
    k = 1.0 / math.sqrt(sum((d[i] / radii[i]) ** 2 for i in range(3))) - inset
    return tuple(center[i] + d[i] * k for i in range(3))


def build():
    rk.reset_scene()
    random.seed(5)
    f = rk.Creature("Fishling", PALETTE)
    f.fuse_mats = ["Body", "Belly", "Leg"]
    f.no_fuse_bones = {"Jaw", "Fin_L", "Fin_R"}
    f.skin_tris = {"Body": 2200, "Belly": 500, "Leg": 900}
    f.voxel = 0.0065
    f.bone("Body", (0, 0.1, 0.34), (0, -0.16, 0.38))
    f.bone("Jaw", (0, -0.06, 0.3), (0, -0.28, 0.28), "Body")
    f.bone("Tail1", (0, 0.12, 0.38), (0, 0.26, 0.41), "Body")
    f.bone("Tail2", (0, 0.26, 0.41), (0, 0.4, 0.45), "Tail1")
    for sx, sd in ((1, "L"), (-1, "R")):
        f.bone("Fin_" + sd, (0.115 * sx, -0.03, 0.35), (0.22 * sx, 0.05, 0.31), "Body")
        f.bone("Thigh_" + sd, (0.07 * sx, 0.02, 0.26), (0.08 * sx, -0.04, 0.15), "Body")
        f.bone("Shin_" + sd, (0.08 * sx, -0.04, 0.15), (0.08 * sx, 0.02, 0.05), "Thigh_" + sd)
        f.bone("Foot_" + sd, (0.08 * sx, 0.02, 0.05), (0.08 * sx, -0.06, 0.02), "Shin_" + sd)
    f.legs = {"L": ("Thigh_L", "Shin_L", "Foot_L"), "R": ("Thigh_R", "Shin_R", "Foot_R")}

    # тело-капля: большая голова, сужается к хвосту
    f.blob("Body", "Body", (0, -0.04, 0.38), radii=(0.13, 0.17, 0.14))
    f.blob("Body", "Body", (0, 0.08, 0.39), radii=(0.1, 0.12, 0.11))
    f.blob("Body", "Body", (0, -0.14, 0.4), radii=(0.115, 0.08, 0.1))            # лоб/морда
    for sx in (1, -1):
        f.blob("Body", "Body", (0.075 * sx, -0.11, 0.445), radii=(0.06, 0.06, 0.055))  # глазные бугры
    f.blob("Body", "Belly", (0, -0.05, 0.31), radii=(0.105, 0.16, 0.07))
    f.blob("Body", "Belly", (0, 0.07, 0.33), radii=(0.07, 0.09, 0.05))
    # тёмная спинка и пятна
    f.blob("Body", "Back", (0, -0.0, 0.47), radii=(0.085, 0.16, 0.05), fuse=False)
    for i in range(16):
        a = random.uniform(-110, 110)
        el = random.uniform(5, 60)
        d = (math.sin(math.radians(a)) * math.cos(math.radians(el)), math.cos(math.radians(a)) * 0.8 + 0.2,
             math.sin(math.radians(el)))
        p = ell((0, -0.04, 0.38), (0.13, 0.17, 0.14), d, inset=0.01)
        if p[1] < -0.08:
            continue
        r = random.uniform(0.009, 0.016)
        f.blob("Body", "Spot", p, radii=(r, r, r * 0.6), seg=6, rings=4, fuse=False)
    # жаберные щели
    for sx in (1, -1):
        for k in range(2):
            f.blob("Body", "Spot", (0.122 * sx, -0.03 + k * 0.03, 0.375), radii=(0.006, 0.008, 0.045 - k * 0.008),
                   rot=(10, 0, -12 * sx), seg=6, rings=5, fuse=False)
    # пасть: верхняя губа, зубы, язык
    f.blob("Body", "Mouth", (0, -0.16, 0.335), radii=(0.09, 0.07, 0.035), fuse=False)
    for i in range(9):
        a = math.radians(-64 + 16 * i)
        x, y = math.sin(a) * 0.092, -0.16 - math.cos(a) * 0.066
        ln = 0.04 if i in (1, 7) else 0.028
        f.spike("Body", "Teeth", (x, y, 0.352), (x, y - 0.004, 0.352 - ln), 0.011, seg=4)
    # глаза: склера, жёлтая радужка, зрачок, веко
    for sx in (1, -1):
        f.blob("Body", "EyeWhite", (0.082 * sx, -0.13, 0.46), radii=(0.048, 0.048, 0.048), seg=12, rings=8,
               fuse=False)
        f.blob("Body", "Iris", (0.1 * sx, -0.158, 0.464), radii=(0.03, 0.015, 0.03), rot=(0, 0, 28 * sx), seg=10,
               rings=6, fuse=False)
        f.blob("Body", "Pupil", (0.106 * sx, -0.169, 0.466), radii=(0.016, 0.008, 0.02), rot=(0, 0, 28 * sx),
               seg=8, rings=5, fuse=False)
        f.blob("Body", "EyeWhite", (0.098 * sx, -0.171, 0.478), radii=(0.006, 0.004, 0.006), seg=5, rings=3,
               fuse=False)
        f.blob("Body", "Body", (0.084 * sx, -0.13, 0.495), radii=(0.05, 0.048, 0.022), rot=(-25, 0, 10 * sx))
    # грудные плавники (машут): веер из трёх перепонок с лучами
    for sx, sd in ((1, "L"), (-1, "R")):
        root = (0.115 * sx, -0.03, 0.35)
        for k in range(3):
            d = (sx * 0.9, 0.7, 0.2 - k * 0.3)
            f.tuft("Fin_" + sd, "Fin" if k != 1 else "FinDark", root, d, 0.15 - k * 0.015, 0.075,
                   normal=(0.2 * sx, -0.4, 1), flat=0.15, curl=0.08)
    # спинной плавник с лучами
    for i in range(5):
        y = -0.08 + i * 0.05
        ln = 0.15 - abs(i - 1.5) * 0.02
        f.tuft("Body", "Fin" if i % 2 == 0 else "FinDark", (0, y, 0.5 - i * 0.008), (0, 0.7, 0.75), ln, 0.05,
               normal=(1, 0, 0), flat=0.16, curl=0.05)
        f.spike("Body", "FinDark", (0, y, 0.5), (0, y + 0.07 * ln / 0.1, 0.5 + 0.08 * ln / 0.1), 0.005, seg=4)
    # нижняя челюсть
    f.blob("Jaw", "Body", (0, -0.15, 0.295), radii=(0.1, 0.1, 0.04), fuse=False)
    f.blob("Jaw", "Belly", (0, -0.12, 0.28), radii=(0.085, 0.085, 0.03), fuse=False)
    f.blob("Jaw", "Mouth", (0, -0.16, 0.315), radii=(0.08, 0.08, 0.018), fuse=False)
    f.blob("Jaw", "Tongue", (0, -0.15, 0.322), radii=(0.045, 0.055, 0.014), fuse=False)
    for i in range(8):
        a = math.radians(-60 + 120 * i / 7)
        x, y = math.sin(a) * 0.085, -0.16 - math.cos(a) * 0.075
        ln = 0.04 if i in (1, 6) else 0.028
        f.spike("Jaw", "Teeth", (x, y, 0.312), (x, y - 0.004, 0.312 + ln), 0.011, seg=4)
    # хвост: две кости, раздвоенный плавник
    f.limb("Tail1", "Body", (0, 0.1, 0.38), (0, 0.27, 0.41), 0.085, 0.05)
    f.limb("Tail2", "Body", (0, 0.26, 0.41), (0, 0.36, 0.44), 0.05, 0.025)
    for k, el in enumerate((50, 28, -10, -30)):
        d = (0, math.cos(math.radians(el)), math.sin(math.radians(el)))
        ln = 0.17 if k in (0, 3) else 0.12
        f.tuft("Tail2", "Fin" if k in (0, 3) else "FinDark", (0, 0.34, 0.435), d, ln, 0.06, normal=(1, 0, 0),
               flat=0.14, curl=0.05)
    # ножки: бедро-«окорочок», голень, перепончатая трёхпалая ступня с коготками
    for sx, sd in ((1, "L"), (-1, "R")):
        th, sh, ft = "Thigh_" + sd, "Shin_" + sd, "Foot_" + sd
        f.blob(th, "Leg", (0.075 * sx, 0.0, 0.23), radii=(0.042, 0.05, 0.055))
        f.limb(th, "Leg", (0.07 * sx, 0.02, 0.26), (0.08 * sx, -0.04, 0.15), 0.032, 0.022, seg=10)
        f.blob(sh, "Leg", (0.08 * sx, -0.042, 0.15), radii=(0.024,) * 3, seg=8, rings=5)
        f.limb(sh, "Leg", (0.08 * sx, -0.04, 0.15), (0.08 * sx, 0.02, 0.05), 0.022, 0.016, seg=10)
        f.blob(sh, "Leg", (0.08 * sx, -0.01, 0.105), radii=(0.022, 0.026, 0.035), rot=(-30, 0, 0))
        f.blob(ft, "Leg", (0.08 * sx, -0.0, 0.025), radii=(0.025, 0.03, 0.02), seg=8, rings=5)
        tips = []
        for k in range(3):
            a = math.radians(-30 + 30 * k)
            base = (0.08 * sx, -0.01, 0.018)
            tip = (0.08 * sx + math.sin(a) * 0.04, -0.01 - math.cos(a) * 0.065, 0.012)
            f.limb(ft, "Leg", base, tip, 0.012, 0.009, seg=6, soft=0.0, fuse=False)
            f.spike(ft, "Claw", tip, (tip[0] + math.sin(a) * 0.01, tip[1] - 0.02, 0.003), 0.008, seg=4)
            tips.append(tip)
        for k in range(2):
            t0, t1 = tips[k], tips[k + 1]
            f.blob(ft, "Web", ((t0[0] + t1[0]) / 2, (t0[1] + t1[1]) / 2 + 0.015, 0.013),
                   radii=(abs(t1[0] - t0[0]) * 0.5, 0.03, 0.004), seg=8, rings=4, fuse=False)
    f.build()
    animate(f)
    return f


def run_pose(ph):
    """Семенящий бег вперевалку: тело качается, хвост — волной, плавники гребут, пасть клацает."""
    p = {"Body": (6 + 3 * c(2 * ph), 0, 10 * s(ph)), "Jaw": (14 + 10 * max(0.0, s(2 * ph, 0.25)), 0, 0),
         "Tail1": (4 * c(2 * ph), 0, -22 * s(ph)), "Tail2": (0, 0, -26 * s(ph, -0.15)),
         "Fin_L": (0, 0, 22 * s(ph, 0.1)), "Fin_R": (0, 0, 22 * s(ph, 0.1)),
         "loc": {"Body": (0, 0, 0.028 * c(2 * ph))}}
    p["ik"] = {"L": (0, -0.08 * c(ph), 0.075 * max(0.0, -s(ph)) ** 0.8, 20 * max(0.0, -s(ph))),
               "R": (0, -0.08 * c(ph, 0.5), 0.075 * max(0.0, -s(ph, 0.5)) ** 0.8, 20 * max(0.0, -s(ph, 0.5)))}
    return p


def animate(f):
    f.action("Run", cycle(8, 10, run_pose), loop=True)
    prep = {"Body": (-10, 0, 0), "Tail1": (22, 0, 0), "Tail2": (15, 0, 0), "Jaw": (35, 0, 0),
            **sym("Fin", 0, 0, -25), "loc": {"Body": (0, 0.04, -0.06)}}
    f.action("Prep", [(0, {}), (3, merge(prep, {"loc": {"Body": (0, 0.03, -0.045)}})), (5, prep),
                      (7, merge(prep, {"Body": (-10, 0, 6), "Tail2": (15, 0, -12)})),
                      (9, merge(prep, {"Body": (-11, 0, -6), "Tail2": (15, 0, 12)})),
                      (11, merge(prep, {"Body": (-10, 0, 4), "Jaw": (40, 0, 0)})), (13, prep)])
    leap = {"Body": (12, 0, 0), "Tail1": (-18, 0, 0), "Tail2": (-12, 0, 0), "Jaw": (48, 0, 0),
            **sym("Fin", 0, 0, 35), "ik": {"L": (0, 0.1, 0.1, -30), "R": (0, 0.12, 0.08, -30)}}
    f.action("Leap", [(0, prep), (2, merge(leap, {"Body": (0, 0, 0)})), (4, leap),
                      (6, merge(leap, {"Jaw": (52, 0, 0)})), (7, merge(leap, {"Jaw": (-3, 0, 0), "Body": (18, 0, 0)})),
                      (9, merge(leap, {"Jaw": (10, 0, 0)})), (11, leap)])
    dead = {"Body": (0, 175, 0), "Jaw": (30, 0, 0), "Tail1": (0, 0, 10), "Tail2": (0, 0, 15),
            **sym("Fin", 0, 0, -20), "loc": {"Body": (0, 0, -0.16)},
            **sym("Thigh", -40, 0, 0), **sym("Shin", 30, 0, 0)}
    f.action("Death", [(0, {}), (3, merge(dead, {"Body": (-20, 70, 0), "loc": {"Body": (0, 0, 0.12)}})),
                       (7, merge(dead, {"Body": (0, 150, 0), "loc": {"Body": (0, 0, 0.0)}})), (10, dead),
                       (13, merge(dead, {"Tail1": (0, 0, -15), "Tail2": (0, 0, -25), **sym("Shin", 60, 0, 0)})),
                       (16, merge(dead, {"Tail1": (0, 0, 12), "Tail2": (0, 0, 20)})),
                       (19, merge(dead, {"Tail1": (0, 0, -6), "Tail2": (0, 0, -10), "Jaw": (22, 0, 0)})),
                       (24, dead)], plant=False)


if __name__ == "__main__":
    f = build()
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    f.export(OUT_BLEND, OUT_GLB, "Run")
    if "--preview" in sys.argv:
        rk.render_beauty(f, "Run", 0, os.path.join(HERE, "fishling_closeup.png"), cam_dist=1.25, look_h=0.28,
                         cam_h=0.55, yaw=-40, size=700)
        rk.render_sheet(f, [("Run", 0), ("Run", 5), ("Prep", 7), ("Leap", 6), ("Death", 10), ("Death", 24)],
                        os.path.join(HERE, "fishling_preview.png"), cam_dist=1.6, look_h=0.25, cam_h=0.5)
