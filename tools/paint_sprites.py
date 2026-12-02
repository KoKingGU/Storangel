#!/usr/bin/env python3
"""Storangel: превращает запечённые модули (art_source/sprite_bakes) в «рисованные» спрайты.

Это процедурный художник-заглушка для прототипа: листва рисуется пятнами-листьями
в 3 тона (тень с холодным оттенком, средний, светлый с тёплым), камень и стволы
сглаживаются в плоские мазки с полосами, всё обводится тёмной «чернильной» линией.
Цвета берутся из вершинных цветов модуля, поэтому палитра проекта сохраняется.

Если художник нарисует спрайт вручную, просто положи PNG того же размера
в assets/sprites/<модуль>.png (якорь основания хранится в <модуль>.json).

Запуск: python3 tools/paint_sprites.py   (нужны numpy, pillow, opencv-python-headless)
"""
import colorsys
import json
import math
import os
import random
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAKES = os.path.join(ROOT, "art_source", "sprite_bakes")
OUT = os.path.join(ROOT, "assets", "sprites")
OUT_SCALE = 0.5  # итоговая плотность = 48 px/м
INK = np.array([0.09, 0.07, 0.13])  # как outline_color в outline_post.gdshader

# Тона как в материалах HadesArena.blend (Art) и в shaders/toon_vertex_color.gdshader:
# цвет × холодная тень / тёплый свет, полутень = смесь 45/55. Считается в линейном цвете.
SHADOW_STONE = np.array([0.36, 0.32, 0.54])
SHADOW_LEAF = np.array([0.24, 0.35, 0.45])
LIT = np.array([1.06, 1.02, 0.92])
MOTTLE_LIGHT = np.array([1.12, 1.109, 1.053])


def to_lin(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def load(path):
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32) / 255.0


def lum(c):
    return c[..., 0] * 0.299 + c[..., 1] * 0.587 + c[..., 2] * 0.114


def shift(rgb, dh, ds, dv):
    """Сдвиг оттенка/насыщенности/яркости — тени холоднее, свет теплее (как в рисованных играх)."""
    h, s, v = colorsys.rgb_to_hsv(*np.clip(rgb, 0, 1))
    return np.array(colorsys.hsv_to_rgb((h + dh) % 1.0, np.clip(s * ds, 0, 1), np.clip(v * dv, 0, 1)))


def tones(albedo):
    """тень, полутень, свет, светлое пятно — для одного цвета (sRGB) или картинки."""
    a = to_lin(np.asarray(albedo, dtype=np.float64))
    leaf = np.clip((a[..., 1:2] - np.maximum(a[..., 0:1], a[..., 2:3])) * 6.0 / 0.45, 0, 1) if a.ndim > 1 \
        else np.clip((a[1] - max(a[0], a[2])) * 6.0 / 0.45, 0, 1)
    sh = SHADOW_STONE + (SHADOW_LEAF - SHADOW_STONE) * leaf
    return (
        to_srgb(a * sh),
        to_srgb(a * (sh * 0.45 + LIT * 0.55)),
        to_srgb(a * LIT),
        to_srgb(a * LIT * MOTTLE_LIGHT),
    )


