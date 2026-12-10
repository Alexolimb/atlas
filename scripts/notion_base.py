"""Выгрузка публичной базы приключений (netris.notion.site) в notion_base.json."""
import json, sys, urllib.request
OUT = sys.argv[1]
HOST = "https://netris.notion.site/api/v3/"
COLL = "14c2b7cd-043d-818e-a659-000b958fbd09"
VIEW = "17d2b7cd-043d-8045-aa0c-000c620f74c1"
PAGE = "14d2b7cd-043d-80ef-b6d0-fd304bbd11b6"


def post(ep, payload):
    req = urllib.request.Request(HOST + ep, data=json.dumps(payload).encode(), headers={"content-type": "application/json", "User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=120))


def val(rec):
    v = rec.get("value", {})
    return v.get("value", v)


chunk = post("loadCachedPageChunkV2", {"page": {"id": PAGE}, "limit": 50, "cursor": {"stack": []}, "verticalColumns": False})
space = val(next(iter(chunk["recordMap"]["block"].values()))).get("space_id")
coll = val(chunk["recordMap"]["collection"][COLL])
schema = coll["schema"]
res = post("queryCollection", {
    "collection": {"id": COLL, "spaceId": space}, "collectionView": {"id": VIEW, "spaceId": space},
    "loader": {"type": "reducer", "reducers": {"collection_group_results": {"type": "results", "limit": 5000}},
               "searchQuery": "", "userTimeZone": "Europe/Madrid"}})
ids = res["result"]["reducerResults"]["collection_group_results"]["blockIds"]
blocks = res["recordMap"]["block"]


def text(prop):
    if not prop: return ""
    out = []
    for seg in prop:
        t = seg[0]
        if t == "‣" and len(seg) > 1:  # ссылка/дата/упоминание
            for ann in seg[1]:
                if ann[0] == "a": out.append(ann[1])
        else:
            out.append(t)
    return "".join(out)


def links(prop):
    res = []
    for seg in prop or []:
        if len(seg) > 1:
            for ann in seg[1]:
                if ann[0] == "a": res.append(ann[1])
    return res


rows = []
for bid in ids:
    b = val(blocks.get(bid, {}))
    p = b.get("properties", {})
    row = {"id": bid, "notion_url": "https://netris.notion.site/" + bid.replace("-", "")}
    for key, sch in schema.items():
        name = sch["name"]
        if key in p:
            row[name] = text(p[key])
            l = links(p[key])
            if l: row[name + "__links"] = l
    cover = b.get("format", {}).get("page_cover")
    if cover: row["__cover"] = cover
    rows.append(row)
json.dump({"space": space, "schema": {k: v["name"] for k, v in schema.items()}, "rows": rows}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("rows", len(rows))
