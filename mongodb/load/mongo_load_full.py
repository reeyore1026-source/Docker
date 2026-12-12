# 1팀 지금가도돼 데이터 전체를 MongoDB seoul 에 넣는다 (Kafka 덤프 -> 몽고).
# 컬렉션이 비어 있거나 샘플 수준(places<=121, history<=1000)일 때만 비우고 다시 넣는다.
import json, sys, tarfile, time
from datetime import datetime
sys.path.insert(0, "/app/team-api")
import config
from pymongo import MongoClient

db = MongoClient(config.MONGO_URI)["seoul"]
COLS = ("places", "live", "history", "events", "articles", "attractions")
assert db.places.count_documents({}) <= 121 and db.history.count_documents({}) <= 1000, "샘플 수준이 아니라 중단"
for c in COLS:
    db[c].delete_many({})

store, live, seen, batch, nh = {}, {}, set(), [], 0
want = {"city.places", "city.events", "city.articles", "city.attractions", "city.semi"}
t0 = time.time()

def when(raw):
    d = json.loads(raw); d["ts"] = datetime.fromisoformat(d["ts"]); return d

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
            if name != "city.semi":
                store.setdefault(name[5:], {})[key] = json.loads(p[2])
                continue
            code, ts = key.split("_")
            if code not in live or ts > live[code][0]:
                live[code] = (ts, p[2])
            if key in seen:
                continue
            seen.add(key)
            batch.append(when(p[2]))
            if len(batch) >= 2000:
                db.history.insert_many(batch, ordered=False); nh += len(batch); batch = []
                if nh % 40000 == 0:
                    print("history", nh, round(time.time() - t0), "s", flush=True)
if batch:
    db.history.insert_many(batch, ordered=False)

places = list(store["places"].values())
for p in places:
    p["location"] = {"type": "Point", "coordinates": [p["lng"], p["lat"]]}
db.places.insert_many(places)
db.live.insert_many([when(v) for _, v in live.values()])
db.events.insert_many(list(store["events"].values()))
db.articles.insert_many(list(store["articles"].values()))
db.attractions.insert_many([v for k, v in store["attractions"].items() if not k.startswith("test")])
print({c: db[c].count_documents({}) for c in COLS}, round(time.time() - t0), "s")
