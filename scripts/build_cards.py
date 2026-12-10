"""Собирает site/data/cards.json и _служебное/jobs.json (задания для ИИ) из всех источников:
  notion_base_covers.json — База приключений (1000 записей с обложками),
  units.json + notion_match.json — единицы Яндекс-архива и их пары в Notion (catalog.py),
  pdf_info.json — страницы, текст и обложки из PDF (pdf_text.py),
  posts.jsonl — посты канала Sneaky Dice (как источник описаний),
  enrich.json — описания и метки от ИИ (enrich.py),
  drive_links.json — ссылки на Google Диск {uid: {url, kind}} (drive_links.py)."""
import json, os, re, sys, collections, urllib.parse
sys.stdout.reconfigure(encoding="utf-8")
SV = "F:/DND/Атлас Приключений/_служебное"
SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")
POSTS = "F:/_CLAUDE_CODE/sneaky_dice/posts.jsonl"


def load(name, default):
    p = os.path.join(SV, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default


def rng(s):
    nums = [int(x) for x in re.findall(r"\d+", s or "")]
    nums = [x for x in nums if 0 < x <= 20]
    return [min(nums), max(nums)] if nums else None


def length_bucket(txt, typ):
    if typ.startswith("Кампания"): return "кампания"
    if "кампания" in typ.lower(): return "несколько встреч"
    t = (txt or "").lower()
    h = [int(x) for x in re.findall(r"\d+", t)]
    if "сесси" in t or "встреч" in t:
        return "один вечер" if (h and max(h) <= 1) else "несколько встреч"
    if h:
        m = max(h)
        return "до 2 часов" if m <= 2 else "один вечер" if m <= 6 else "несколько встреч"
    return ""


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^0-9a-zа-я]+", " ", (s or "").lower().replace("ё", "е"))).strip()


def human_size(b):
    return f"{b / 1e9:.1f} ГБ".replace(".", ",") if b >= 1e9 else f"{max(b / 1e6, 0.1):.1f} МБ".replace(".", ",") if b >= 1e5 else f"{b // 1000} КБ"


def cover_ok(name):
    return bool(name) and os.path.exists(os.path.join(SITE, "covers", name))


# ——— посты канала: абзацы, где упоминается название ———
posts = [json.loads(l) for l in open(POSTS, encoding="utf-8")] if os.path.exists(POSTS) else []
P = []
for p in posts:
    t = re.sub(r"#\S+", "", p.get("text") or "")
    t = re.sub(r"https?://\S+", "", t).strip()
    if len(t) > 60: P.append((norm(" ".join(p.get("files") or []) + " | " + t[:150]), t))  # ключ: имена файлов и начало поста


TITLES = {norm(r.get("Название")) for r in json.load(open(os.path.join(SV, "notion_base_covers.json"), encoding="utf-8")) if len(norm(r.get("Название"))) >= 6}


def post_text(title):
    """Текст поста о книге. В подборках (пост про несколько книг) — только абзацы с этим названием."""
    n = norm(title)
    if len(n) < 5: return ""
    out = []
    for nt, t in P:
        if n not in nt or len(n) < 8: continue
        paras = [x for x in re.split(r"\n\s*\n", t) if x.strip()]
        hits = [x for x in paras if n in norm(x)]
        out += hits if len(paras) > 2 and hits else [t]  # подборка: только абзац про эту книгу
        if sum(map(len, out)) > 1000: break
    return "\n".join(out)[:1200]


def job_text(pdf_text, title):
    """PDF надёжнее поста: если в нём хватает текста — берём только его."""
    return pdf_text[:1500] if len(pdf_text) >= 600 else (pdf_text[:900] + "\n" + post_text(title)).strip()[:1600]


OFFICIAL = re.compile(r"wizards|tsr|wotc|визард", re.I)
rows = load("notion_base_covers.json", [])
units = {u["uid"]: u for u in load("units.json", [])}
nmatch = load("notion_match.json", {})
pdf = load("pdf_info.json", {})
enrich = load("enrich.json", {})
drive = load("drive_links.json", {})
sources = load("sources.json", {})
cards, jobs = [], []


