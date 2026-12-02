#!/usr/bin/env python3
"""Storangel: перекрашивает готовые .glb стартовой зоны в новую палитру, не трогая геометрию.

Почему не пересобрать build_start_zone.py с новой палитрой: при пересборке в новом Blender
расстановка деревьев и кустов получается другой, а карта должна остаться той же.

Запускать по исходным (неперекрашенным) файлам из git, иначе цвет сдвинется дважды.

Каждый вершинный цвет = цвет роли палитры × небольшой множитель (свет сверху, разброс).
Скрипт находит ближайшие роли старой палитры по оттенку и умножает цвет на отношение
«новый цвет роли / старый цвет роли» (плавно, по нескольким ближайшим ролям).

Запуск:
    python3 tools/recolor_glb.py art_source/palette_used.json art_source/palette_hades.json \
        assets/start_zone/start_zone.glb assets/start_zone/modules/*.glb
Файлы перезаписываются (откат — через git).
"""
import json
import struct
import sys

import numpy as np


def lin(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def build_map(old_path, new_path):
    old, new = json.load(open(old_path)), json.load(open(new_path))
    keys = [k for k in old if k in new]
    po = np.array([lin(old[k]) for k in keys])
    pn = np.array([lin(new[k]) for k in keys])
    ratio = pn / np.maximum(po, 1e-4)
    po_chroma = po / np.maximum(po.sum(1, keepdims=True), 1e-6)
    po_lum = po.sum(1)

    def remap(c, mask=None):
        s = c.sum(1, keepdims=True)
        chroma = c / np.maximum(s, 1e-6)
        # расстояние: оттенок важнее яркости (яркость у вершин гуляет на ±30%)
        d = (np.linalg.norm(chroma[:, None, :] - po_chroma[None], axis=2) * 6.0
             + np.abs(np.log(np.maximum(s, 1e-4) / np.maximum(po_lum[None], 1e-4))) * 0.25)
        if mask is not None:
            d = d + np.where(mask, 0.0, 1e3)[None]
        w = np.exp(-(d - d.min(1, keepdims=True)) / 0.04)
        w /= w.sum(1, keepdims=True)
        return c * (w @ ratio)

    # Обрывы (cliff_*) по цвету не отличить от коры деревьев (bark_*): роли обрыва
    # разрешены только мешу земли Terrain, остальным — все роли, кроме обрыва.
    cliff = np.array([k.startswith("cliff_") for k in keys])

    def remap_for(mesh_name, c):
        return remap(c, None if mesh_name.startswith("Terrain") else ~cliff)

    return remap_for


def recolor(path, remap):
    b = bytearray(open(path, "rb").read())
    jlen = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jlen])
    bin_off = 20 + jlen + 8
    n = 0
    for m in j["meshes"]:
        for p in m["primitives"]:
            ai = p["attributes"].get("COLOR_0")
            if ai is None:
                continue
            a = j["accessors"][ai]
            if a["componentType"] != 5126:
                print("  пропуск (не float):", m.get("name"))
                continue
            comps = {"VEC3": 3, "VEC4": 4}[a["type"]]
            bv = j["bufferViews"][a["bufferView"]]
            stride = bv.get("byteStride", comps * 4)
            off = bin_off + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
            arr = np.ndarray((a["count"], comps), np.float32, buffer=b, offset=off, strides=(stride, 4))
            arr[:, :3] = remap(m.get("name", ""), arr[:, :3].astype(np.float64)).astype(np.float32)
            n += a["count"]
    open(path, "wb").write(bytes(b))
    print("recolored", path, n, "вершин")


if __name__ == "__main__":
    old_pal, new_pal, *files = sys.argv[1:]
    remap = build_map(old_pal, new_pal)
    for f in files:
        recolor(f, remap)
