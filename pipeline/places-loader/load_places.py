"""places_geo.csv 를 city.places 토픽에 넣는다 (키: area_cd, 값: JSON). 한 번만 실행하면 된다.

CSV 열: area_cd, area_nm, category, lng, lat   (refiner 의 parse_place_row 가 읽는 열)
"""
import csv
import json
import os
import sys

from confluent_kafka import Producer

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")
TOPIC = os.environ.get("TOPIC_PLACES", "city.places")
CSV_PATH = os.environ.get("PLACES_CSV", "/data/places_geo.csv")

if not os.path.exists(CSV_PATH):
    sys.exit("파일이 없음: %s (places_geo.csv 를 컨테이너에 연결하세요)" % CSV_PATH)

p = Producer({"bootstrap.servers": BOOTSTRAP, "acks": "all"})
n = 0
with open(CSV_PATH, encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        cd = (row.get("area_cd") or "").strip()
        if not cd:
            continue
        doc = {k: (row.get(k) or "").strip() for k in ("area_cd", "area_nm", "category")}
        doc["area_cd"] = cd
        for k in ("lng", "lat"):
            v = (row.get(k) or "").strip()
            doc[k] = float(v) if v else None
        p.produce(TOPIC, key=cd.encode("utf-8"),
                  value=json.dumps(doc, ensure_ascii=False).encode("utf-8"))
        n += 1
p.flush(30)
print("city.places 에 %d곳 전송 완료" % n)
