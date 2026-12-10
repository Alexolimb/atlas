"""Раскладывает опись Яндекс-архива на «книги» (единицы каталога) и сопоставляет их с базой Notion.
Выход в _служебное:
  units.json        — все единицы: {uid, section, shelf, title, src: [пути в описи], main, note, official, maps_for}
  notion_match.json — {notion_id: uid}
Правила раскладки — по верхним папкам архива (см. RULES)."""
import json, os, re, sys, hashlib, collections
sys.stdout.reconfigure(encoding="utf-8")
SV = "F:/DND/Атлас Приключений/_служебное"
idx = [json.loads(l) for l in open(os.path.join(SV, "yandex_index.jsonl"), encoding="utf-8")]
notion = json.load(open(os.path.join(SV, "notion_base_covers.json"), encoding="utf-8"))
BAD = {".exe", ".bat", ".cmd", ".com", ".scr", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".msi", ".lnk", ".jar",
       ".dll", ".hta", ".wsf", ".reg", ".pif", ".cpl", ".apk", ".sh", ".py", ".html", ".htm", ".svg", ".iso", ".img"}


def parts(it):
    return it["path"].split(":", 1)[-1].strip("/").split("/")


def stem(name):
    s = re.sub(r"(\.(pdf|docx?|zip|rar|7z|jpe?g|png|webp|txt|mp3))+$", "", name, flags=re.I)
    return s.strip()


