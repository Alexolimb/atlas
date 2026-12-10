"""Раскладывает скачанное из _исходники в понятное дерево «Атласа» (перемещением, без копий) и красиво называет.
  F:/DND/Атлас Приключений/Приключения/Ваншоты/<Название>.pdf  или  …/<Название>/ (папка с картами и раздатками)
  …/Лор и миры/…   …/Инструменты/Мастеру/<раздел>/…   …/Официальные (только для ознакомления)/…
Пишет _служебное/placed.json {uid: относительный путь}. Запуск без --go — только показать план (ничего не трогает)."""
import json, os, re, sys, shutil, collections
sys.stdout.reconfigure(encoding="utf-8")
ROOT = "F:/DND/Атлас Приключений"
SRC = ROOT + "/_исходники"
SV = ROOT + "/_служебное"
GO = "--go" in sys.argv
units = json.load(open(SV + "/units.json", encoding="utf-8"))
cards = {c["id"]: c for c in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "data", "cards.json"), encoding="utf-8"))}
nmatch = json.load(open(SV + "/notion_match.json", encoding="utf-8"))
unit_card = {}
for nid, m in nmatch.items():
    if "unit" in m: unit_card[m["unit"]] = "n" + nid.replace("-", "")[-12:]
PLURAL = {"Ваншот": "Ваншоты", "Эпик-ваншот": "Ваншоты", "Мини": "Мини-приключения", "Мини-кампания": "Мини-кампании",
          "Эпик-мини-кампания": "Мини-кампании", "Кампания": "Кампании"}
OFFICIAL_DIR = "Официальные (только для ознакомления)"


def safe(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name).strip(" .")
    return re.sub(r"\s+", " ", name)[:110] or "Без названия"


def target_dir(u):
    sh = u["shelf"]
    if u["official"]:
        return f"{OFFICIAL_DIR}/{ {'adventure': 'Приключения', 'lore': 'Сеттинги'}.get(u['section'], 'Правила и прочее') }"
    if u["section"] == "adventure":
        if sh == "Конкурсные ваншоты":
            contest = u["note"].split("«", 1)[-1].rstrip("»") if "«" in u.get("note", "") else "Разные"
            return f"Приключения/Конкурсные ваншоты/{safe(contest)}"
        if sh in ("Лига Приключений", "Не переведено", "От Sneaky Dice"):
            return f"Приключения/{sh}"
        c = cards.get(unit_card.get(u["uid"], u["uid"]), {})
        return "Приключения/" + PLURAL.get(c.get("type", "Ваншот"), "Ваншоты")
    if u["section"] == "lore":
        return "Лор и миры/" + ("Другие настольные системы" if sh.startswith("Другие") else "От Sneaky Dice" if "Sneaky" in sh else "Сеттинги и миры")
    for pre, d in (("Мастеру: ", "Мастеру/"), ("Игроку: ", "Игроку/"), ("Карты: ", "Карты/"), ("Раздатки: ", "Раздатки и для печати/"), ("Правила: ", "Правила/")):
        if sh.startswith(pre): return "Инструменты/" + d + safe(sh[len(pre):])
    return "Инструменты/" + {"Карты к кампаниям": "Карты/К кампаниям", "От Sneaky Dice: таблицы и советы": "От Sneaky Dice", "Путеводители по архиву": "Путеводители по архиву"}.get(sh, safe(sh))


def src_path(key):
    return os.path.join(SRC, *key.split("/"))


downloaded = set(open(SV + "/downloaded.txt", encoding="utf-8").read().splitlines())
index_done = "DONE" in open(SV + "/yandex_index.log", encoding="utf-8", errors="ignore").read()
placed_p = SV + "/placed.json"
placed = json.load(open(placed_p, encoding="utf-8")) if os.path.exists(placed_p) else {}
taken = set(v.lower() for v in placed.values())
plan = []
for u in units:
    if u["uid"] in placed or not u["src"]: continue
    s = src_path(u["key"])
    if not os.path.exists(s): continue
    # переносим только книгу, скачанную целиком; папку — только когда опись закончена (иначе в ней могут появиться новые файлы)
    if any(p not in downloaded for p in u["src"]): continue
    if os.path.isdir(s) and not index_done: continue
    title =safe(cards.get(unit_card.get(u["uid"], ""), {}).get("title") or u["title"])
    ext = "" if os.path.isdir(s) else os.path.splitext(s)[1].lower()
    rel = f"{target_dir(u)}/{title}{ext}"
    k = 2
    while rel.lower() in taken:
        rel = f"{target_dir(u)}/{title} ({k}){ext}"; k += 1
    taken.add(rel.lower())
    plan.append((u, s, rel))

print("к перемещению", len(plan))
for d, n in collections.Counter(r.rsplit("/", 1)[0] for _, _, r in plan).most_common(60): print(f"{n:5}  {d}")
if not GO:
    for _, s, r in plan[:15]: print("  ", s[len(SRC) + 1:], "->", r)
    sys.exit(0)
moved = 0
for u, s, rel in plan:
    dst = os.path.join(ROOT, *rel.split("/"))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst): continue
    if u["shelf"] == "Токены" and os.path.isdir(s):
        # токены автора: папка, внутри каждый пак — отдельный zip (картинки уже сжаты — пишем без сжатия);
        # исходные картинки остаются в _исходники
        import zipfile
        os.makedirs(dst, exist_ok=True)
        for name in sorted(os.listdir(s)):
            sp = os.path.join(s, name)
            if os.path.isdir(sp):
                zp = os.path.join(dst, safe(name) + ".zip")
                if os.path.exists(zp): continue
                with zipfile.ZipFile(zp + ".tmp", "w", zipfile.ZIP_STORED) as z:
                    for r, _, fs in os.walk(sp):
                        for f in fs:
                            if not f.endswith(".part"):
                                z.write(os.path.join(r, f), os.path.relpath(os.path.join(r, f), sp))
                os.replace(zp + ".tmp", zp)
            else:
                shutil.copy2(sp, os.path.join(dst, name))
    else:
        shutil.move(s, dst)
    placed[u["uid"]] = rel; moved += 1
    if moved % 100 == 0: json.dump(placed, open(placed_p, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
json.dump(placed, open(placed_p, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("перемещено", moved)
