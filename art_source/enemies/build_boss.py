"""Тинозуб — босс подземелья. Своё существо «в духе» референса Art (зелёный рыболюд с оранжевым
плавником-гребнем, огромной зубастой пастью и коричневыми обмотками на руках), но не копия:
два выпученных глаза на макушке, нижняя челюсть-ковш с двумя рядами зубов и горловым мешком,
жаберные плавники на щеках (на своих костях — хлопают), усы-барбусы, спинной плавник с лучами,
хвост из двух костей с веером-плавником, перепончатые лапы с когтями и ракушки-наросты на плечах.

Тело — цельная гладкая кожа (формы сливаются voxel remesh'ем, веса костей сглажены), брюхо —
отдельная сегментированная пластина, поверх — бородавки, жаберные щели, обмотки слоями.

Запуск:  python3 art_source/enemies/build_boss.py [--preview]
Результат: art_source/enemies/Boss.blend и assets/enemies/boss/Boss.glb
Анимации: Idle, Walk (циклы), Swipe (удар лапой), Dive (нырок в землю), Emerge (выскок из-под земли),
Prep (присед перед прыжком), Leap (прыжок-захват), Grab (держит героя, цикл), Slam (бросок в пол),
Summon (рёв — призыв мальков), Hurt (оглушён, когда герой вырвался), Death.
Моменты ударов совпадают с цифрами в scripts/enemies/boss.gd: Swipe — 12-й кадр (0,4 с),
Dive — уходит в землю с 12-го кадра (0,4 с), Slam — удар об пол на 16-м кадре (0,53 с).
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
OUT_BLEND = os.path.join(HERE, "Boss.blend")
OUT_GLB = os.path.join(REPO, "assets", "enemies", "boss", "Boss.glb")

PALETTE = {
    "Green": "62b04c",
    "GreenDark": "3f7f35",
    "Wart": "4d9440",
    "Belly": "b5d673",
    "Web": "86c062",
    "Crest": "f28d2e",
    "CrestDark": "d4621d",
    "Mouth": "7c2b2a",
    "Gum": "a33f3a",
    "Tongue": "c8584f",
    "Teeth": "f3ead2",
    "EyeWhite": "f6f0e6",
    "Iris": "ea6f22",
    "Pupil": "2a1a18",
    "Wrap": "6e3b2c",
    "WrapDark": "4d281f",
    "Claw": "e8dcc0",
    "Shell": "c9b28f",
    "ShellDark": "8a7458",
}


def ell(center, radii, d, inset=0.0):
    """Точка на поверхности эллипсоида в направлении d (утоплена на inset)."""
    n = math.sqrt(sum(x * x for x in d))
    d = [x / n for x in d]
    k = 1.0 / math.sqrt(sum((d[i] / radii[i]) ** 2 for i in range(3)))
    k -= inset
    return tuple(center[i] + d[i] * k for i in range(3))


def bands(b, bone, p1, p2, r, n, mats=("Wrap", "WrapDark"), tilt=0.035):
    """Обмотка: n перекрывающихся косых витков ткани вдоль отрезка p1→p2."""
    for k in range(n):
        t0, t1 = k / n, (k + 1.25) / n
        a = [p1[i] + (p2[i] - p1[i]) * min(t0, 1.0) for i in range(3)]
        e = [p1[i] + (p2[i] - p1[i]) * min(t1, 1.0) for i in range(3)]
        sgn = 1 if k % 2 else -1
        a[1] += tilt * sgn
        e[1] -= tilt * sgn
        b.limb(bone, mats[k % len(mats)], a, e, r * (1.0 + 0.04 * (k % 2)), r * (1.02 + 0.04 * ((k + 1) % 2)),
               seg=12, soft=0.0, fuse=False)


def build():
    rk.reset_scene()
    random.seed(11)
    b = rk.Creature("Boss", PALETTE)
    b.fuse_mats = ["Green", "Belly"]
    b.no_fuse_bones = {"Jaw", "Crest", "Gill_L", "Gill_R", "Fingers_L", "Fingers_R"}
    b.skin_tris = {"Green": 13000, "Belly": 2400}
    b.voxel = 0.014
    # ---------------- скелет (смотрит в −Y)
    b.bone("Hips", (0, 0.1, 1.0), (0, 0.0, 1.3))
    b.bone("Spine", (0, 0.0, 1.3), (0, -0.1, 1.58), "Hips")
    b.bone("Chest", (0, -0.1, 1.58), (0, -0.2, 1.82), "Spine")
    b.bone("Head", (0, -0.2, 1.82), (0, -0.75, 2.0), "Chest")
    b.bone("Jaw", (0, -0.3, 1.72), (0, -0.88, 1.55), "Head")
    b.bone("Crest", (0, -0.35, 2.2), (0, 0.1, 2.38), "Head")
    b.bone("Tail1", (0, 0.3, 1.0), (0, 0.56, 0.8), "Hips")
    b.bone("Tail2", (0, 0.56, 0.8), (0, 0.86, 0.6), "Tail1")
    for sx, sd in ((1, "L"), (-1, "R")):
        b.bone("Gill_" + sd, (0.33 * sx, -0.3, 1.93), (0.56 * sx, -0.12, 1.95), "Head")
        b.bone("UpperArm_" + sd, (0.44 * sx, -0.22, 1.75), (0.64 * sx, -0.28, 1.30), "Chest")
        b.bone("Forearm_" + sd, (0.64 * sx, -0.28, 1.30), (0.74 * sx, -0.48, 0.92), "UpperArm_" + sd)
        b.bone("Hand_" + sd, (0.74 * sx, -0.48, 0.92), (0.76 * sx, -0.6, 0.74), "Forearm_" + sd)
        b.bone("Fingers_" + sd, (0.76 * sx, -0.6, 0.74), (0.78 * sx, -0.72, 0.52), "Hand_" + sd)
        b.bone("Thigh_" + sd, (0.24 * sx, 0.08, 1.0), (0.32 * sx, -0.16, 0.56), "Hips")
        b.bone("Shin_" + sd, (0.32 * sx, -0.16, 0.56), (0.32 * sx, 0.1, 0.16), "Thigh_" + sd)
        b.bone("Foot_" + sd, (0.32 * sx, 0.1, 0.16), (0.32 * sx, -0.18, 0.04), "Shin_" + sd)
    b.legs = {"L": ("Thigh_L", "Shin_L", "Foot_L"), "R": ("Thigh_R", "Shin_R", "Foot_R")}

    # ---------------- туловище: пузатое, с горбом на загривке
    b.blob("Hips", "Green", (0, 0.04, 1.1), radii=(0.34, 0.3, 0.26))
    b.blob("Spine", "Green", (0, -0.1, 1.38), radii=(0.42, 0.36, 0.34), soft=0.3)
    b.blob("Chest", "Green", (0, -0.12, 1.66), radii=(0.41, 0.31, 0.25), soft=0.2)
    b.blob("Chest", "Green", (0, 0.08, 1.74), radii=(0.3, 0.22, 0.2))           # горб-загривок
    for sx in (1, -1):
        b.blob("Chest", "Green", (0.28 * sx, -0.1, 1.79), radii=(0.18, 0.17, 0.12), rot=(0, 18 * sx, 0))  # трапеции
        b.blob("Chest", "Green", (0.17 * sx, -0.35, 1.66), radii=(0.16, 0.08, 0.12), rot=(0, 0, -12 * sx))  # грудь
        b.blob("Spine", "Green", (0.31 * sx, -0.02, 1.27), radii=(0.12, 0.2, 0.15))   # бока
    # брюхо: пластина из сегментов (между ними — складки)
    belly = ((1.14, -0.3, 0.22, "Hips"), (1.25, -0.4, 0.26, "Spine"), (1.37, -0.45, 0.28, "Spine"),
             (1.49, -0.45, 0.27, "Spine"), (1.6, -0.43, 0.24, "Chest"), (1.7, -0.39, 0.2, "Chest"))
    for z, y, rx, bone in belly:
        b.blob(bone, "Belly", (0, y + 0.07, z), radii=(rx, 0.11, 0.07))
    # бородавки на спине и плечах
    for i in range(26):
        a = random.uniform(-150, 150)
        el = random.uniform(-10, 55)
        d = (math.sin(math.radians(a)) * math.cos(math.radians(el)), math.cos(math.radians(a)) * 0.9 + 0.1,
             math.sin(math.radians(el)))
        if d[1] < -0.2:
            continue
        p = ell((0, -0.1, 1.42), (0.42, 0.36, 0.34), d, inset=0.025)
        r = random.uniform(0.022, 0.04)
        b.blob("Spine", "Wart", p, radii=(r, r, r * 0.8), seg=8, rings=5, fuse=False)
    # ракушки-наросты на плечах: конусы с кольцом у основания и тёмным устьем
    for sx in (1, -1):
        for dx, dy, dz, r, ln in ((0.33, -0.08, 1.86, 0.065, 0.12), (0.25, 0.04, 1.86, 0.05, 0.09),
                                  (0.41, 0.0, 1.8, 0.055, 0.1), (0.35, 0.1, 1.79, 0.04, 0.07),
                                  (0.45, -0.12, 1.78, 0.04, 0.07)):
            base = (dx * sx, dy, dz - 0.02)
            tip = (dx * sx * 1.12, dy + 0.02, dz + ln)
            b.spike("Chest", "Shell", base, tip, r, seg=9)
            b.blob("Chest", "ShellDark", base, radii=(r * 1.05, r * 1.05, r * 0.35), seg=10, rings=5, fuse=False)
            b.blob("Chest", "ShellDark", (tip[0] * 0.995, tip[1], tip[2] - ln * 0.12), radii=(r * 0.3,) * 3,
                   seg=6, rings=4, fuse=False)
    # спинной плавник: перепонки + торчащие лучи-иглы
    for i in range(8):
        t = i / 7
        z = 1.9 - t * 0.78
        y = 0.18 + t * 0.2
        bone = "Chest" if i < 3 else ("Spine" if i < 6 else "Hips")
        ln = 0.34 - abs(t - 0.3) * 0.18
        d = (0, 0.9, 0.55 - t * 0.35)
        b.tuft(bone, "Crest" if i % 2 == 0 else "CrestDark", (0, y, z), d, ln, 0.11, normal=(1, 0, 0), flat=0.15,
               curl=0.05)
        b.spike(bone, "CrestDark", (0, y + 0.02, z + 0.02), (0, y + d[1] * ln * 1.1, z + d[2] * ln * 1.15), 0.012,
                seg=4)

    # ---------------- голова: широкая, сливается с телом
    b.blob("Head", "Green", (0, -0.42, 1.98), radii=(0.38, 0.36, 0.3), soft=0.25)
    b.blob("Head", "Green", (0, -0.66, 1.9), radii=(0.33, 0.2, 0.15))              # морда / верхняя губа
    b.blob("Head", "Green", (0, -0.74, 1.86), radii=(0.28, 0.1, 0.075))             # нависающая губа
    for sx in (1, -1):
        b.blob("Head", "Green", (0.29 * sx, -0.45, 1.86), radii=(0.12, 0.17, 0.12))  # щёки
        b.blob("Head", "Green", (0.16 * sx, -0.66, 2.06), radii=(0.12, 0.1, 0.05), rot=(-20, 0, 15 * sx))  # брови
        b.blob("Head", "Green", (0.2 * sx, -0.52, 2.2), radii=(0.15, 0.14, 0.13))   # «стебли» глаз
        b.blob("Head", "Green", (0.075 * sx, -0.8, 1.965), radii=(0.05, 0.05, 0.035))  # бугорки ноздрей
        b.blob("Head", "Mouth", (0.075 * sx, -0.84, 1.975), radii=(0.022, 0.016, 0.012), seg=8, rings=5,
               fuse=False)
        # веки: верхнее тяжёлое, нижнее тонкое — взгляд исподлобья
        b.blob("Head", "Green", (0.21 * sx, -0.585, 2.32), radii=(0.125, 0.105, 0.055), rot=(-22, 0, 8 * sx))
        b.blob("Head", "Green", (0.21 * sx, -0.6, 2.19), radii=(0.115, 0.095, 0.035), rot=(18, 0, 0))
    # пасть изнутри
    b.blob("Head", "Mouth", (0, -0.6, 1.77), radii=(0.28, 0.21, 0.1), fuse=False)
    b.blob("Head", "Gum", (0, -0.62, 1.795), radii=(0.29, 0.2, 0.035), fuse=False)
    for i in range(4):   # нёбо — поперечные валики
        b.blob("Head", "Gum", (0, -0.5 - i * 0.06, 1.805 - i * 0.003), radii=(0.15 - i * 0.02, 0.018, 0.02),
               seg=10, rings=5, fuse=False)
    # верхние зубы: внешний ряд неровный, с двумя клыками; внутренний ряд мельче
    for i in range(13):
        a = math.radians(-78 + 13 * i)
        x, y = math.sin(a) * 0.275, -0.6 - math.cos(a) * 0.205
        ln = 0.12 if i in (2, 10) else 0.055 + 0.02 * ((i * 7) % 3) / 2
        b.spike("Head", "Teeth", (x, y, 1.8), (x * 1.02, y - 0.02, 1.8 - ln), 0.026 if ln < 0.1 else 0.034, seg=6)
    for i in range(9):
        a = math.radians(-64 + 16 * i)
        x, y = math.sin(a) * 0.2, -0.6 - math.cos(a) * 0.15
        b.spike("Head", "Teeth", (x, y, 1.8), (x, y + 0.01, 1.75), 0.018, seg=5)
    # глаза на макушке: склера, оранжевая радужка, зрачок-полоска, блик
    for sx in (1, -1):
        b.blob("Head", "EyeWhite", (0.21 * sx, -0.585, 2.26), radii=(0.12, 0.11, 0.12), seg=18, rings=12,
               fuse=False)
        b.blob("Head", "Iris", (0.235 * sx, -0.677, 2.27), radii=(0.068, 0.03, 0.068), rot=(5, 0, 18 * sx),
               seg=16, rings=10, fuse=False)
        b.blob("Head", "Pupil", (0.242 * sx, -0.701, 2.272), radii=(0.045, 0.012, 0.018), rot=(5, 0, 18 * sx),
               seg=12, rings=6, fuse=False)
        b.blob("Head", "EyeWhite", (0.225 * sx, -0.705, 2.3), radii=(0.012, 0.006, 0.012), seg=6, rings=4,
               fuse=False)
    # бородавки на голове
    for i in range(18):
        a = random.uniform(-120, 120)
        el = random.uniform(5, 60)
        d = (math.sin(math.radians(a)) * math.cos(math.radians(el)), math.cos(math.radians(a)) * 0.6 + 0.3,
             math.sin(math.radians(el)))
        p = ell((0, -0.42, 1.98), (0.38, 0.36, 0.3), d, inset=0.02)
        if abs(p[0]) > 0.1 and abs(p[0]) < 0.33 and p[1] < -0.4:
            continue      # не на глаза
        r = random.uniform(0.016, 0.03)
        b.blob("Head", "Wart", p, radii=(r, r, r * 0.8), seg=8, rings=5, fuse=False)
    # жаберные щели за щеками
    for sx in (1, -1):
        for k in range(3):
            b.blob("Head", "GreenDark", (0.375 * sx - 0.01 * k * sx, -0.2 + k * 0.065, 1.83 - k * 0.01),
                   radii=(0.012, 0.016, 0.1 - k * 0.012), rot=(10, 0, -15 * sx), seg=8, rings=6, fuse=False)
    # усы-барбусы из уголков пасти
    for sx in (1, -1):
        p0, p1, p2 = (0.3 * sx, -0.58, 1.76), (0.4 * sx, -0.66, 1.62), (0.42 * sx, -0.76, 1.47)
        b.limb("Head", "CrestDark", p0, p1, 0.032, 0.024, seg=8, soft=0.0, fuse=False)
        b.blob("Head", "CrestDark", p1, radii=(0.024,) * 3, seg=8, rings=5, fuse=False)
        b.limb("Head", "CrestDark", p1, p2, 0.024, 0.01, seg=8, soft=0.0, fuse=False)
        b.blob("Head", "Crest", p2, radii=(0.016,) * 3, seg=6, rings=4, fuse=False)
    # жаберные плавники (на костях Gill — хлопают): веер перепонок с лучами
    for sx, sd in ((1, "L"), (-1, "R")):
        root = (0.34 * sx, -0.3, 1.93)
        for k in range(5):
            el = 40 - k * 22
            d = (sx * math.cos(math.radians(el)) * 0.8, 0.6, math.sin(math.radians(el)))
            ln = 0.34 - abs(k - 1.5) * 0.04
            b.tuft("Gill_" + sd, "Crest" if k % 2 == 0 else "CrestDark", root, d, ln, 0.1, normal=(0.15 * sx, -0.5, 0),
                   flat=0.15, curl=0.06)
            n = math.sqrt(sum(x * x for x in d))
            b.spike("Gill_" + sd, "CrestDark", root, tuple(root[i] + d[i] / n * ln * 1.12 for i in range(3)), 0.011,
                    seg=4)
    # гребень (кость Crest — колышется): веер перепонок + лучи, по бокам — младшие плавники
    for i in range(9):
        t = i / 8
        y = -0.46 + t * 0.62
        z = 2.24 + math.sin(t * math.pi) * 0.04
        ln = 0.46 - abs(t - 0.35) * 0.32
        d = (0, 0.55 + t * 0.5, 1.0 - t * 0.55)
        b.tuft("Crest", "Crest" if i % 2 == 0 else "CrestDark", (0, y, z), d, ln, 0.13, normal=(1, 0, 0),
               flat=0.14, curl=0.06)
        n = math.sqrt(sum(x * x for x in d))
        b.spike("Crest", "CrestDark", (0, y, z), (0, y + d[1] / n * ln * 1.15, z + d[2] / n * ln * 1.15), 0.012,
                seg=4)
    for sx in (1, -1):
        for i in range(3):
            b.tuft("Crest", "Crest" if i != 1 else "CrestDark", (0.07 * sx, -0.24 + i * 0.12, 2.2),
                   (0.45 * sx, 0.9, 0.55), 0.32 - i * 0.03, 0.12, normal=(1, 0, 0.6 * sx), flat=0.15, curl=0.05)
    # ---------------- нижняя челюсть-ковш с горловым мешком
    b.blob("Jaw", "Green", (0, -0.58, 1.6), radii=(0.34, 0.31, 0.12), fuse=False)
    b.blob("Jaw", "Green", (0, -0.8, 1.6), radii=(0.2, 0.1, 0.085), fuse=False)                   # подбородок
    for sx in (1, -1):
        b.blob("Jaw", "Green", (0.27 * sx, -0.58, 1.66), radii=(0.07, 0.25, 0.05), rot=(0, 0, -8 * sx),
               fuse=False)   # края-«губы» ковша
    b.blob("Jaw", "Belly", (0, -0.46, 1.52), radii=(0.27, 0.27, 0.08), fuse=False)                 # горловой мешок
    for k in range(5):
        x = (k - 2) * 0.075
        b.blob("Jaw", "Wart", (x, -0.47, 1.443 + abs(x) * 0.12), radii=(0.012, 0.21 - abs(x) * 0.6, 0.01),
               seg=8, rings=5, fuse=False)
    b.blob("Jaw", "Mouth", (0, -0.6, 1.67), radii=(0.27, 0.25, 0.05), fuse=False)
    b.blob("Jaw", "Gum", (0, -0.62, 1.685), radii=(0.285, 0.26, 0.025), fuse=False)
    b.blob("Jaw", "Tongue", (0, -0.55, 1.695), radii=(0.15, 0.17, 0.045), fuse=False)
    b.blob("Jaw", "Tongue", (0, -0.7, 1.7), radii=(0.09, 0.07, 0.035), fuse=False)
    b.blob("Jaw", "Mouth", (0, -0.58, 1.738), radii=(0.012, 0.14, 0.008), fuse=False)               # бороздка
    for i in range(14):
        a = math.radians(-82 + 164 * i / 13)
        x, y = math.sin(a) * 0.29, -0.6 - math.cos(a) * 0.25
        ln = 0.13 if i in (1, 12) else 0.065 + 0.025 * ((i * 5) % 3) / 2
        b.spike("Jaw", "Teeth", (x, y, 1.67), (x, y - 0.02, 1.67 + ln), 0.028 if ln < 0.1 else 0.036, seg=6)
    for i in range(10):
        a = math.radians(-70 + 140 * i / 9)
        x, y = math.sin(a) * 0.22, -0.6 - math.cos(a) * 0.18
        b.spike("Jaw", "Teeth", (x, y, 1.69), (x, y + 0.01, 1.74), 0.018, seg=5)

    # ---------------- руки
    for sx, sd in ((1, "L"), (-1, "R")):
        ua, fa, hd = "UpperArm_" + sd, "Forearm_" + sd, "Hand_" + sd
        b.blob(ua, "Green", (0.47 * sx, -0.2, 1.72), radii=(0.16, 0.16, 0.15))                       # дельта
        b.limb(ua, "Green", (0.46 * sx, -0.22, 1.72), (0.64 * sx, -0.28, 1.32), 0.12, 0.085)
        b.blob(ua, "Green", (0.56 * sx, -0.34, 1.52), radii=(0.085, 0.08, 0.15), rot=(0, -22 * sx, 0))  # бицепс
        b.blob(ua, "Green", (0.58 * sx, -0.15, 1.5), radii=(0.08, 0.075, 0.15), rot=(0, -22 * sx, 0))   # трицепс
        b.blob(fa, "Green", (0.645 * sx, -0.26, 1.3), radii=(0.085, 0.09, 0.085))                       # локоть
        b.limb(fa, "Green", (0.64 * sx, -0.28, 1.3), (0.74 * sx, -0.48, 0.92), 0.09, 0.075)
        b.blob(fa, "Green", (0.67 * sx, -0.32, 1.23), radii=(0.095, 0.095, 0.11), rot=(-25, 0, 0))
        # плавник на предплечье
        for k in range(3):
            base = (0.66 * sx + 0.02 * k * sx, -0.22 - 0.05 * k, 1.26 - 0.1 * k)
            b.tuft(fa, "Crest" if k != 1 else "CrestDark", base, (0.35 * sx, 1.0, 0.25 - 0.1 * k), 0.22 - 0.03 * k,
                   0.08, normal=(0, 0, 1), flat=0.16, curl=0.04)
            b.spike(fa, "CrestDark", base, (base[0] + 0.07 * sx, base[1] + 0.22 - 0.03 * k, base[2] + 0.06), 0.01,
                    seg=4)
        # обмотки на запястье: косые витки + свисающий хвост ткани
        bands(b, fa, (0.69 * sx, -0.37, 1.13), (0.745 * sx, -0.5, 0.88), 0.098, 5)
        b.tuft(fa, "WrapDark", (0.79 * sx, -0.43, 0.98), (0.25 * sx, 0.3, -1.0), 0.2, 0.05, normal=(sx, 0, 0),
               flat=0.12, curl=0.1)
        # кисть: ладонь в коже, повязка через ладонь, костяшки
        b.blob(hd, "Green", (0.76 * sx, -0.575, 0.79), radii=(0.11, 0.082, 0.11))
        bands(b, hd, (0.752 * sx, -0.52, 0.875), (0.762 * sx, -0.57, 0.785), 0.122, 2)
        # пальцы (на кости Fingers — сжимаются): по две фаланги, коготь, перепонки между ними
        tips = []
        for k in range(4):
            a = math.radians(-48 + 32 * k)
            base = (0.76 * sx + math.sin(a) * 0.09 * sx, -0.63 - math.cos(a) * 0.02, 0.73)
            mid = (base[0] + math.sin(a) * 0.025 * sx, base[1] - 0.06, base[2] - 0.11)
            tip = (mid[0] + math.sin(a) * 0.01 * sx, mid[1] - 0.05, mid[2] - 0.085)
            b.blob("Fingers_" + sd, "Green", base, radii=(0.042,) * 3, seg=10, rings=6, fuse=False)
            b.limb("Fingers_" + sd, "Green", base, mid, 0.04, 0.034, seg=10, soft=0.0, fuse=False)
            b.blob("Fingers_" + sd, "Green", mid, radii=(0.036,) * 3, seg=10, rings=6, fuse=False)
            b.limb("Fingers_" + sd, "Green", mid, tip, 0.034, 0.026, seg=10, soft=0.0, fuse=False)
            b.spike("Fingers_" + sd, "Claw", tip, (tip[0], tip[1] - 0.075, tip[2] - 0.05), 0.028, seg=6)
            tips.append((base, mid))
        for k in range(3):
            (b0, m0), (b1, m1) = tips[k], tips[k + 1]
            ctr = tuple((b0[i] + b1[i] + m0[i] + m1[i]) / 4 for i in range(3))
            gap = abs(b1[0] - b0[0])
            b.blob("Fingers_" + sd, "Web", (ctr[0], ctr[1] + 0.01, ctr[2]), radii=(gap * 0.55, 0.012, 0.075),
                   rot=(-28, 0, 0), seg=10, rings=6, fuse=False)
        th0, th1 = (0.66 * sx, -0.57, 0.82), (0.63 * sx, -0.68, 0.72)
        b.limb(hd, "Green", th0, th1, 0.042, 0.032, seg=10, soft=0.0, fuse=False)
        b.blob(hd, "Green", th1, radii=(0.032,) * 3, seg=8, rings=5, fuse=False)
        b.spike(hd, "Claw", th1, (th1[0] + 0.01 * sx, th1[1] - 0.08, th1[2] - 0.03), 0.026, seg=6)
        # ---------------- ноги: мощные бёдра, обмотки на щиколотках, перепончатые стопы
        th, sh, ft = "Thigh_" + sd, "Shin_" + sd, "Foot_" + sd
        b.limb(th, "Green", (0.24 * sx, 0.08, 1.02), (0.32 * sx, -0.16, 0.56), 0.14, 0.09)
        b.blob(th, "Green", (0.28 * sx, -0.06, 0.82), radii=(0.14, 0.14, 0.21), rot=(-28, 0, 0))
        b.blob(sh, "Green", (0.32 * sx, -0.2, 0.56), radii=(0.085, 0.08, 0.09))                         # колено
        b.limb(sh, "Green", (0.32 * sx, -0.16, 0.56), (0.32 * sx, 0.1, 0.16), 0.085, 0.06)
        b.blob(sh, "Green", (0.32 * sx, 0.0, 0.43), radii=(0.08, 0.09, 0.13), rot=(-30, 0, 0))           # икра
        bands(b, sh, (0.32 * sx, 0.04, 0.3), (0.32 * sx, 0.1, 0.17), 0.075, 3)
        b.limb(ft, "Green", (0.32 * sx, 0.1, 0.16), (0.32 * sx, -0.14, 0.05), 0.065, 0.06)
        b.blob(ft, "Green", (0.32 * sx, -0.1, 0.045), radii=(0.13, 0.17, 0.045))
        b.spike(ft, "Claw", (0.32 * sx, 0.1, 0.07), (0.32 * sx, 0.22, 0.03), 0.03, seg=6)                # шпора
        toes = []
        for k in range(3):
            a = math.radians(-32 + 32 * k)
            base = (0.32 * sx + math.sin(a) * 0.08, -0.2, 0.04)
            tip = (base[0] + math.sin(a) * 0.07, -0.36 - math.cos(a) * 0.02, 0.032)
            b.limb(ft, "Green", base, tip, 0.04, 0.03, seg=10, soft=0.0, fuse=False)
            b.blob(ft, "Green", tip, radii=(0.03,) * 3, seg=8, rings=5, fuse=False)
            b.spike(ft, "Claw", tip, (tip[0] + math.sin(a) * 0.03, tip[1] - 0.08, 0.0), 0.026, seg=6)
            toes.append((base, tip))
        for k in range(2):
            (b0, t0), (b1, t1) = toes[k], toes[k + 1]
            ctr = tuple((b0[i] + b1[i] + t0[i] + t1[i]) / 4 for i in range(3))
            b.blob(ft, "Web", (ctr[0], ctr[1], 0.03), radii=(abs(t1[0] - t0[0]) * 0.45, 0.07, 0.008), seg=10,
                   rings=5, fuse=False)
    # ---------------- хвост: две кости, веер-плавник, гребешок
    b.limb("Tail1", "Green", (0, 0.2, 1.05), (0, 0.56, 0.8), 0.19, 0.12)
    b.limb("Tail2", "Green", (0, 0.56, 0.8), (0, 0.84, 0.62), 0.12, 0.055)
    b.blob("Tail2", "Green", (0, 0.84, 0.62), radii=(0.055, 0.06, 0.055))
    for k in range(4):
        y = 0.36 + k * 0.12
        z = 1.08 - k * 0.09
        bone = "Tail1" if k < 2 else "Tail2"
        b.spike(bone, "CrestDark", (0, y, z - 0.03), (0, y + 0.08, z + 0.08), 0.028, seg=5, flat=0.4)
    for k in range(6):
        el = 70 - k * 26
        d = (0, math.cos(math.radians(el)), math.sin(math.radians(el)))
        ln = 0.36 - abs(k - 2.5) * 0.03
        b.tuft("Tail2", "Crest" if k % 2 == 0 else "CrestDark", (0, 0.8, 0.64), d, ln, 0.12, normal=(1, 0, 0),
               flat=0.14, curl=0.05)
        b.spike("Tail2", "CrestDark", (0, 0.8, 0.64), (0, 0.8 + d[1] * ln * 1.1, 0.64 + d[2] * ln * 1.1), 0.011,
                seg=4)
    b.build()
    animate(b)
    return b


# ---------------------------------------------------------------- анимации
BASE = {"Spine": (5, 0, 0), "Chest": (4, 0, 0), "Head": (-6, 0, 0), "Jaw": (12, 0, 0),
        **sym("UpperArm", 8, 8, 0), **sym("Forearm", -6, 0, 0), **sym("Fingers", -4, 0, 0),
        "Tail1": (-4, 0, 0), "Tail2": (-6, 0, 0)}


def walk_pose(ph):
    """Тяжёлая переваливающаяся походка: бёдра качаются, плечи навстречу, хвост — волной с запаздыванием."""
    p = merge(BASE, {
        "Hips": (0, 7 * s(ph), 9 * s(ph)), "Spine": (9 + 2 * c(2 * ph), -4 * s(ph), -5 * s(ph)),
        "Chest": (5, -3 * s(ph, 0.05), -6 * s(ph, 0.05)), "Head": (-8 + 3 * c(2 * ph, 0.1), 3 * s(ph), 2 * s(ph)),
        "Jaw": (12 + 5 * s(2 * ph, 0.2), 0, 0), "Crest": (5 * s(2 * ph, 0.3), 0, 4 * s(ph, 0.2)),
        **sym("Gill", 0, 0, 8 * s(2 * ph, 0.35)),
        "UpperArm_L": (-28 * s(ph, 0.02), 12, 4), "UpperArm_R": (28 * s(ph, 0.02), -12, -4),
        "Forearm_L": (-14 - 14 * max(0.0, s(ph, 0.1)), 0, 0), "Forearm_R": (-14 - 14 * max(0.0, -s(ph, 0.1)), 0, 0),
        **sym("Fingers", -15 + 6 * s(2 * ph), 0, 0),
        "Tail1": (-4 + 3 * c(2 * ph), 0, 14 * s(ph, -0.08)), "Tail2": (-6, 0, 18 * s(ph, -0.2)),
        "loc": {"Hips": (0, 0, -0.07 + 0.055 * c(2 * ph, 0.08))}})
    ik = {}
    for leg, off in (("L", 0.0), ("R", 0.5)):
        q = ph + off
        lift = max(0.0, -s(q))
        ik[leg] = (0.02 * s(q) * (1 if leg == "L" else -1), -0.32 * c(q), 0.2 * lift ** 0.8, 18 * lift - 6 * max(0.0, s(q)))
    p["ik"] = ik
    return p


def idle_pose(ph):
    """Дыхание брюхом, медленный взгляд по сторонам, хлопанье жабр, гребень и хвост ходят волной."""
    br = s(ph)
    return merge(BASE, {
        "Spine": (5 + 2.5 * br, 0, 2 * s(ph, 0.2)), "Chest": (4 - 3 * br, 0, 1.5 * s(ph, 0.3)),
        "Head": (-6 - 2.5 * s(ph, 0.1), 3 * s(2 * ph, 0.15), 6 * s(ph, 0.05)),
        "Jaw": (12 + 7 * max(0.0, s(ph, 0.15)) + 2 * s(3 * ph), 0, 0),
        "Crest": (6 * s(ph, 0.3) + 2 * s(3 * ph), 0, 3 * s(2 * ph)),
        **sym("Gill", 0, 0, 10 * s(2 * ph, 0.1)),
        **sym("UpperArm", 8 + 3 * s(ph), 10 + 2 * br, 2), **sym("Forearm", -8 - 5 * s(ph, 0.2), 0, 0),
        "Fingers_L": (-4 - 8 * max(0.0, s(2 * ph, 0.3)), 0, 0), "Fingers_R": (-4 - 8 * max(0.0, s(2 * ph, 0.8)), 0, 0),
        "Tail1": (-4 + 2 * br, 0, 10 * s(ph)), "Tail2": (-6, 0, 12 * s(ph, -0.12)),
        "loc": {"Hips": (0, 0, -0.04 + 0.018 * br)}})


def animate(b):
    b.action("Idle", cycle(20, 90, idle_pose), loop=True)
    b.action("Walk", cycle(16, 32, walk_pose), loop=True)

    # удар лапой: замах всем корпусом → рывок (кадр 12 = 0,4 с) → проход дальше → возврат
    anti = merge(BASE, {"UpperArm_R": (10, 40, -10), "Forearm_R": (-40, 0, 0), "Spine": (2, 0, -8),
                        "Chest": (0, 0, -6), "Head": (-8, 0, 4), "Jaw": (22, 0, 0), "Fingers_R": (-30, 0, 0),
                        "Tail1": (0, 0, 8), "loc": {"Hips": (0, 0.04, -0.04)}})
    wind = merge(BASE, {"UpperArm_R": (5, 105, -45), "Forearm_R": (-75, 0, 0), "Fingers_R": (-5, 0, 0),
                        "UpperArm_L": (-25, 20, 10), "Forearm_L": (-40, 0, 0),
                        "Spine": (0, 0, -18), "Chest": (2, 0, -14), "Head": (-12, 0, 14), "Jaw": (38, 0, 0),
                        "Crest": (14, 0, 0), **sym("Gill", 0, 0, 18), "Tail1": (0, 0, 16), "Tail2": (0, 0, 14),
                        "loc": {"Hips": (0, 0.1, -0.07)}})
    mid = merge(wind, {"UpperArm_R": (-40, 70, 0), "Forearm_R": (-40, 0, 0), "Spine": (10, 0, 8),
                       "Chest": (8, 0, 8), "loc": {"Hips": (0, -0.08, -0.09)}})
    hit = merge(BASE, {"UpperArm_R": (-85, 0, 40), "Forearm_R": (-12, 0, 0), "Fingers_R": (5, 0, 0),
                       "UpperArm_L": (15, 25, 0), "Forearm_L": (-30, 0, 0),
                       "Spine": (14, 0, 16), "Chest": (8, 0, 16), "Head": (-4, 0, -6), "Jaw": (44, 0, 0),
                       "Crest": (-10, 0, 0), **sym("Gill", 0, 0, -6), "Tail1": (0, 0, -10), "Tail2": (0, 0, 4),
                       "loc": {"Hips": (0, -0.25, -0.1)}})
    follow = merge(hit, {"UpperArm_R": (-62, 0, 82), "Forearm_R": (-30, 0, 0), "Spine": (18, 0, 22),
                         "Chest": (10, 0, 18), "Head": (-6, 0, -10), "Tail1": (0, 0, -16), "Tail2": (0, 0, -12),
                         "loc": {"Hips": (0, -0.28, -0.12)}})
    settle = merge(follow, {"UpperArm_R": (-35, 0, 55), "Forearm_R": (-40, 0, 0), "Spine": (12, 0, 12),
                            "Chest": (6, 0, 8), "Jaw": (26, 0, 0), "Tail2": (0, 0, -16),
                            "loc": {"Hips": (0, -0.2, -0.08)}})
    b.action("Swipe", [(0, BASE), (4, anti), (9, wind), (11, mid), (12, hit), (15, follow), (20, settle),
                       (27, BASE)])

    # нырок: присел, руки вверх «рыбкой», уходит головой вниз (12-й кадр — в землю)
    crouch = merge(BASE, {"Spine": (22, 0, 0), "Chest": (10, 0, 0), "Head": (-22, 0, 0), "Jaw": (24, 0, 0),
                          **sym("UpperArm", 35, 22, 0), **sym("Forearm", -45, 0, 0), **sym("Fingers", -30, 0, 0),
                          "Crest": (-12, 0, 0), **sym("Gill", 0, 0, -14), "Tail1": (12, 0, 0), "Tail2": (8, 0, 0),
                          "loc": {"Hips": (0, 0.1, -0.34)}})
    arms_up = merge(crouch, {**sym("UpperArm", -120, -10, 0), **sym("Forearm", -20, 0, 0),
                             **sym("Fingers", 5, 0, 0), "Spine": (12, 0, 0), "Head": (-5, 0, 0),
                             "loc": {"Hips": (0, 0.05, -0.18)}})
    dive = merge(BASE, {"Spine": (55, 0, 0), "Chest": (20, 0, 0), "Head": (22, 0, 0), "Jaw": (4, 0, 0),
                        "Crest": (-28, 0, 0), **sym("Gill", 0, 0, -22),
                        **sym("UpperArm", -175, -10, 0), **sym("Forearm", -4, 0, 0), **sym("Fingers", 8, 0, 0),
                        "Tail1": (40, 0, 0), "Tail2": (25, 0, 0), "loc": {"Hips": (0, -0.2, 0.2)}})
    b.action("Dive", [(0, BASE), (5, merge(crouch, {"loc": {"Hips": (0, 0.06, -0.2)}})), (8, crouch),
                      (10, arms_up), (12, dive), (16, merge(dive, {"Tail1": (50, 0, 6), "Tail2": (35, 0, 10)})),
                      (21, merge(dive, {"Tail1": (45, 0, -6), "Tail2": (30, 0, -10)}))])

    # выскок: вылетает с раскрытой пастью, руки в стороны, гребень дыбом, оседает
    burst = merge(BASE, {"Spine": (-20, 0, 0), "Chest": (-8, 0, 0), "Head": (-32, 0, 0), "Jaw": (58, 0, 0),
                         "Crest": (24, 0, 0), **sym("Gill", 0, 0, 30),
                         **sym("UpperArm", -165, -15, 0), **sym("Forearm", -10, 0, 0), **sym("Fingers", 10, 0, 0),
                         "Tail1": (-25, 0, 0), "Tail2": (-15, 0, 0), "loc": {"Hips": (0, 0, 0.12)}})
    spread = merge(BASE, {"Spine": (-10, 0, 0), "Chest": (-6, 0, 0), "Head": (-26, 0, 0), "Jaw": (52, 0, 0),
                          "Crest": (18, 0, 0), **sym("Gill", 0, 0, 26),
                          **sym("UpperArm", -20, -100, 0), **sym("Forearm", -40, 0, 0), **sym("Fingers", 0, 0, 0),
                          "Tail1": (10, 0, 0), "loc": {"Hips": (0, 0, -0.02)}})
    land = merge(spread, {"Spine": (14, 0, 0), "Chest": (8, 0, 0), "Head": (-14, 0, 0), "Jaw": (34, 0, 0),
                          **sym("UpperArm", 10, -70, 0), **sym("Forearm", -55, 0, 0), "Crest": (-6, 0, 0),
                          "Tail1": (-10, 0, 0), "loc": {"Hips": (0, 0.06, -0.2)}})
    b.action("Emerge", [(0, burst), (5, merge(burst, {"Head": (-36, 0, 0), "Jaw": (62, 0, 0)})), (9, spread),
                        (13, land), (17, merge(land, {"Head": (-18, 0, 6), "Jaw": (40, 0, 0)})),
                        (22, merge(land, {"Head": (-18, 0, -6)})), (30, BASE)])

    # прыжок-захват: глубокий присед с раскачкой, руки назад → полёт с раскинутыми лапами
    prep = merge(crouch, {**sym("UpperArm", 50, -40, 0), **sym("Forearm", -50, 0, 0), **sym("Fingers", -40, 0, 0),
                          "Jaw": (32, 0, 0), "Crest": (10, 0, 0), **sym("Gill", 0, 0, 24)})
    b.action("Prep", [(0, BASE), (5, merge(crouch, {"loc": {"Hips": (0, 0.06, -0.2)}})), (9, prep),
                      (12, merge(prep, {"Spine": (28, 0, 0), "loc": {"Hips": (0, 0.13, -0.38)}})),
                      (14, merge(prep, {"Spine": (24, 0, 0), "loc": {"Hips": (0, 0.11, -0.35)}})),
                      (16, merge(prep, {"Spine": (28, 0, 0), "loc": {"Hips": (0, 0.13, -0.38)}}))])
    leap = merge(BASE, {"Spine": (15, 0, 0), "Chest": (5, 0, 0), "Head": (-22, 0, 0), "Jaw": (56, 0, 0),
                        "Crest": (-24, 0, 0), **sym("Gill", 0, 0, -18),
                        **sym("UpperArm", -85, -45, 0), **sym("Forearm", -20, 0, 0), **sym("Fingers", 10, 0, 0),
                        "Tail1": (30, 0, 0), "Tail2": (20, 0, 0),
                        "ik": {"L": (0, 0.15, 0.4, -20), "R": (0, 0.25, 0.32, -20)}})
    reach = merge(leap, {**sym("UpperArm", -80, -30, -10), **sym("Forearm", -32, 0, 0), **sym("Fingers", -20, 0, 0),
                         "Jaw": (62, 0, 0), "Tail1": (18, 0, 0), "Tail2": (28, 0, 0),
                         "ik": {"L": (0, -0.05, 0.25, -10), "R": (0, 0.05, 0.22, -10)}})
    b.action("Leap", [(0, prep), (3, merge(leap, {"Spine": (5, 0, 0), "Tail1": (10, 0, 0)})), (6, leap),
                      (12, reach), (18, reach)])

    # держит героя: сжатые лапы, пасть клацает, жабры и гребень трепещут
    hold = merge(BASE, {"Spine": (10, 0, 0), "Chest": (4, 0, 0), "Head": (-15, 0, 0), "Jaw": (40, 0, 0),
                        **sym("UpperArm", -70, 0, -25), **sym("Forearm", -45, 0, -10), **sym("Fingers", -45, 0, -10)})
    b.action("Grab", cycle(10, 20, lambda ph: merge(hold, {
        "Spine": (10 + 3 * s(ph), 0, 6 * s(ph)), "Chest": (4, 0, 4 * s(ph, 0.1)),
        "Head": (-15 + 3 * s(2 * ph), 0, -5 * s(ph, 0.15)),
        "Jaw": (34 + 16 * max(0.0, s(2 * ph, 0.25)), 0, 0), "Crest": (10 * s(ph) + 4 * s(3 * ph), 0, 0),
        **sym("Gill", 0, 0, 14 * s(2 * ph)), "Tail1": (0, 0, 12 * s(ph, -0.1)), "Tail2": (0, 0, 16 * s(ph, -0.25))})),
        loop=True)

    # бросок: вскидывает над головой (замах с задержкой) → бьёт об пол на 16-м кадре → отдача, выпрямляется
    lift = merge(BASE, {"Spine": (-16, 0, 0), "Chest": (-8, 0, 0), "Head": (-28, 0, 0), "Jaw": (52, 0, 0),
                        "Crest": (20, 0, 0), **sym("Gill", 0, 0, 26),
                        **sym("UpperArm", -170, 0, -10), **sym("Forearm", -25, 0, 0), **sym("Fingers", -45, 0, -10),
                        "Tail1": (-20, 0, 0), "Tail2": (-10, 0, 0), "loc": {"Hips": (0, 0.06, 0.04)}})
    slam = merge(BASE, {"Spine": (50, 0, 0), "Chest": (14, 0, 0), "Head": (-12, 0, 0), "Jaw": (30, 0, 0),
                        "Crest": (-18, 0, 0), **sym("Gill", 0, 0, -16),
                        **sym("UpperArm", -40, 0, -15), **sym("Forearm", -10, 0, 0), **sym("Fingers", 10, 0, 0),
                        "Tail1": (28, 0, 0), "Tail2": (20, 0, 0), "loc": {"Hips": (0, -0.2, -0.3)}})
    b.action("Slam", [(0, hold), (6, merge(lift, {**sym("UpperArm", -140, 0, -15), "Spine": (-6, 0, 0)})),
                      (10, lift), (13, merge(lift, {"Spine": (-22, 0, 0), "Chest": (-12, 0, 0)})),
                      (15, merge(slam, {"Spine": (38, 0, 0), "loc": {"Hips": (0, -0.15, -0.22)}})), (16, slam),
                      (19, merge(slam, {"Spine": (54, 0, 0), "Tail1": (35, 0, 0), "loc": {"Hips": (0, -0.2, -0.33)}})),
                      (24, merge(slam, {"Head": (-24, 0, 0), "Jaw": (46, 0, 0)})),
                      (32, BASE)])

    # рёв-призыв: набирает воздух → рёв с мотанием головой, жабры и гребень дыбом
    inhale = merge(BASE, {"Spine": (12, 0, 0), "Chest": (10, 0, 0), "Head": (-4, 0, 0), "Jaw": (8, 0, 0),
                          **sym("UpperArm", 15, 30, 0), **sym("Forearm", -55, 0, 0), **sym("Fingers", -45, 0, 0),
                          "Crest": (-10, 0, 0), **sym("Gill", 0, 0, -12), "loc": {"Hips": (0, 0.05, -0.1)}})
    roar = merge(BASE, {"Spine": (-15, 0, 0), "Chest": (-10, 0, 0), "Head": (-30, 0, 0), "Jaw": (62, 0, 0),
                        "Crest": (26, 0, 0), **sym("Gill", 0, 0, 32),
                        **sym("UpperArm", -30, -110, 0), **sym("Forearm", -30, 0, 0), **sym("Fingers", 10, 0, 0),
                        "Tail1": (30, 0, 0), "Tail2": (20, 0, 0), "loc": {"Hips": (0, 0, 0.02)}})
    b.action("Summon", [(0, BASE), (7, inhale), (12, roar),
                        (16, merge(roar, {"Head": (-32, 0, 10), "Crest": (30, 0, 6), **sym("Gill", 0, 0, 22)})),
                        (20, merge(roar, {"Head": (-30, 0, -10), "Crest": (24, 0, -6)})),
                        (24, merge(roar, {"Head": (-32, 0, 9), **sym("Gill", 0, 0, 34)})),
                        (28, merge(roar, {"Head": (-28, 0, -6)})), (32, roar), (39, BASE)])

    # оглушён: отшатнулся, мотает головой, руки повисли
    dazed = merge(BASE, {"Spine": (-12, 0, 10), "Chest": (-6, 0, 6), "Head": (-20, 0, -10), "Jaw": (32, 0, 0),
                         **sym("UpperArm", 20, 30, 0), **sym("Forearm", -10, 0, 0), **sym("Fingers", 0, 0, 0),
                         "Crest": (-14, 0, 0), **sym("Gill", 0, 0, -18), "Tail1": (-10, 0, -10),
                         "loc": {"Hips": (0, 0.18, -0.05)}})
    b.action("Hurt", [(0, BASE), (2, merge(dazed, {"Spine": (-18, 0, 14), "Head": (-26, 0, -14)})), (5, dazed),
                      (9, merge(dazed, {"Head": (-14, 0, 12), "Spine": (-8, 0, -4), "Chest": (-4, 0, -6)})),
                      (12, merge(dazed, {"Head": (-18, 0, -6)})), (17, BASE)])

    # смерть: последний рёв, шатается, валится на спину; хвост и гребень обмякают
    fallen = {"Hips": (-80, 0, 0), "Spine": (-10, 0, 0), "Chest": (-4, 0, 0), "Head": (-10, 0, 15),
              "Jaw": (50, 0, 0), "Crest": (-30, 0, 20), **sym("Gill", 0, 0, -20),
              **sym("UpperArm", -60, -70, 0), **sym("Forearm", -20, 0, 0), **sym("Fingers", -30, 0, 0),
              **sym("Thigh", -60, 10, 0), **sym("Shin", 30, 0, 0),
              "Tail1": (-60, 0, 0), "Tail2": (-10, 0, 0), "loc": {"Hips": (0, 0.3, -0.62)}}
    b.action("Death", [(0, BASE), (8, merge(roar, {"Jaw": (62, 0, 0)})),
                       (14, merge(roar, {"Spine": (-24, 0, 8), "Head": (-36, 0, -10)})),
                       (19, merge(roar, {"Spine": (-30, 0, -6), "Chest": (-14, 0, 0), **sym("UpperArm", -40, -80, 0),
                                         "loc": {"Hips": (0, 0.08, -0.06)}})),
                       (28, merge(fallen, {"Hips": (-60, 0, 0), "loc": {"Hips": (0, 0.2, -0.4)}})),
                       (32, merge(fallen, {"Hips": (-84, 0, 0), "loc": {"Hips": (0, 0.3, -0.64)}})),
                       (36, merge(fallen, {"Hips": (-78, 0, 0), "Head": (-4, 0, 18), "loc": {"Hips": (0, 0.3, -0.6)}})),
                       (40, fallen), (46, merge(fallen, {"Jaw": (44, 0, 0), "Head": (-12, 0, 18)}))], plant=False)


if __name__ == "__main__":
    b = build()
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    b.export(OUT_BLEND, OUT_GLB, "Idle")
    if "--preview" in sys.argv:
        rk.render_beauty(b, "Idle", 0, os.path.join(HERE, "boss_closeup.png"), cam_dist=6.2, look_h=1.25,
                         cam_h=2.1, yaw=-32)
        rk.render_sheet(b, [("Idle", 0), ("Walk", 8), ("Swipe", 9), ("Swipe", 12), ("Dive", 12), ("Emerge", 9),
                            ("Prep", 12), ("Leap", 12), ("Grab", 0), ("Slam", 13), ("Slam", 16), ("Summon", 16),
                            ("Hurt", 5), ("Death", 46)],
                        os.path.join(HERE, "boss_preview.png"), cam_dist=6.5, look_h=1.3, cam_h=2.0)
