# 프론트 확인용: 실데이터 일부만 MongoDB seoul 에 넣는다. 컬렉션이 비어 있을 때만 실행된다.
import json, sys, tarfile
from datetime import datetime, timedelta, timezone
sys.path.insert(0, "/app/team-api")
import config
from pymongo import MongoClient

HIST = {"POI001", "POI008", "POI067"}
today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
db = MongoClient(config.MONGO_URI)["seoul"]
COLS = ("places", "live", "history", "events", "articles", "attractions")
for c in COLS:
    assert db[c].count_documents({}) == 0, c + " 에 이미 데이터가 있음"

store, live, hist = {}, {}, []
want = {"city.places", "city.events", "city.articles", "city.attractions", "city.semi"}
with tarfile.open("/data.gz", "r|gz") as t:
    for m in t:
        name = m.name.split("/")[-1][:-4]
        if not m.isfile() or name not in want:
            continue
        for line in t.extractfile(m):
            p = line.rstrip(b"\n").split(b"\t", 2)
            if len(p) != 3 or not p[2].startswith(b"{"):
                continue
            key = p[1].decode()
            if name == "city.semi":
                code, ts = key.split("_")
                if code not in live or ts > live[code][0]:
                    live[code] = (ts, p[2])
                if code in HIST and ts >= "20261130":  # 마지막 날만
                    hist.append(p[2])
            else:
                store.setdefault(name[5:], {})[key] = json.loads(p[2])

def when(raw):
    d = json.loads(raw); d["ts"] = datetime.fromisoformat(d["ts"]); return d

places = list(store["places"].values())
for p in places:
    p["location"] = {"type": "Point", "coordinates": [p["lng"], p["lat"]]}
events = sorted((e for e in store["events"].values() if str(e.get("end_date")) >= today),
                key=lambda e: e.get("start_date") or "")[:20]
arts = sorted(store["articles"].values(), key=lambda a: str(a.get("published")), reverse=True)
about = [a for a in arts if HIST & {m.get("area_cd") for m in a.get("mentioned_places") or []}][:20]
arts = about + [a for a in arts if a not in about][:30 - len(about)]
attrs = [v for k, v in store["attractions"].items() if not k.startswith("test") and v.get("image_url")][:30]

db.places.insert_many(places)
db.live.insert_many([when(v) for _, v in live.values()])
db.history.insert_many([when(v) for v in hist])
db.events.insert_many(events)
db.articles.insert_many(arts)
db.attractions.insert_many(attrs)
print({c: db[c].count_documents({}) for c in COLS})
