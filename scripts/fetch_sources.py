"""Для карточек без файла на Диске: идём по ссылке-источнику.
- прямой файл (PDF/ZIP на сайте, Google Диск, Яндекс Диск) — скачиваем в _сайты\ и раскладываем в дерево Атласа;
- страница (dungeonsanddragons.ru, aternia, dfsguild, longstoryshort, boosty, t.me) — берём текст для описания и ищем на ней ссылку на PDF.
Официальные книги Wizards не скачиваются (только ссылка). VK без входа ничего не отдаёт — пропуск.
Выход: _служебное/sources.json {card_id: {text, file, file_url, error}}; файлы кладутся в дерево, путь — в placed.json под id карточки.
Запуск: python -P -X utf8 scripts/fetch_sources.py"""
import json, os, re, sys, html, time, urllib.request, urllib.parse, hashlib, concurrent.futures as cf, shutil
sys.stdout.reconfigure(encoding="utf-8")
ROOT = "F:/DND/Атлас Приключений"
SV = ROOT + "/_служебное"
RAW = ROOT + "/_исходники/_сайты"
os.makedirs(RAW, exist_ok=True)
SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site")
cards = json.load(open(os.path.join(SITE, "data", "cards.json"), encoding="utf-8"))
sp = SV + "/sources.json"
src = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36", "Accept-Language": "ru,en;q=0.8"}
OK_EXT = (".pdf", ".zip", ".rar", ".7z", ".docx", ".doc", ".jpg", ".png", ".webp")
PLURAL = {"Ваншот": "Ваншоты", "Эпик-ваншот": "Ваншоты", "Мини": "Мини-приключения", "Мини-кампания": "Мини-кампании",
          "Эпик-мини-кампания": "Мини-кампании", "Кампания": "Кампании"}


def get(url, timeout=40):
    url = urllib.parse.quote(url, safe=":/?&=%#+@,;~!$'()*[]")  # кириллица в адресе
    req = urllib.request.Request(url, headers=UA)
    r = urllib.request.urlopen(req, timeout=timeout)
    return r, r.headers.get("Content-Type", "")


def page_text(body):
    s = body.decode("utf-8", "ignore")
    s = re.sub(r"(?is)<(script|style|nav|header|footer|noscript)[^>]*>.*?</\1>", " ", s)
    m = re.search(r'(?is)<meta[^>]+(?:og:description|name="description")[^>]+content="([^"]{40,})"', body.decode("utf-8", "ignore"))
    meta = html.unescape(m.group(1)) if m else ""
    t = html.unescape(re.sub(r"(?s)<[^>]+>", "\n", s))
    lines = [l.strip() for l in t.split("\n") if len(l.strip()) > 40]
    return (meta + "\n" + "\n".join(lines))[:3000].strip()


def file_links(body, base):
    s = body.decode("utf-8", "ignore")
    out = []
    for h in re.findall(r'href="([^"]+)"', s):
        h = html.unescape(h)
        u = urllib.parse.urljoin(base, h)
        if re.search(r"\.(pdf|zip|rar|7z)(\?|$)", u, re.I) or "drive.google.com/file" in u or "disk.yandex" in u or "docs.google.com/uc" in u:
            out.append(u)
    return list(dict.fromkeys(out))


def direct(url):
    """Превратить ссылку на облако в прямую ссылку скачивания (или None)."""
    m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?.*id=)([\w-]{20,})", url)
    if m: return f"https://drive.usercontent.google.com/download?id={m.group(1)}&export=download&confirm=t"
    if "disk.yandex" in url or "yadi.sk" in url:
        api = "https://cloud-api.yandex.net/v1/disk/public/resources/download?public_key=" + urllib.parse.quote(url, safe="")
        try: return json.load(urllib.request.urlopen(urllib.request.Request(api, headers=UA), timeout=30))["href"]
        except Exception: return None
    if re.search(r"\.(pdf|zip|rar|7z|docx?)(\?|$)", urllib.parse.unquote(url), re.I): return url
    return None


