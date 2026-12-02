"""Сжатие веб-версии для GitHub Pages (запускается в CI после экспорта, ДО cache_bust.py).

Использование: python3 .github/scripts/web_compress.py <папка сборки>

GitHub Pages не даёт настроить заголовки сервера, поэтому заранее сжатые файлы он сам не отдаёт.
Делаем так:
1. Рядом с index.wasm и index.pck кладём index.wasm.gz и index.pck.gz (gzip, максимальное сжатие).
2. В index.html вписываем их размеры (window.STORANGEL_GZ). Страница web/shell.html качает .gz
   и распаковывает их в браузере (DecompressionStream). Обычные файлы остаются как запасной вариант
   для старых браузеров.
"""
import gzip
import json
import os
import sys

out_dir = sys.argv[1]
page = open(os.path.join(out_dir, "index.html"), encoding="utf-8").read()
if "window.STORANGEL_GZ" not in page:
    # Страница не из web/shell.html — она не умеет распаковывать .gz, сжатые копии ей не нужны.
    print("index.html без поддержки .gz — пропускаю сжатие")
    sys.exit(0)
sizes = {}
for name in ("index.wasm", "index.pck"):
    src = os.path.join(out_dir, name)
    data = open(src, "rb").read()
    # mtime=0 — одинаковый файл при одинаковом содержимом.
    packed = gzip.compress(data, compresslevel=9, mtime=0)
    assert gzip.decompress(packed) == data
    open(src + ".gz", "wb").write(packed)
    sizes[name] = len(packed)
    print("%s: %.1f МБ -> %.1f МБ (.gz)" % (name, len(data) / 1048576, len(packed) / 1048576))

path = os.path.join(out_dir, "index.html")
s = open(path, encoding="utf-8").read()
head = "<head>"
assert head in s, "<head> not found"
s = s.replace(head, head + "\n<script>window.STORANGEL_GZ=%s;</script>" % json.dumps(sizes), 1)
open(path, "w", encoding="utf-8").write(s)
print("total download: %.1f МБ" % (sum(sizes.values()) / 1048576))