def nice(name):
    s = stem(name).replace("_", " ")
    s = re.sub(r"\s*[—–-]\s*LSS\b|\(LSS\)|\bLSS\b", "", s)
    s = re.sub(r"\s*[—–-]\s*\d+\s*(-?й)?\s*уровень", "", s, flags=re.I)
    s = re.sub(r"^\d+\s*место\.?\s*", "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" .—–-")
    return s[:1].upper() + s[1:] if s else name


def norm(s):
    s = (s or "").lower().replace("ё", "е")
    s = re.sub(r"\b[a-z]{2,5}\d+[-\w]*", " ", s)  # коды Лиги: DDAL09-01, SCDD3-EP
    s = re.sub(r"\b(lss|ваншот|добрый|приключение|перевод|rus|ru|v\d+(\.\d+)*)\b", " ", s)
    s = re.sub(r"[^0-9a-zа-я]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# (верхняя папка, вторая папка или None) -> (раздел, полка, глубина единицы)
def rule(p):
    top = p[0]
    sec2 = p[1] if len(p) > 1 else ""
    if len(p) == 1:
        return ("tool", "Путеводители по архиву", 1) if p[0].lower().endswith((".pdf", ".docx")) else None
    if top == "Приключения":
        if sec2 == "Конкурсные": return ("adventure", "Конкурсные ваншоты", 3)
        if sec2 == "Не переведено": return ("adventure", "Не переведено", 2)
        return ("adventure", "Разное" if "." in sec2 else sec2, 2 if "." not in sec2 else 1)
    if top == "Официальные штуки":
        if "." in sec2: return None
        sec = {"Приключения": "adventure", "Сеттинги": "lore"}.get(sec2, "tool")
        return (sec, "Официальное: " + sec2, 2)
    if top == "От Сники Команды":
        n = norm(sec2)
        if re.search(r"ваншот|медоварн|лиловый червь", n): return ("adventure", "От Sneaky Dice", 1)
        if re.search(r"hollow knight|телепузики|бестиарий", n): return ("lore", "От Sneaky Dice", 1)
        return ("tool", "От Sneaky Dice: таблицы и советы", 1)
    if top == "Мастеру":
        if sec2 == "Сеттинги": return ("lore", "Сеттинги и миры", 2)
        return ("tool", "Мастеру: " + sec2, 2)
    if top == "Игроку": return ("tool", "Игроку: " + sec2, 2)
    if top == "Правила и базовые материалы": return ("tool", "Правила: " + sec2, 2)
    if top == "Другие системы": return ("lore", "Другие настольные системы", 1)
    if top == "Карты":
        if sec2 == "К приключениям": return ("tool", "Карты к кампаниям", 3)
        if "." in sec2: return ("tool", "Карты", 1)
        return ("tool", "Карты: " + sec2, 2)
    if top == "Раздатки и для печати": return ("tool", "Раздатки: " + sec2, 2)
    if top == "Токены": return None if sec2.endswith(".txt") else ("tool", "Токены", 1)
    return ("tool", top, 1)


units = collections.OrderedDict()
for it in idx:
    p = parts(it)
    r = rule(p)
    if not r: continue
    sec, shelf, depth = r
    # единица = путь до глубины depth+1 (если файл лежит выше — он сам единица)
    key = p[:depth + 1] if len(p) > depth + 1 else p
    if len(key) > depth + 1: key = key[:depth + 1]
    uid_src = "/".join(key)
    u = units.get(uid_src)
    if not u:
        name = key[-1]
        note = ""
        if p[0] == "Приключения" and len(p) > 2 and p[1] == "Конкурсные":
            contest = re.sub(r"^Ко[нр][кр]?у?р?с\s*", "", p[2]).replace("_", "").strip()
            m = re.match(r"^(\d+)\s*место", key[-1], re.I)
            note = (f"{m.group(1)} место в конкурсе «{contest}»" if m else f"Участник конкурса «{contest}»")
        u = units[uid_src] = {"uid": "y" + hashlib.md5(uid_src.encode()).hexdigest()[:11], "key": uid_src, "section": sec, "shelf": shelf,
                              "title": nice(name), "src": [], "size": 0, "note": note, "official": p[0] == "Официальные штуки", "is_dir": len(p) > len(key)}
    if os.path.splitext(p[-1])[1].lower() in BAD: continue
    u["src"].append(it["path"]); u["size"] += it["size"]
    if len(p) > len(key): u["is_dir"] = True


def main_file(u):
    pdfs = [s for s in u["src"] if s.lower().endswith(".pdf")]
    if not pdfs: return None
    size = {it["path"]: it["size"] for it in idx}
    good = [s for s in pdfs if not re.search(r"раздат|карт[аы]|приложен|лист|токен|handout|map|сертификат|предыстор", s.rsplit("/", 1)[-1], re.I)] or pdfs
    return max(good, key=lambda s: size.get(s, 0))


for u in units.values():
    u["main"] = main_file(u)

# сопоставление с Notion по названию
nmap = {}
by_norm = collections.defaultdict(list)
for u in units.values():
    if u["section"] in ("adventure", "maps"):
        by_norm[norm(u["title"])].append(u)
        if u["main"]: by_norm[norm(nice(u["main"].rsplit("/", 1)[-1]))].append(u)
for r in notion:
    t = norm(r.get("Название"))
    if len(t) < 4: continue
    cand = by_norm.get(t)
    if not cand:
        cand = [u for k, us in by_norm.items() if len(t) >= 8 and (k.startswith(t + " ") or t.startswith(k + " ") and len(k) >= 8) for u in us]
    if not cand: continue
    adv = [u for u in cand if u["section"] == "adventure"]
    maps = [u for u in cand if u["section"] == "maps"]
    if adv: nmap.setdefault(r["id"], {})["unit"] = adv[0]["uid"]; adv[0]["notion"] = r["id"]
    if maps: nmap.setdefault(r["id"], {})["maps"] = maps[0]["uid"]; maps[0]["notion"] = r["id"]

# второй проход: нечёткое сравнение (опечатки, «Тролий мост» = «Троллиный мост», приставки «Глубоководье:»)
import difflib
free_u = [u for u in units.values() if u["section"] == "adventure" and "notion" not in u]
free_n = [r for r in notion if r.get("Название") and "unit" not in nmap.get(r["id"], {})]
for u in free_u:
    t = norm(u["title"])
    if len(t) < 6: continue
    best, score = None, 0
    for r in free_n:
        n = norm(r["Название"])
        if len(n) < 6: continue
        s = difflib.SequenceMatcher(None, t, n).ratio()
        short, long_ = sorted((t, n), key=len)
        if len(short) >= 12 and (long_.endswith(short) or long_.startswith(short)): s = max(s, 0.9)
        if s > score: best, score = r, s
    if best and score >= 0.86:
        nmap.setdefault(best["id"], {})["unit"] = u["uid"]; u["notion"] = best["id"]
        free_n.remove(best)

# карты к приключениям без пары в Notion — прицепить к единице приключения из архива с тем же названием
for u in units.values():
    if u["section"] == "maps" and "notion" not in u:
        twins = [x for x in by_norm.get(norm(u["title"]), []) if x["section"] == "adventure"]
        if twins: u["maps_for"] = twins[0]["uid"]

json.dump(list(units.values()), open(os.path.join(SV, "units.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(nmap, open(os.path.join(SV, "notion_match.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
c = collections.Counter((u["section"], u["shelf"]) for u in units.values())
for k, v in sorted(c.items()): print(v, k)
adv = [u for u in units.values() if u["section"] == "adventure"]
print("единиц", len(units), "приключений", len(adv), "из них совпало с Notion", sum(1 for u in adv if "notion" in u),
      "| записей Notion с файлом", sum(1 for v in nmap.values() if "unit" in v), "с картами", sum(1 for v in nmap.values() if "maps" in v))
