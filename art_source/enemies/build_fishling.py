"""Малёк Тинозуба — маленькая рыбка на ножках (миньон босса во 2-й фазе).

Запуск:  python3 art_source/enemies/build_fishling.py [--preview]
Результат: art_source/enemies/Fishling.blend и assets/enemies/fishling/Fishling.glb
Анимации: Run (цикл), Prep (замер перед прыжком), Leap (прыжок-укус), Death.
"""
import math
import os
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
    "Belly": "e6e2b0",
    "Fin": "f28d2e",
    "Mouth": "7c2b2a",
    "Teeth": "f3ead2",
    "EyeWhite": "f6f0e6",
    "Pupil": "1d1a22",
    "Leg": "e07a2c",
}


def build():
    rk.reset_scene()
    f = rk.Creature("Fishling", PALETTE)
    f.bone("Body", (0, 0.1, 0.34), (0, -0.16, 0.38))
    f.bone("Jaw", (0, -0.06, 0.3), (0, -0.28, 0.28), "Body")
    f.bone("Tail", (0, 0.14, 0.38), (0, 0.4, 0.46), "Body")
    for sx, sd in ((1, "L"), (-1, "R")):
        f.bone("Thigh_" + sd, (0.07 * sx, 0.02, 0.26), (0.08 * sx, -0.04, 0.15), "Body")
        f.bone("Shin_" + sd, (0.08 * sx, -0.04, 0.15), (0.08 * sx, 0.02, 0.05), "Thigh_" + sd)
        f.bone("Foot_" + sd, (0.08 * sx, 0.02, 0.05), (0.08 * sx, -0.06, 0.02), "Shin_" + sd)
    f.legs = {"L": ("Thigh_L", "Shin_L", "Foot_L"), "R": ("Thigh_R", "Shin_R", "Foot_R")}
    f.blob("Body", "Body", (0, -0.02, 0.38), radii=(0.13, 0.2, 0.14))
    f.blob("Body", "Back", (0, 0.0, 0.46), radii=(0.09, 0.17, 0.06))
    f.blob("Body", "Belly", (0, -0.06, 0.32), radii=(0.1, 0.15, 0.07))
    f.blob("Body", "Mouth", (0, -0.16, 0.33), radii=(0.09, 0.07, 0.035))
    for i in range(7):
        a = math.radians(-60 + 20 * i)
        x, y = math.sin(a) * 0.09, -0.16 - math.cos(a) * 0.06
        f.spike("Body", "Teeth", (x, y, 0.35), (x, y, 0.32), 0.012, seg=4)
    for sx in (1, -1):
        f.blob("Body", "EyeWhite", (0.08 * sx, -0.12, 0.45), radii=(0.05, 0.05, 0.05))
        f.blob("Body", "Pupil", (0.105 * sx, -0.15, 0.46), radii=(0.022, 0.02, 0.026), rot=(0, 0, 25 * sx))
        f.tuft("Body", "Fin", (0.12 * sx, -0.02, 0.36), (sx, 0.8, -0.3), 0.12, 0.05, normal=(0, 0, 1), flat=0.2)
    for i in range(3):
        f.tuft("Body", "Fin", (0, -0.06 + i * 0.07, 0.5), (0, 0.8, 0.7), 0.14 - i * 0.02, 0.06, normal=(1, 0, 0),
               flat=0.2)
    f.blob("Jaw", "Body", (0, -0.15, 0.29), radii=(0.1, 0.1, 0.04))
    for i in range(6):
        a = math.radians(-55 + 22 * i)
        x, y = math.sin(a) * 0.08, -0.16 - math.cos(a) * 0.07
        f.spike("Jaw", "Teeth", (x, y, 0.3), (x, y, 0.33), 0.011, seg=4)
    f.limb("Tail", "Body", (0, 0.14, 0.38), (0, 0.32, 0.44), 0.08, 0.03)
    f.tuft("Tail", "Fin", (0, 0.3, 0.44), (0, 1.0, 0.5), 0.16, 0.1, normal=(1, 0, 0), flat=0.15)
    f.tuft("Tail", "Fin", (0, 0.3, 0.44), (0, 1.0, -0.3), 0.14, 0.08, normal=(1, 0, 0), flat=0.15)
    for sx, sd in ((1, "L"), (-1, "R")):
        f.limb("Thigh_" + sd, "Leg", (0.07 * sx, 0.02, 0.27), (0.08 * sx, -0.04, 0.15), 0.03, 0.022, seg=6)
        f.limb("Shin_" + sd, "Leg", (0.08 * sx, -0.04, 0.15), (0.08 * sx, 0.02, 0.05), 0.022, 0.018, seg=6)
        f.blob("Foot_" + sd, "Leg", (0.08 * sx, -0.04, 0.018), radii=(0.045, 0.06, 0.018))
    f.build()
    animate(f)
    return f


def run_pose(ph):
    p = {"Body": (6, 0, 10 * s(ph)), "Tail": (0, 0, -25 * s(ph)), "Jaw": (15 + 8 * s(ph, 0.25), 0, 0),
         "loc": {"Body": (0, 0, 0.025 * c(2 * ph))}}
    p["ik"] = {"L": (0, -0.08 * c(ph), 0.07 * max(0.0, -s(ph))),
               "R": (0, -0.08 * c(ph, 0.5), 0.07 * max(0.0, -s(ph, 0.5)))}
    return p


def animate(f):
    f.action("Run", cycle(6, 10, run_pose), loop=True)
    prep = {"Body": (-10, 0, 0), "Tail": (25, 0, 0), "Jaw": (35, 0, 0), "loc": {"Body": (0, 0.04, -0.06)}}
    f.action("Prep", [(0, {}), (4, prep), (6, merge(prep, {"Body": (-10, 0, 6)})),
                      (8, merge(prep, {"Body": (-10, 0, -6)})), (10, prep)])
    leap = {"Body": (10, 0, 0), "Tail": (-20, 0, 0), "Jaw": (45, 0, 0),
            "ik": {"L": (0, 0.1, 0.1), "R": (0, 0.12, 0.08)}}
    f.action("Leap", [(0, prep), (3, leap), (7, merge(leap, {"Jaw": (-3, 0, 0)})), (9, leap)])
    dead = {"Body": (0, 175, 0), "Jaw": (30, 0, 0), "loc": {"Body": (0, 0, -0.16)},
            **sym("Thigh", -40, 0, 0), **sym("Shin", 30, 0, 0)}
    f.action("Death", [(0, {}), (4, merge(dead, {"Body": (0, 90, 0), "loc": {"Body": (0, 0, 0.1)}})), (10, dead),
                       (14, dead)], plant=False)


if __name__ == "__main__":
    f = build()
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    f.export(OUT_BLEND, OUT_GLB, "Run")
    if "--preview" in sys.argv:
        rk.render_sheet(f, [("Run", 0), ("Run", 5), ("Prep", 6), ("Leap", 5), ("Death", 14)],
                        os.path.join(HERE, "fishling_preview.png"), cam_dist=1.6, look_h=0.25, cam_h=0.5)
