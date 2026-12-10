"""Выгрузка Атласа на Google Диск и сбор ссылок для сайта.
  python drive_sync.py upload  — rclone copy дерева (без _исходники, _служебное и официальных книг) в «DND Атлас»
  python drive_sync.py links   — открыть корневую папку «по ссылке», собрать ID всех файлов/папок -> _служебное/drive_links.json
Файлы внутри общей папки доступны по ссылке автоматически (наследуют доступ папки)."""
import json, os, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
RCLONE = "C:/Users/ADMiN_Lenovo/AppData/Local/Microsoft/WinGet/Links/rclone.exe"
CONF = "F:/info/rclone-atlas.conf"
ROOT = "F:/DND/Атлас Приключений"
SV = ROOT + "/_служебное"
REMOTE = "atlasdrive:DND Атлас"
BASE = [RCLONE, "--config", CONF]


ORDER = ["Приключения", "Лор и миры", "Инструменты/От Sneaky Dice", "Инструменты/Мастеру", "Инструменты/Игроку",
         "Инструменты/Правила", "Инструменты/Раздатки и для печати", "Инструменты/Путеводители по архиву", "Инструменты/Карты", "Инструменты/Токены"]


def upload(parts=None):
    """Выгрузка по частям в порядке важности: сначала приключения, карты и токены — в конце."""
    for part in (parts or ORDER):
        src = ROOT + "/" + part
        if not os.path.exists(src): continue
        print("→", part, flush=True)
        cmd = BASE + ["copy", src, REMOTE + "/" + part, "--exclude", "*.part", "--exclude", "*.tmp",
                      "--transfers", "8", "--checkers", "16", "--drive-chunk-size", "64M", "--fast-list",
                      "--stats", "120s", "--stats-one-line", "--stats-log-level", "NOTICE",
                      "--log-file", SV + "/upload.log", "--log-level", "NOTICE"]
        r = subprocess.run(cmd)
        print("  rclone exit", r.returncode, flush=True)


def links():
    r = subprocess.run(BASE + ["link", REMOTE], capture_output=True, text=True, encoding="utf-8")
    root_url = r.stdout.strip()
    print("корневая папка:", root_url or r.stderr[-300:])
    r = subprocess.run(BASE + ["lsjson", "-R", "--fast-list", "--no-modtime", "--no-mimetype", REMOTE], capture_output=True, text=True, encoding="utf-8")
    items = {it["Path"]: it for it in json.loads(r.stdout)}
    placed = json.load(open(SV + "/placed.json", encoding="utf-8"))
    out, miss = {}, 0
    for uid, rel in placed.items():
        it = items.get(rel)
        if not it: miss += 1; continue
        url = f"https://drive.google.com/drive/folders/{it['ID']}" if it["IsDir"] else f"https://drive.google.com/file/d/{it['ID']}/view"
        out[uid] = {"url": url, "kind": "folder" if it["IsDir"] else "file"}
    out["_root"] = {"url": root_url}
    json.dump(out, open(SV + "/drive_links.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print("ссылок", len(out) - 1, "не найдено на Диске", miss)


if sys.argv[1] == "upload": upload(sys.argv[2:] or None)
else: links()
