"""서울시 실시간 도시데이터를 121곳 불러 Kafka citydata.raw 로 보낸다 (5분마다 반복).

원본(1팀 Workbook) 대비 변경:
  - API 키, 브로커, CSV 경로를 환경변수로 받는다 (코드에 키를 적지 않는다)
  - kafka-python 대신 confluent-kafka 사용 (refiner 와 같은 라이브러리)
  - cron 대신 컨테이너 안에서 INTERVAL_SEC 간격으로 반복한다
"""
import asyncio
import csv
import json
import os
import signal
import time
from datetime import datetime

import aiohttp
from confluent_kafka import Producer

API_KEY = os.environ["SEOUL_API_KEY"]
BASE_URL = "http://openapi.seoul.go.kr:8088/{key}/json/citydata/1/5/{area_cd}"
PLACES_CSV = os.environ.get("PLACES_CSV", "/data/places_geo.csv")
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")
TOPIC = os.environ.get("TOPIC_RAW", "citydata.raw")
INTERVAL_SEC = int(os.environ.get("INTERVAL_SEC", "300"))

running = True


def stop(*_):
    global running
    running = False


def load_area_codes():
    codes = []
    with open(PLACES_CSV, mode="r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            code = (row.get("area_cd") or "").strip()
            if code:
                codes.append(code)
    return codes


def is_valid_citydata(raw_json):
    city = raw_json.get("CITYDATA")
    if not isinstance(city, dict):
        return False, ""
    area_cd = (city.get("AREA_CD") or "").strip()
    ppltn_list = city.get("LIVE_PPLTN_STTS") or []
    ppltn = ppltn_list[0] if isinstance(ppltn_list, list) and ppltn_list else {}
    ppltn_time = (ppltn.get("PPLTN_TIME") or "").strip() if isinstance(ppltn, dict) else ""
    if not area_cd or not ppltn_time:
        return False, ""
    return True, area_cd


async def fetch_one(session, sem, area_cd, collected_at):
    url = BASE_URL.format(key=API_KEY, area_cd=area_cd)
    async with sem:
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as res:
                if res.status == 200:
                    raw_json = await res.json(content_type=None)
                    ok, valid_cd = is_valid_citydata(raw_json)
                    if ok:
                        return valid_cd, {"collected_at": collected_at, "area_cd": valid_cd, "data": raw_json}
        except Exception as e:
            print("[호출 실패] %s: %s" % (area_cd, type(e).__name__), flush=True)
    return None


async def collect_once(producer):
    now = datetime.now()
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    collected_at = now.strftime("%Y-%m-%d %H:%M:00")
    area_codes = load_area_codes()
    sem = asyncio.Semaphore(10)
    async with aiohttp.ClientSession() as session:
        results = await asyncio.gather(*(fetch_one(session, sem, cd, collected_at) for cd in area_codes))
    items = [r for r in results if r is not None]
    if not items:
        print("[%s] 유효한 수집 데이터가 없어 발행을 건너뜁니다." % now_str, flush=True)
        return
    for area_cd, payload in items:
        producer.produce(TOPIC, key=area_cd.encode("utf-8"),
                         value=json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    producer.flush(30)
    print("[%s] %s 발행 완료: %d/%d건" % (now_str, TOPIC, len(items), len(area_codes)), flush=True)


def main():
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    producer = Producer({"bootstrap.servers": BOOTSTRAP, "compression.type": "lz4", "acks": "all"})
    while running:
        started = time.time()
        try:
            asyncio.run(collect_once(producer))
        except Exception as e:
            print("[수집 오류]", type(e).__name__, e, flush=True)
        wait = max(1, INTERVAL_SEC - (time.time() - started))
        for _ in range(int(wait)):
            if not running:
                break
            time.sleep(1)


if __name__ == "__main__":
    main()
