"""Скачивает обложки базы Notion через публичный прокси картинок, ужимает в webp 600px."""
import json, os, sys, hashlib, urllib.request, urllib.parse, concurrent.futures as cf, io
from PIL import Image
BASE, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
rows = json.load(open(BASE, encoding="utf-8"))["rows"]
jobs = {}
for r in rows:
    links = r.get("Обложка__links") or []
    if links:
        u = links[0]
        name = hashlib.md5(u.encode()).hexdigest()[:16] + ".webp"
        jobs.setdefault(name, (u, r["id"]))
        r["__cover_file"] = name


def fetch(item):
    name, (u, bid) = item
    dst = os.path.join(OUT, name)
    if os.path.exists(dst): return name, "skip"
    src = u if u.startswith("http") and not u.startswith("https://prod-files-secure") else \
        "https://netris.notion.site/image/" + urllib.parse.quote(u, safe="") + f"?table=block&id={bid}&cache=v2"
    try:
        data = urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
        im = Image.open(io.BytesIO(data)).convert("RGB")
        im.thumbnail((600, 600))
        im.save(dst, "WEBP", quality=80)
        return name, "ok"
    except Exception as e:
        return name, "ERR " + str(e)[:80]


res = {}
with cf.ThreadPoolExecutor(8) as ex:
    for name, st in ex.map(fetch, jobs.items()):
        res[name] = st
json.dump(rows, open(BASE.replace(".json", "_covers.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(Counter(v.split()[0] for v in res.values()))