def download(url, cid):
    r, ct = get(url, 120)
    cd = r.headers.get("Content-Disposition", "")
    name = ""
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="?([^";]+)', cd)
    if m: name = urllib.parse.unquote(m.group(1))
    if not name: name = urllib.parse.unquote(urllib.parse.urlparse(url).path.rsplit("/", 1)[-1])
    ext = os.path.splitext(name)[1].lower()
    if ext not in OK_EXT:
        ext = ".pdf" if "pdf" in ct else ".zip" if "zip" in ct else ""
    if not ext or "text/html" in ct: raise IOError("не файл: " + ct[:40])
    dst = os.path.join(RAW, cid + ext)
    with open(dst + ".part", "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    if os.path.getsize(dst + ".part") < 5000: os.remove(dst + ".part"); raise IOError("слишком маленький файл")
    os.replace(dst + ".part", dst)
    return dst


def boosty_text(url):
    m = re.search(r"boosty\.to/([^/]+)/posts/([\w-]+)", url)
    if not m: return ""
    j = json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.boosty.to/v1/blog/{m.group(1)}/post/{m.group(2)}", headers=UA), timeout=30))
    parts = [j.get("title", "")]
    for b in j.get("data", []):
        if b.get("type") == "text" and b.get("content"):
            try: parts.append(json.loads(b["content"])[0])
            except Exception: pass
    return "\n".join(p for p in parts if p)[:3000]


def tme_text(url):
    m = re.search(r"t\.me/(?:s/)?([\w]+)/(\d+)", url)
    if not m: return ""
    r, _ = get(f"https://t.me/{m.group(1)}/{m.group(2)}?embed=1&mode=tme")
    s = r.read().decode("utf-8", "ignore")
    t = re.search(r'(?s)<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', s)
    return html.unescape(re.sub(r"<br\s*/?>", "\n", re.sub(r"(?s)<(?!br)[^>]+>", "", t.group(1)))) if t else ""


def work(c):
    cid, url = c["id"], c["source"]
    rec = {}
    try:
        if "vk.com" in url: return cid, {"error": "vk"}
        if "boosty.to" in url: rec["text"] = boosty_text(url)
        elif "t.me/" in url: rec["text"] = tme_text(url)
        d = None if c.get("official") else direct(url)
        if d:
            rec["file"] = download(d, cid); rec["file_url"] = url
        elif "boosty" not in url and "t.me/" not in url:
            r, ct = get(url)
            body = r.read(3_000_000)
            if "html" in ct:
                rec["text"] = page_text(body)
                if not c.get("official"):
                    for fl in file_links(body, url)[:3]:
                        dd = direct(fl)
                        if not dd: continue
                        try: rec["file"] = download(dd, cid); rec["file_url"] = fl; break
                        except Exception as e: rec["error"] = str(e)[:100]
    except Exception as e:
        rec["error"] = str(e)[:140]
    return cid, rec


todo = [c for c in cards if c.get("source") and not c.get("download") and c["id"] not in src and c.get("section") == "adventure"]
print("к обработке", len(todo), flush=True)
with cf.ThreadPoolExecutor(6) as ex:
    for i, (cid, rec) in enumerate(ex.map(work, todo), 1):
        src[cid] = rec
        if i % 20 == 0:
            json.dump(src, open(sp, "w", encoding="utf-8"), ensure_ascii=False); print(i, flush=True)
json.dump(src, open(sp, "w", encoding="utf-8"), ensure_ascii=False)

# разложить скачанные файлы в дерево Атласа
pp = SV + "/placed.json"
placed = json.load(open(pp, encoding="utf-8"))
taken = {v.lower() for v in placed.values()}
byid = {c["id"]: c for c in cards}
moved = 0
for cid, rec in src.items():
    f = rec.get("file")
    if not f or cid in placed or not os.path.exists(f): continue
    c = byid.get(cid, {})
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", c.get("title", cid)).strip(" .")[:110]
    folder = "Приключения/" + PLURAL.get(c.get("type"), "Ваншоты")
    ext = os.path.splitext(f)[1]
    rel = f"{folder}/{title}{ext}"; k = 2
    while rel.lower() in taken: rel = f"{folder}/{title} ({k}){ext}"; k += 1
    dst = os.path.join(ROOT, *rel.split("/"))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.move(f, dst); placed[cid] = rel; taken.add(rel.lower()); moved += 1
    rec["file"] = dst
json.dump(placed, open(pp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
json.dump(src, open(sp, "w", encoding="utf-8"), ensure_ascii=False)
from collections import Counter
print("файлов скачано и разложено", moved, "| с текстом", sum(1 for r in src.values() if len(r.get("text", "")) > 150),
      "| ошибки", Counter((r.get("error") or "")[:30] for r in src.values() if r.get("error")).most_common(6))
