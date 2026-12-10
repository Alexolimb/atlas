"""Полная опись публичного Яндекс-архива автора: путь, размер, md5, тип -> jsonl (дописывается, можно перезапускать)."""
import json, urllib.request, urllib.parse, sys, time, os
KEY = "https://disk.yandex.ru/d/XtnNwBU-LFmOtg"
OUT = sys.argv[1]
done_dirs = set()
if os.path.exists(OUT + ".dirs"):
    done_dirs = set(open(OUT + ".dirs", encoding="utf-8").read().splitlines())
fo = open(OUT, "a", encoding="utf-8"); fd = open(OUT + ".dirs", "a", encoding="utf-8")
def get(url):
    for a in range(8):
        try:
            return json.load(urllib.request.urlopen(url, timeout=90))
        except Exception as e:
            time.sleep(3 * (a + 1))
    print("FAIL", url[-120:], flush=True); return None
def ls(path):
    if path in done_dirs:
        # всё равно надо обойти подпапки: перечитаем список, но файлы не пишем
        pass
    off = 0; subdirs = []
    while True:
        j = get("https://cloud-api.yandex.net/v1/disk/public/resources?limit=1000&offset=%d&fields=_embedded.items.name,_embedded.items.path,_embedded.items.type,_embedded.items.size,_embedded.items.md5,_embedded.items.mime_type&public_key=%s&path=%s" % (off, urllib.parse.quote(KEY, safe=""), urllib.parse.quote(path)))
        if j is None: return
        items = j.get("_embedded", {}).get("items", [])
        for it in items:
            if it["type"] == "dir": subdirs.append(it["path"])
            elif path not in done_dirs:
                fo.write(json.dumps({"path": it["path"], "size": it.get("size", 0), "md5": it.get("md5"), "mime": it.get("mime_type")}, ensure_ascii=False) + "\n")
        if len(items) < 1000: break
        off += 1000
    if path not in done_dirs:
        fo.flush(); fd.write(path + "\n"); fd.flush(); done_dirs.add(path)
    for s in subdirs: ls(s)
ls("/")
print("DONE", flush=True)
