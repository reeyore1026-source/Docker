"""정제 컨슈머: citydata.raw / article.raw / attraction.raw 를 읽어 city.* 토픽으로 재발행한다.

실행:  /opt/consumer/venv/bin/python /opt/consumer/refiner.py
시험:  /opt/consumer/venv/bin/python /opt/consumer/refiner.py --dry-run 샘플.json [--places places_geo.csv]
"""
import csv
import json
import logging
import os
import signal
import socket
import sys
import time

import transform as T

ENV_FILE = "/etc/sysconfig/consumer"


def load_env_file(path):
    """systemd 밖에서 수동 실행할 때를 위해 설정 파일을 직접 읽는다 (이미 있는 환경변수는 유지)."""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
    except OSError:
        pass


load_env_file(ENV_FILE)


def env(name, default=None):
    v = os.environ.get(name, default)
    if v is None:
        raise SystemExit("설정 누락: %s (%s)" % (name, ENV_FILE))
    return v


def setup_logging():
    level = getattr(logging, env("LOG_LEVEL", "INFO").upper(), logging.INFO)
    handlers = [logging.StreamHandler(sys.stdout)]
    log_dir = env("LOG_DIR", "/var/log/consumer")
    try:
        handlers.append(logging.FileHandler(os.path.join(log_dir, "refiner.log"), encoding="utf-8"))
    except OSError:
        pass
    logging.basicConfig(level=level, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(message)s")


log = logging.getLogger("refiner")


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


# ---------- 라우팅: 입력 한 건 -> 출력 목록 [(토픽, 키, 값)] ----------
class Router:
    def __init__(self, topics, places):
        self.t = topics
        self.places = places
        self.pats = T.place_patterns(places)

    def set_places(self, places):
        self.places = places
        self.pats = T.place_patterns(places)

    def route(self, topic, value_bytes):
        raw = json.loads(value_bytes.decode("utf-8"))
        t = self.t
        if topic == t["raw"]:
            d = T.unwrap(raw)
            outs = []
            k, v = T.build_structured(d, self.places)
            outs.append((t["structured"], k, v))
            k, v = T.build_semi(d, self.places)
            outs.append((t["semi"], k, v))
            k, v = T.build_search(d, self.places)
            outs.append((t["search"], k, v))
            k, v = T.build_latest(d, self.places)
            outs.append((t["latest"], k, v))
            for k, v in T.build_events(d, self.places):
                outs.append((t["events"], k, v))
            return [(tp, k, dumps(v)) for tp, k, v in outs]
        if topic == t["article_raw"]:
            k, v = T.build_article(raw, self.places, self.pats)
            return [(t["articles"], k, dumps(v))]
        if topic == t["attraction_raw"]:
            k, v = T.build_attraction(raw, self.places)
            return [(t["attractions"], k, dumps(v))]
        raise ValueError("알 수 없는 입력 토픽: %s" % topic)


def load_topics():
    return {
        "raw": env("TOPIC_RAW"), "article_raw": env("TOPIC_ARTICLE_RAW"), "attraction_raw": env("TOPIC_ATTRACTION_RAW"),
        "places": env("TOPIC_PLACES"), "structured": env("TOPIC_STRUCTURED"), "semi": env("TOPIC_SEMI"),
        "search": env("TOPIC_SEARCH"), "latest": env("TOPIC_LATEST"), "events": env("TOPIC_EVENTS"),
        "articles": env("TOPIC_ARTICLES"), "attractions": env("TOPIC_ATTRACTIONS"), "dlq": env("TOPIC_DLQ"),
    }


# ---------- city.places 읽기 (group 없이 처음부터 끝까지) ----------
def read_places(bootstrap, topic):
    from confluent_kafka import Consumer, TopicPartition
    c = Consumer({"bootstrap.servers": bootstrap, "group.id": "refiner-places-reader",
                  "enable.auto.commit": False, "auto.offset.reset": "earliest"})
    places = {}
    try:
        md = c.list_topics(topic, timeout=15)
        if topic not in md.topics or md.topics[topic].error is not None:
            log.warning("토픽 %s 를 찾을 수 없음", topic)
            return places
        tps, ends = [], {}
        for p in md.topics[topic].partitions:
            lo, hi = c.get_watermark_offsets(TopicPartition(topic, p), timeout=15)
            if hi > lo:
                tps.append(TopicPartition(topic, p, lo))
                ends[p] = hi
        if not tps:
            return places
        c.assign(tps)
        done = set()
        deadline = time.time() + 60
        while len(done) < len(ends) and time.time() < deadline:
            m = c.poll(1.0)
            if m is None or m.error():
                continue
            key = m.key().decode("utf-8") if m.key() else None
            if m.value() is None:
                places.pop(key, None)
            else:
                row = json.loads(m.value().decode("utf-8"))
                places[row["area_cd"]] = T.parse_place_row(row)
            if m.offset() >= ends[m.partition()] - 1:
                done.add(m.partition())
    finally:
        c.close()
    return places


def read_places_csv(path):
    with open(path, encoding="utf-8") as f:
        return {r["area_cd"]: T.parse_place_row(r) for r in csv.DictReader(f)}


# ---------- 시험 실행 (Kafka 없이) ----------
def dry_run(argv):
    i = argv.index("--dry-run")
    sample = argv[i + 1]
    places = {}
    if "--places" in argv:
        places = read_places_csv(argv[argv.index("--places") + 1])
    topics = load_topics()
    router = Router(topics, places)
    # 샘플이 citydata 응답이면 raw, kon_id가 있으면 기사/명소로 판단
    with open(sample, "rb") as f:
        data = f.read()
    obj = json.loads(data.decode("utf-8"))
    if isinstance(obj, dict) and ("AREA_CD" in obj or "CITYDATA" in obj):
        src = topics["raw"]
    elif isinstance(obj, dict) and ("content" in obj):
        src = topics["article_raw"]
    else:
        src = topics["attraction_raw"]
    print("입력 토픽:", src, "| 장소 %d곳 로드" % len(places))
    for tp, k, v in router.route(src, data):
        text = v.decode("utf-8")
        print("- %-18s key=%-22s %6d바이트  %s" % (tp, k, len(v), text[:160].replace("\n", " ")))
    return 0


# ---------- 본 실행 ----------
class Delivery:
    def __init__(self):
        self.errors = []

    def __call__(self, err, msg):
        if err is not None:
            self.errors.append(str(err))


def main():
    from confluent_kafka import Consumer, Producer
    setup_logging()
    bootstrap = env("KAFKA_BOOTSTRAP")
    group = env("REFINER_GROUP", "refiner")
    topics = load_topics()
    host = socket.gethostname()

    places = read_places(bootstrap, topics["places"])
    log.info("city.places 에서 %d곳 로드", len(places))
    if not places:
        log.warning("city.places 가 비어 있음: 분류·좌표 없이 진행(나중에 자동 재시도)")
    router = Router(topics, places)
    last_reload = time.time()
    warned = set()

    consumer = Consumer({"bootstrap.servers": bootstrap, "group.id": group, "client.id": "refiner-" + host,
                         "enable.auto.commit": False, "auto.offset.reset": "earliest",
                         "session.timeout.ms": 45000, "max.poll.interval.ms": 300000})
    producer = Producer({"bootstrap.servers": bootstrap, "client.id": "refiner-" + host, "acks": "all",
                         "enable.idempotence": True, "compression.type": "lz4", "linger.ms": 20})
    consumer.subscribe([topics["raw"], topics["article_raw"], topics["attraction_raw"]])
    log.info("시작: group=%s host=%s 구독=%s", group, host,
             [topics["raw"], topics["article_raw"], topics["attraction_raw"]])

    running = {"on": True}

    def stop(signum, frame):
        log.info("종료 신호 %s", signum)
        running["on"] = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    ok = bad = 0
    try:
        while running["on"]:
            # 장소 목록 갱신: 비었으면 1분, 아니면 10분마다
            if time.time() - last_reload > (60 if not router.places else 600):
                try:
                    fresh = read_places(bootstrap, topics["places"])
                    if fresh:
                        router.set_places(fresh)
                        log.info("city.places 갱신: %d곳", len(fresh))
                except Exception as e:
                    log.warning("city.places 갱신 실패: %s", e)
                last_reload = time.time()
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                log.warning("소비 오류: %s", msg.error())
                continue
            try:
                outs = router.route(msg.topic(), msg.value())
                if msg.topic() == topics["raw"] and router.places:
                    cd = (msg.key() or b"").decode("utf-8", "replace")
                    if cd and cd not in router.places and cd not in warned:
                        warned.add(cd)
                        log.warning("city.places 에 없는 장소 코드: %s", cd)
                dl = Delivery()
                for tp, k, v in outs:
                    producer.produce(tp, key=k, value=v, on_delivery=dl)
                left = producer.flush(30)
                if left or dl.errors:
                    raise RuntimeError("전송 실패: 남은 %s건, 오류 %s" % (left, dl.errors[:3]))
                ok += 1
                log.debug("처리 %s [%d]@%d -> %d건", msg.topic(), msg.partition(), msg.offset(), len(outs))
            except Exception as e:
                bad += 1
                log.error("정제 실패 %s [%d]@%d: %s", msg.topic(), msg.partition(), msg.offset(), e)
                body = (msg.value() or b"")[:500000].decode("utf-8", "replace")
                dlq = {"error": str(e), "source_topic": msg.topic(), "partition": msg.partition(),
                       "offset": msg.offset(), "key": (msg.key() or b"").decode("utf-8", "replace"), "value": body}
                dl = Delivery()
                producer.produce(topics["dlq"], key=msg.key(), value=dumps(dlq), on_delivery=dl)
                left = producer.flush(30)
                if left or dl.errors:
                    raise RuntimeError("DLQ 전송 실패: 커밋하지 않고 종료합니다")
            consumer.commit(message=msg, asynchronous=False)
            if (ok + bad) % 100 == 0:
                log.info("누계 성공 %d / 실패 %d", ok, bad)
    finally:
        log.info("종료: 성공 %d / 실패 %d", ok, bad)
        consumer.close()
        producer.flush(10)
    return 0


if __name__ == "__main__":
    if "--dry-run" in sys.argv:
        sys.exit(dry_run(sys.argv))
    sys.exit(main())
