"""Из главного PDF каждой единицы: число страниц, текст первых страниц (для ИИ), обложка (страница 1 -> webp 600px).
Выход: _служебное/pdf_info.json {uid: {pages, text, cover}}, обложки в site/covers/<uid>.webp. Дописывает, можно перезапускать.
Запуск: python -P scripts/pdf_text.py  (pymupdf стоит в пользовательских пакетах, поэтому не -I)."""
import json, os, re, sys, io
import pymupdf
from PIL import Image
sys.stdout.reconfigure(encoding="utf-8")
pymupdf.TOOLS.mupdf_display_errors(False)
SV = "F:/DND/Атлас Приключений/_служебное"
SRC = "F:/DND/Атлас Приключений/_исходники"
COV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "covers")
units = json.load(open(os.path.join(SV, "units.json"), encoding="utf-8"))
op = os.path.join(SV, "pdf_info.json")
info = json.load(open(op, encoding="utf-8")) if os.path.exists(op) else {}


PLACED = json.load(open(os.path.join(SV, "placed.json"), encoding="utf-8")) if os.path.exists(os.path.join(SV, "placed.json")) else {}
KEY_OF = {u["uid"]: u["key"] for u in units}
UID_OF_SRC = {s: u["uid"] for u in units for s in u["src"]}


def local(path):
    p = os.path.join(SRC, *path.split(":", 1)[-1].strip("/").split("/"))
    uid = UID_OF_SRC.get(path)
    if not os.path.exists(p) and uid in PLACED:  # уже переложен organize.py в красивое дерево
        rel = path.split(":", 1)[-1].strip("/")[len(KEY_OF[uid]):].strip("/")
        base = os.path.join("F:/DND/Атлас Приключений", *PLACED[uid].split("/"))
        p = os.path.join(base, *rel.split("/")) if rel else base
    return p


def clean(t):
    t = re.sub(r"[ \t\u00a0]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    lines = [l.strip() for l in t.split("\n") if len(l.strip()) > 2 and not re.fullmatch(r"[\d\s\W]+", l.strip())]
    return "\n".join(lines)


n = 0
for u in units:
    if u["uid"] in info or not u.get("main"): continue
    p = local(u["main"])
    if not os.path.exists(p): continue
    rec = {}
    try:
        doc = pymupdf.open(p)
        rec["pages"] = doc.page_count
        txt = ""
        for i in range(min(doc.page_count, 8)):
            txt += clean(doc[i].get_text()) + "\n"
            if len(txt) > 2600: break
        rec["text"] = txt[:2600]
        pix = doc[0].get_pixmap(dpi=72)
        if pix.width < 300:
            pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(600 / max(pix.width, 1), 600 / max(pix.width, 1)))
        im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
        im.thumbnail((600, 840))
        # пустая/почти однотонная страница — не обложка
        ext = im.convert("L").getextrema()
        if ext[1] - ext[0] > 40:
            im.save(os.path.join(COV, u["uid"] + ".webp"), "WEBP", quality=78)
            rec["cover"] = u["uid"] + ".webp"
        doc.close()
    except Exception as e:
        rec["error"] = str(e)[:120]
    info[u["uid"]] = rec
    n += 1
    if n % 25 == 0:
        json.dump(info, open(op, "w", encoding="utf-8"), ensure_ascii=False); print("pdf", n, flush=True)
# единицы без PDF (карты, токены, раздатки картинками): обложка — первая картинка
IMG = (".jpg", ".jpeg", ".png", ".webp", ".jfif")
for u in units:
    if u["uid"] in info or u.get("main"): continue
    imgs = [s for s in u["src"] if s.lower().endswith(IMG)]
    if not imgs: continue
    p = local(sorted(imgs)[0])
    if not os.path.exists(p): continue
    try:
        im = Image.open(p); im.draft("RGB", (900, 900)); im = im.convert("RGB"); im.thumbnail((600, 840))
        im.save(os.path.join(COV, u["uid"] + ".webp"), "WEBP", quality=76)
        info[u["uid"]] = {"cover": u["uid"] + ".webp", "images": len(imgs)}
        n += 1
    except Exception as e:
        info[u["uid"]] = {"error": str(e)[:120]}
json.dump(info, open(op, "w", encoding="utf-8"), ensure_ascii=False)
print("готово, новых", n, "всего", len(info))
