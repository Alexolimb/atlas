"""Текст и обложки из PDF, скачанных fetch_sources.py (по id карточки). Запуск: python -P -X utf8 scripts/sources_pdf.py"""
import json, os, re, io, sys
import pymupdf
from PIL import Image
pymupdf.TOOLS.mupdf_display_errors(False)
SV = "F:/DND/Атлас Приключений/_служебное"
COV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "covers")
sp = SV + "/sources.json"; src = json.load(open(sp, encoding="utf-8"))
n = 0
for cid, rec in src.items():
    f = rec.get("file")
    if not f or not f.lower().endswith(".pdf") or "pdf_text" in rec or not os.path.exists(f): continue
    try:
        doc = pymupdf.open(f); rec["pages"] = doc.page_count; t = ""
        for i in range(min(8, doc.page_count)):
            t += doc[i].get_text() + "\n"
            if len(t) > 3000: break
        rec["pdf_text"] = re.sub(r"\s*\n\s*", "\n", t)[:2600]
        pix = doc[0].get_pixmap(dpi=72)
        if pix.width < 300: pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(600 / max(pix.width, 1), 600 / max(pix.width, 1)))
        im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"); im.thumbnail((600, 840))
        if im.convert("L").getextrema()[1] - im.convert("L").getextrema()[0] > 40:
            im.save(os.path.join(COV, cid + ".webp"), "WEBP", quality=78); rec["cover"] = cid + ".webp"
        n += 1
    except Exception as e:
        rec["pdf_text"] = ""; rec["error"] = str(e)[:100]
json.dump(src, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
print("PDF обработано", n)
