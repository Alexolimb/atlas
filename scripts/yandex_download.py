"""Качает файлы по описи yandex_index.jsonl в зеркальную структуру. Докачка, проверка md5,
опасные типы файлов не скачиваются (пишутся в skipped.txt). Работает, пока опись не закончится."""
import json, os, sys, time, hashlib, urllib.request, urllib.parse, threading, queue
KEY = "https://disk.yandex.ru/d/XtnNwBU-LFmOtg"
INDEX, ROOT, LOGDIR = sys.argv[1], sys.argv[2], sys.argv[3]
BAD = {".exe", ".bat", ".cmd", ".com", ".scr", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".msi", ".lnk", ".jar",
       ".dll", ".hta", ".wsf", ".reg", ".pif", ".cpl", ".apk", ".sh", ".py", ".html", ".htm", ".svg", ".iso", ".img"}
done = set()
donef = os.path.join(LOGDIR, "downloaded.txt")
if os.path.exists(donef):
    done = set(open(donef, encoding="utf-8").read().splitlines())
lock = threading.Lock()
q = queue.Queue()


def log(name, line):
    with lock:
        with open(os.path.join(LOGDIR, name), "a", encoding="utf-8") as f:
            f.write(line + "\n")


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def worker():
    while True:
        it = q.get()
        path = it["path"]
        try:
            ext = os.path.splitext(path)[1].lower()
            if ext in BAD:
                log("skipped.txt", f"{ext}\t{path}"); continue
            rel = path.split(":", 1)[-1].lstrip("/")
            dst = os.path.join(ROOT, *rel.split("/"))
            if os.path.exists(dst) and os.path.getsize(dst) == it["size"]:
                log("downloaded.txt", path); continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            ok = False
            for a in range(6):
                try:
                    api = "https://cloud-api.yandex.net/v1/disk/public/resources/download?public_key=%s&path=%s" % (urllib.parse.quote(KEY, safe=""), urllib.parse.quote(rel if rel.startswith("/") else "/" + rel))
                    href = json.load(urllib.request.urlopen(api, timeout=60))["href"]
                    tmp = dst + ".part"
                    with urllib.request.urlopen(urllib.request.Request(href, headers={"User-Agent": "Mozilla/5.0"}), timeout=300) as r, open(tmp, "wb") as f:
                        while True:
                            b = r.read(1 << 20)
                            if not b: break
                            f.write(b)
                    if it.get("md5") and md5(tmp) != it["md5"]:
                        raise IOError("md5 mismatch")
                    os.replace(tmp, dst); ok = True; break
                except Exception as e:
                    err = str(e)[:120]; time.sleep(5 * (a + 1))
            if ok: log("downloaded.txt", path)
            else: log("failed.txt", f"{path}\t{err}")
        finally:
            q.task_done()


for _ in range(int(os.environ.get("ATLAS_THREADS","8"))):
    threading.Thread(target=worker, daemon=True).start()
seen = set()
idle = 0
while True:
    new = 0
    with open(INDEX, encoding="utf-8") as f:
        for line in f:
            it = json.loads(line)
            if it["path"] in seen or it["path"] in done: continue
            seen.add(it["path"]); q.put(it); new += 1
    finished = os.path.exists(INDEX.replace(".jsonl", ".log")) and "DONE" in open(INDEX.replace(".jsonl", ".log"), encoding="utf-8", errors="ignore").read()
    q.join()
    print(time.strftime("%H:%M"), "queued", new, "total seen", len(seen), flush=True)
    if finished and new == 0: break
    if new == 0: time.sleep(30)
print("ALL DONE", flush=True)