def attach_unit(c, u):
    info = pdf.get(u["uid"], {})
    if info.get("pages") and not c.get("pages"): c["pages"] = info["pages"]
    if not c.get("cover") and cover_ok(info.get("cover")): c["cover"] = "covers/" + info["cover"]
    c["size"] = human_size(u["size"]); c["files"] = len(u["src"])
    c["fileKind"] = "папку" if len(u["src"]) > 1 else (os.path.splitext(u["src"][0])[1].lstrip(".").upper() if u["src"] else "")
    d = drive.get(u["uid"])
    if d and not c.get("official"): c["download"] = d["url"]
    if u.get("note"): c["note"] = u["note"]
    # запасная ссылка: оригинал в публичном Яндекс-архиве автора (подпуть внутри общей папки)
    c["archive"] = "https://disk.yandex.ru/d/XtnNwBU-LFmOtg/" + urllib.parse.quote(u["key"])
    return info.get("text", "")


for r in rows:
    title = (r.get("Название") or "").strip()
    if not title: continue
    typ = (r.get("Тип") or "").split(",")[0].strip() or "Ваншот"
    authors = (r.get("Авторы") or "").strip()
    cid = "n" + r["id"].replace("-", "")[-12:]
    series = (r.get("Серия") or "").split("\n")[0].strip()
    c = {
        "id": cid, "title": title, "type": typ, "section": "adventure",
        "levels": rng(r.get("Уровень")), "players": rng(r.get("Состав")),
        "length": (r.get("Длительность") or "").strip(),
        "lengthBucket": length_bucket(r.get("Длительность"), typ),
        "setting": (r.get("Сеттинг") or "").strip(), "world": (r.get("Мир") or "").strip(),
        "genres": [g.strip() for g in re.split(r"[,;]", r.get("Жанры") or "") if g.strip()],
        "series": (r.get("Сюжет") or "").strip(), "collection": series,
        "authors": authors, "translators": (r.get("Переводчики") or "").strip(),
        "pages": int(r["Страниц"]) if (r.get("Страниц") or "").isdigit() else None,
        "official": bool(OFFICIAL.search(authors)),
        "cover": ("covers/" + r["__cover_file"]) if cover_ok(r.get("__cover_file")) else None,
        "source": (r.get("URL") or "").strip() or None, "notion": r["notion_url"],
        "unfinished": "не закончен" in (r.get("Статус") or ""),
        "critique": (r.get("Критика") or "").strip()[:300], "remark": (r.get("Заметки") or "").strip()[:200],
    }
    text = ""
    m = nmatch.get(r["id"], {})
    if m.get("unit") in units:
        u = units[m["unit"]]; text = attach_unit(c, u); c["official"] = c["official"] or u["official"]
    s = sources.get(cid, {})
    if not text:  # файла в архиве нет — берём то, что нашли по ссылке-источнику
        text = s.get("pdf_text") or s.get("text") or ""
        if s.get("pages") and not c.get("pages"): c["pages"] = s["pages"]
        if not c.get("cover") and cover_ok(s.get("cover")): c["cover"] = "covers/" + s["cover"]
    if not c.get("download") and cid in drive and not c.get("official"): c["download"] = drive[cid]["url"]; c["fileKind"] = "PDF"
    src_url = c.get("source") or ""
    if not c.get("download") and re.search(r"\.(pdf|zip|rar|7z)(\?|$)|drive\.google\.com/file|disk\.yandex|yadi\.sk|docs\.yandex", src_url, re.I):
        c["download"] = src_url; c["downloadExternal"] = True  # прямой файл на сайте-источнике
    c = {k: v for k, v in c.items() if v not in (None, "", [], False)}
    c.update(enrich.get(cid, {}))
    cards.append(c)
    meta = ", ".join(x for x in [f"уровни {c['levels']}" if c.get("levels") else "", f"мир {c.get('world')}" if c.get("world") else "", " / ".join(c.get("genres", []))] if x)
    jobs.append({"id": cid, "kind": "adventure", "title": title, "meta": meta, "text": job_text(text, title)})