def classify(flat, alpha):
    hsv = cv2.cvtColor((np.clip(flat[..., :3], 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    h, s, v = hsv[..., 0] * 2, hsv[..., 1] / 255, hsv[..., 2] / 255
    solid = alpha > 0.5
    green = (h > 55) & (h < 170) & (s > 0.25)
    pink = ((h < 20) | (h > 320)) & (s > 0.15) & (v > 0.6)
    golden = (h >= 35) & (h <= 55) & (s > 0.45) & (v > 0.6)
    foliage = solid & (green | pink | golden)
    return foliage, solid & ~foliage


def leaf_poly(cx, cy, r, ang):
    """Заострённый лист (как в референсе), r — длина."""
    pts = []
    for t in np.linspace(0, 2 * math.pi, 14, endpoint=False):
        x = math.cos(t) * r
        y = math.sin(t) * r * 0.55 * (1 - 0.35 * math.cos(t))
        pts.append((cx + x * math.cos(ang) - y * math.sin(ang), cy + x * math.sin(ang) + y * math.cos(ang)))
    return pts


# Направление на солнце в осях камеры (x вправо, y вверх, z к зрителю); как Sun в scenes/main.tscn.
LIGHT_DIR = np.array([-0.599, 0.414, 0.686])
LIGHT_DIR = LIGHT_DIR / np.linalg.norm(LIGHT_DIR)


def rgb255(c, a=255):
    return tuple(int(np.clip(v, 0, 1) * 255) for v in c) + (a,)


def leaf_blob(draw, leaves, r, color, dy=0.0, k=1.0):
    for lx, ly, a in leaves:
        draw.polygon(leaf_poly(lx, ly + dy, r * k, a), fill=color)


def paint_foliage(canvas, mask, flat, shade, ppm, rng, scale=1.0):
    """Листва крупными пятнами-«шапками»: тёмная подложка снизу, основной тон, светлая шапка сверху-слева."""
    h, w = mask.shape
    draw = ImageDraw.Draw(canvas)
    cluster_r = 0.75 * ppm * scale
    leaf_r = 0.23 * ppm * scale
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return
    step = cluster_r * 0.95
    pts = []
    for gy in np.arange(ys.min(), ys.max() + 1, step * 0.8):
        for gx in np.arange(xs.min(), xs.max() + 1, step):
            x = int(gx + rng.uniform(-0.35, 0.35) * step)
            y = int(gy + rng.uniform(-0.35, 0.35) * step)
            if 0 <= x < w and 0 <= y < h and mask[y, x]:
                pts.append((x, y))
    pts.sort(key=lambda p: p[1])  # дальние (выше на экране) рисуем первыми
    sh_blur = cv2.GaussianBlur(shade.astype(np.float32), (0, 0), cluster_r * 0.6)
    for x, y in pts:
        shadow, mid, lit, hi = tones(flat[y, x, :3])
        l = float(sh_blur[y, x])
        leaves = []
        for _ in range(rng.randint(9, 13)):
            a = rng.uniform(0, 2 * math.pi)
            d = math.sqrt(rng.uniform(0.0, 1.0)) * cluster_r * 0.7
            leaves.append((x + math.cos(a) * d, y + math.sin(a) * d * 0.75, a + rng.uniform(-0.6, 0.6)))
        base = mid if l > 0.35 else shadow
        top = lit if l > 0.35 else mid
        leaf_blob(draw, leaves, leaf_r, rgb255(shadow * 0.7), dy=leaf_r * 0.45, k=1.2)
        leaf_blob(draw, leaves, leaf_r, rgb255(base), k=1.15)
        # Светлая шапка: листья в верхней-левой части пятна, чуть меньше.
        cap = [(lx - leaf_r * 0.25, ly - leaf_r * 0.35, a) for lx, ly, a in leaves
               if (lx - x) * -0.45 + (ly - y) * -0.9 > -cluster_r * 0.1]
        leaf_blob(draw, cap, leaf_r, rgb255(top), k=0.95)
        if l > 0.6:
            hl = [(lx - leaf_r * 0.3, ly - leaf_r * 0.45, a) for lx, ly, a in cap[: rng.randint(1, 3)]]
            leaf_blob(draw, hl, leaf_r, rgb255(hi), k=0.55)


def paint_solid(flat, shade, mask, ppm, rng):
    """Камень/ствол: три плоских тона по свету + мазки кистью и линия на границе тени."""
    h, w = mask.shape
    l = cv2.GaussianBlur(shade.astype(np.float32), (0, 0), ppm * 0.03)
    base = cv2.medianBlur((np.clip(flat[..., :3], 0, 1) * 255).astype(np.uint8), 5).astype(np.float32) / 255
    sh, mid, lt, _ = tones(base)
    band = np.where(l < 0.08, 0, np.where(l < 0.5, 1, 2))
    out = np.where(band[..., None] == 0, sh, np.where(band[..., None] == 1, mid, lt))
    strokes = np.zeros((h, w), np.float32)
    for _ in range(int(w * h / (ppm * ppm) * 8)):
        x = rng.randint(0, w - 1)
        y = rng.randint(0, h - 1)
        if not mask[y, x]:
            continue
        length = rng.uniform(0.2, 0.7) * ppm
        cv2.line(strokes, (x, y), (x + rng.randint(-2, 2), int(y + length)), rng.uniform(-1, 1), max(1, int(ppm * 0.03)))
    strokes = cv2.GaussianBlur(strokes, (0, 0), 1.5)
    out = out * (1 + 0.08 * strokes[..., None])
    edges = cv2.Canny((band * 100).astype(np.uint8), 50, 150) > 0
    edges = cv2.dilate(edges.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    out[edges] = out[edges] * 0.72 + INK * 0.28
    return np.clip(out, 0, 1)


def ink_outline(rgba, ppm):
    alpha = rgba[..., 3] > 0.5
    k = max(2, int(ppm * 0.05))
    grown = cv2.dilate(alpha.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))) > 0
    ring = grown & ~alpha
    rgba[ring, :3] = INK
    rgba[ring, 3] = 1.0
    # Внутренние контуры по сильному перепаду яркости.
    g = lum(rgba[..., :3])
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    inner = (np.hypot(gx, gy) > 1.6) & alpha
    rgba[inner, :3] = rgba[inner, :3] * 0.55 + INK * 0.45
    return rgba


def paint(name):
    meta = json.load(open(os.path.join(BAKES, name + ".json")))
    lit = load(os.path.join(BAKES, name + "_lit.png"))
    flat = load(os.path.join(BAKES, name + "_flat.png"))
    ppm = meta["ppm"]
    rng = random.Random(name)
    alpha = lit[..., 3]
    normal = load(os.path.join(BAKES, name + "_normal.png"))[..., :3] * 2 - 1
    shade = np.clip(normal @ LIGHT_DIR, 0, 1)
    foliage, solid = classify(flat, alpha)
    # Мелкие островки листвы (плющ на колонне) рисуем мелкими листьями.
    is_tree = foliage.sum() > solid.sum()

    h, w = alpha.shape
    rgba = np.zeros((h, w, 4), np.float32)
    s = paint_solid(flat, shade, solid, ppm, rng)
    rgba[solid, :3] = s[solid]
    rgba[solid, 3] = 1
    canvas = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    paint_foliage(canvas, foliage, flat, shade, ppm, rng, scale=1.0 if is_tree else 0.45)
    rgba = np.asarray(canvas).astype(np.float32) / 255
    # Пятна листвы не должны вылезать сильно дальше силуэта модуля (иначе не совпадёт с 3D).
    limit = cv2.dilate((alpha > 0.5).astype(np.uint8), np.ones((int(ppm * 0.2),) * 2, np.uint8)) > 0
    rgba[~limit] = 0
    rgba = ink_outline(rgba, ppm)

    img = Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA")
    ow, oh = int(round(w * OUT_SCALE)), int(round(h * OUT_SCALE))
    img = img.resize((ow, oh), Image.LANCZOS)
    os.makedirs(OUT, exist_ok=True)
    img.save(os.path.join(OUT, name + ".png"), optimize=True)
    meta.update({
        "ppm": ppm * OUT_SCALE, "width": ow, "height": oh,
        "origin_px": [meta["origin_px"][0] * OUT_SCALE, meta["origin_px"][1] * OUT_SCALE],
    })
    json.dump(meta, open(os.path.join(OUT, name + ".json"), "w"), indent=1)
    print("painted", name, img.size)


if __name__ == "__main__":
    names = sys.argv[1:] or sorted(f[:-5] for f in os.listdir(BAKES) if f.endswith(".json"))
    for n in names:
        paint(n)
