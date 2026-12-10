"""Описания и метки для карточек через бесплатный Groq.
Вход: _служебное/jobs.json — [{id, kind: adventure|lore|tool, title, meta, text}].
Выход: _служебное/enrich.json — {id: {summary, biome, difficulty, interest, tags}} (дописывается, можно перезапускать).
Модели перебираются по кругу; дневной лимит одной — переходим к следующей; все кончились — выходим (продолжить завтра)."""
import json, os, sys, time, re, urllib.request, urllib.error
sys.stdout.reconfigure(encoding="utf-8")
SV = "F:/DND/Атлас Приключений/_служебное"
KEY = [l.split("=", 1)[1].strip() for l in open("C:/Users/ADMiN_Lenovo/Desktop/Brain/Claud/polaris_secrets.txt", encoding="utf-8") if l.startswith("GROQ_API_KEY=")][0]
MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
BIOMES = ["Город", "Деревня", "Лес", "Горы", "Пустыня", "Болота", "Море и острова", "Корабль", "Под водой", "Подземелье", "Пещеры",
          "Замок или поместье", "Храм", "Руины", "Таверна", "Дорога и путешествие", "Зима и снега", "Другой план", "Джунгли"]
TAGS = ["Хоррор", "Детектив", "Юмор", "Сражения", "Исследование", "Интриги", "Ограбление", "Сказка", "Для новичков", "Для детей",
        "Головоломки", "Песочница", "Социальное", "Выживание", "Мистика", "Драконы", "Нежить", "Фейри", "Пираты", "Праздник"]
SYS = f"""Ты библиотекарь настольных ролевых игр (D&D 5e). По тексту материала заполни карточку каталога. Каждый блок ### — отдельный, не связанный с другими материал: описывай только его, не переноси сведения между блоками. Пиши по-русски, просто, для человека, который может не знать D&D.
Верни строго JSON: {{"items":[{{"id":"...","summary":"...","biome":[...],"difficulty":1,"interest":3,"tags":[...]}}]}}.
summary — 2–3 коротких предложения: о чём это и чем цепляет; для приключения — завязка без раскрытия развязки; для инструмента/лора — что внутри и зачем мастеру. Без воды, без слов «данный», «этот материал». Не выдумывай: опирайся только на текст. Если текста почти нет — summary пустая строка.
biome — 0–3 значения строго из списка: {", ".join(BIOMES)}. Только для приключений.
difficulty — насколько сложно ВЕСТИ мастеру: 1 справится новичок, 2 нужен небольшой опыт, 3 для опытного. Для инструментов 0.
interest — насколько захватывающе по описанию, 1–5 (3 — крепкое среднее, 5 — редкая находка). Для инструментов 0.
tags — 0–4 значения строго из списка: {", ".join(TAGS)}."""


def call(model, items):
    user = "\n\n".join(f"### id={it['id']} | тип: {it['kind']} | {it['title']}\n{it.get('meta','')}\nТекст:\n{it['text']}" for it in items)
    body = {"model": model, "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": user}],
            "temperature": 0.3, "max_tokens": 2500, "response_format": {"type": "json_object"}}
    if "gpt-oss" in model: body["reasoning_effort"] = "low"
    if "qwen" in model: body["reasoning_effort"] = "none"
    req = urllib.request.Request("https://api.groq.com/openai/v1/chat/completions", json.dumps(body).encode(),
                                 {"Authorization": "Bearer " + KEY, "Content-Type": "application/json", "User-Agent": "atlas-priklyucheniy"})
    r = json.load(urllib.request.urlopen(req, timeout=120))
    txt = r["choices"][0]["message"]["content"]
    return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])["items"]


def clean(o):
    out = {}
    s = (o.get("summary") or "").strip()
    if len(s) > 40: out["summary"] = s
    b = [x for x in (o.get("biome") or []) if x in BIOMES][:3]
    if b: out["biome"] = b
    t = [x for x in (o.get("tags") or []) if x in TAGS][:4]
    if t: out["tags"] = t
    for k in ("difficulty", "interest"):
        try:
            v = int(o.get(k) or 0)
            if (k == "difficulty" and 1 <= v <= 3) or (k == "interest" and 1 <= v <= 5): out[k] = v
        except (TypeError, ValueError):
            pass
    return out


jobs = json.load(open(os.path.join(SV, "jobs.json"), encoding="utf-8"))
ep = os.path.join(SV, "enrich.json")
done = json.load(open(ep, encoding="utf-8")) if os.path.exists(ep) else {}
todo = [j for j in jobs if j["id"] not in done and len(j.get("text", "")) >= 80]
if os.environ.get("ATLAS_LIMIT"): todo = todo[:int(os.environ["ATLAS_LIMIT"])]
print("todo", len(todo), "done", len(done), flush=True)
dead = set()
mi = 0
i = 0
BATCH = 3
while i < len(todo):
    alive = [m for m in MODELS if m not in dead]
    if not alive: print("ВСЕ МОДЕЛИ ИСЧЕРПАЛИ ДНЕВНОЙ ЛИМИТ — продолжить завтра", flush=True); break
    model = alive[mi % len(alive)]; mi += 1
    batch = todo[i:i + BATCH]
    try:
        res = call(model, batch)
        got = 0
        ids = [b["id"] for b in batch]
        for k, o in enumerate(res):
            oid = re.sub(r"^id\s*=\s*", "", str(o.get("id", ""))).strip()
            if oid not in ids and len(res) == len(batch): oid = ids[k]
            if oid in ids:
                done[oid] = clean(o); got += 1
        for b in batch:  # без ответа — пометим пустым, чтобы не крутиться вечно
            done.setdefault(b["id"], {})
        json.dump(done, open(ep + ".tmp", "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(ep + ".tmp", ep)
        i += BATCH
        print(time.strftime("%H:%M:%S"), model.split("/")[-1], f"{i}/{len(todo)}", "ok", got, flush=True)
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "ignore")[:300]
        if e.code == 429:
            if "per day" in msg or "TPD" in msg or "RPD" in msg:
                dead.add(model); print("дневной лимит:", model, flush=True)
            else:
                wait = re.search(r"try again in ([\d.]+)(m?s)", msg)
                sec = float(wait.group(1)) / (1000 if wait and wait.group(2) == "ms" else 1) if wait else 20
                time.sleep(min(sec + 1, 90))
        elif e.code in (400, 413):
            print("плохой ответ", model, e.code, msg[:150], flush=True)
            if BATCH > 1 and len(batch) > 1:
                todo[i:i + BATCH] = batch  # повтор поштучно
                for b in batch:
                    try:
                        for o in call(model, [b]): done[b["id"]] = clean(o)
                    except Exception:
                        done[b["id"]] = {}
                i += BATCH
            else:
                for b in batch: done[b["id"]] = {}
                i += BATCH
        else:
            print("HTTP", e.code, msg[:150], flush=True); time.sleep(10)
    except Exception as e:
        print("ошибка", model, str(e)[:150], flush=True); time.sleep(5)
print("ГОТОВО", len(done), flush=True)