used = {m["unit"] for m in nmatch.values() if "unit" in m}
for u in units.values():
    if u["uid"] in used or u["section"] == "maps" or not u["src"]: continue
    info = pdf.get(u["uid"], {})
    pages = info.get("pages")
    if u["section"] == "adventure":
        typ = "Ваншот" if (not pages or pages <= 45) else "Мини-кампания" if pages <= 130 else "Кампания"
    else:
        typ = u["shelf"]
    c = {"id": u["uid"], "title": u["title"], "type": typ, "section": u["section"], "official": u["official"] or None,
         "shelfFrom": u["shelf"], "lengthBucket": length_bucket("", typ) if u["section"] == "adventure" else None}
    text = attach_unit(c, u)
    if u["official"]: c["remark"] = "Официальный материал Wizards of the Coast — хранится только для ознакомления, на Диск не выкладывается."
    c = {k: v for k, v in c.items() if v not in (None, "", [], False)}
    c.update(enrich.get(u["uid"], {}))
    cards.append(c)
    jobs.append({"id": u["uid"], "kind": u["section"], "title": u["title"], "meta": f"раздел архива: {u['shelf']}",
                 "text": job_text(text, u["title"])})

# ручной список модулей Foundry
FD = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "foundry.json"), encoding="utf-8"))
for c in cards:
    t = c["title"].lower().replace("ё", "е")
    for m in FD["modules"]:
        if m["match"].replace("ё", "е") in t:
            c["foundry"] = m["foundry"]; c["foundryUrl"] = m["url"]; break
cards += FD["extra_cards"]

# у кого нет описания ни из текста, ни от ИИ — короткая справка из фактов базы (без выдумок)
TYPE_WORD = {"Ваншот": "Ваншот на один вечер", "Эпик-ваншот": "Большой ваншот", "Мини": "Мини-приключение на пару встреч",
             "Мини-кампания": "Мини-кампания на несколько встреч", "Эпик-мини-кампания": "Большая мини-кампания", "Кампания": "Кампания на много встреч"}
for c in cards:
    if c.get("summary"): continue
    if c["section"] == "adventure":
        bits = [TYPE_WORD.get(c["type"], c["type"])]
        who = []
        if c.get("players"): who.append(f"для {c['players'][0]}–{c['players'][1]} игроков" if c["players"][0] != c["players"][1] else f"для {c['players'][0]} игроков")
        if c.get("levels"): who.append(f"{c['levels'][0]}–{c['levels'][1]} уровня" if c["levels"][0] != c["levels"][1] else f"{c['levels'][0]} уровня")
        if who: bits[0] += " " + " ".join(who)
        s1 = bits[0] + (f" в мире {c['world']}" if c.get("world") else "") + "."
        s2 = []
        if c.get("genres"): s2.append("Жанр: " + ", ".join(c["genres"][:3]).lower() + ".")
        if c.get("length"): s2.append(f"Длится {c['length']}.")
        if c.get("collection"): s2.append(f"Из сборника «{c['collection']}».")
        if c.get("note"): s2.append(c["note"] + ".")
        c["summaryFacts"] = " ".join([s1] + s2)
    else:
        what = c.get("type", "").split(": ")[-1]
        n = c.get("files", 0)
        c["summaryFacts"] = f"Раздел «{what}» из архива Sneaky Dice" + (f": {n} файлов, {c['size']}." if n and n > 1 else f", {c['size']}." if c.get("size") else ".")

os.makedirs(os.path.join(SITE, "data"), exist_ok=True)
json.dump(cards, open(os.path.join(SITE, "data", "cards.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
json.dump(jobs, open(os.path.join(SV, "jobs.json"), "w", encoding="utf-8"), ensure_ascii=False)
import datetime
json.dump({"driveRoot": drive.get("_root", {}).get("url"), "updated": datetime.date.today().strftime("%d.%m.%Y")},
          open(os.path.join(SITE, "data", "meta.json"), "w", encoding="utf-8"), ensure_ascii=False)
cnt = collections.Counter(c["section"] for c in cards)
print("карточек", len(cards), dict(cnt), "| с обложкой", sum(1 for c in cards if c.get("cover")),
      "| с описанием", sum(1 for c in cards if c.get("summary")), "| с файлом", sum(1 for c in cards if c.get("files")),
      "| заданий ИИ с текстом", sum(1 for j in jobs if len(j["text"]) >= 80))
