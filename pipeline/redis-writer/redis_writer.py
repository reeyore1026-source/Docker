"""Redis 컨슈머: city.latest 를 읽어 장소별 최신값을 Redis 에 덮어쓴다.

실행:  /opt/consumer/venv/bin/python /opt/consumer/redis_writer.py
시험:  /opt/consumer/venv/bin/python /opt/consumer/redis_writer.py --dry-run 샘플.json
"""
import json
import logging
import os
import signal
import socket
import sys
import time

ENV_FILE = "/etc/sysconfig/consumer-redis"


def load_env_file(path):
    """systemd 밖에서도, 특수문자 비밀번호도 안전하게 읽도록 설정 파일을 직접 읽는다 (이미 있는 환경변수는 유지)."""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v)
    except OSError:
        pass


load_env_file(ENV_FILE)


def env(name, default=None):
    v = os.environ.get(name, default)
    if v is None:
        raise SystemExit("설정 누락: %s (%s)" % (name, ENV_FILE))
    return v


log = logging.getLogger("redis-writer")


def setup_logging():
    level = getattr(logging, env("LOG_LEVEL", "INFO").upper(), logging.INFO)
    handlers = [logging.StreamHandler(sys.stdout)]
    try:
        handlers.append(logging.FileHandler(os.path.join(env("LOG_DIR", "/var/log/consumer"), "redis-writer.log"),
                                            encoding="utf-8"))
    except OSError:
        pass
    logging.basicConfig(level=level, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(message)s")


# ---------- 메시지 한 건을 어떻게 처리할지 결정 (Kafka·Redis 없이 시험 가능) ----------
def plan(key_bytes, value_bytes, kafka_ts_ms, now_ms, max_age_s):
    """반환: (동작, 장소코드, 저장할 값, 사유). 동작은 set / delete / skip."""
    if value_bytes is None:
        cd = key_bytes.decode("utf-8", "replace") if key_bytes else None
        return ("delete", cd, None, "삭제 표시") if cd else ("skip", None, None, "키 없는 삭제 표시")
    try:
        doc = json.loads(value_bytes.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return ("skip", None, None, "JSON 형식 아님")
    if not isinstance(doc, dict):
        return ("skip", None, None, "객체 형식 아님")
    cd = doc.get("area_cd")
    if not cd or not doc.get("ts"):
        return ("skip", None, None, "area_cd 또는 ts 없음")
    if kafka_ts_ms and kafka_ts_ms > 0 and now_ms - kafka_ts_ms > max_age_s * 1000:
        return ("skip", cd, None, "오래된 메시지")
    return ("set", str(cd), value_bytes, "")


def dry_run(argv):
    path = argv[argv.index("--dry-run") + 1]
    with open(path, "rb") as f:
        data = f.read().strip()
    max_age = int(env("MAX_AGE_SEC", "1800"))
    ttl = int(env("REDIS_TTL_SEC", "1800"))
    prefix = env("REDIS_KEY_PREFIX", "latest:")
    now = int(time.time() * 1000)
    for label, age_s in (("방금 올라온 메시지", 0), ("2시간 전 메시지", 7200)):
        act, cd, payload, why = plan(b"X", data, now - age_s * 1000, now, max_age)
        if act == "set":
            print("%-16s -> SET %s%s (%d바이트, 만료 %d초)" % (label, prefix, cd, len(payload), ttl))
        else:
            print("%-16s -> %s %s (%s)" % (label, act, (prefix + cd) if cd else "-", why))
    act, cd, payload, why = plan(b"POI999", None, now, now, max_age)
    print("%-16s -> %s %s%s (%s)" % ("삭제 표시", act, prefix, cd, why))
    act, cd, payload, why = plan(b"POI001", b'{"lvl":"\\ubd90\\ube54"}', now, now, max_age)
    print("%-16s -> %s (%s)" % ("area_cd 없는 값", act, why))
    return 0


# ---------- Redis ----------
def make_redis():
    import redis
    return redis.Redis(host=env("REDIS_HOST"), port=int(env("REDIS_PORT", "6379")), db=int(env("REDIS_DB", "0")),
                       username=env("REDIS_USERNAME", "") or None, password=env("REDIS_PASSWORD", "") or None,
                       socket_timeout=5, socket_connect_timeout=5, health_check_interval=30)


def write_with_retry(r, action, redis_key, payload, ttl, running):
    """Redis 쓰기. 실패하면 3초 간격으로 20번까지 다시 시도하고, 그래도 안 되면 종료(systemd 가 다시 시작, 커밋 안 함)."""
    import redis
    for attempt in range(1, 21):
        try:
            if action == "set":
                r.set(redis_key, payload, ex=ttl)
            else:
                r.delete(redis_key)
            return
        except redis.exceptions.RedisError as e:
            log.warning("Redis 쓰기 실패(%d/20) %s: %s %s", attempt, redis_key, type(e).__name__, str(e)[:80])
            if not running["on"]:
                break
            time.sleep(3)
    log.error("Redis 쓰기를 계속 실패해 종료합니다(메시지는 커밋하지 않아 다시 처리됨)")
    raise SystemExit(1)


# ---------- 본 실행 ----------
def main():
    from confluent_kafka import Consumer
    setup_logging()
    bootstrap = env("KAFKA_BOOTSTRAP")
    group = env("REDIS_GROUP", "redis-writer")
    topic = env("TOPIC_LATEST")
    prefix = env("REDIS_KEY_PREFIX", "latest:")
    ttl = int(env("REDIS_TTL_SEC", "1800"))
    max_age = int(env("MAX_AGE_SEC", "1800"))
    host = socket.gethostname()

    r = make_redis()
    try:
        log.info("Redis 접속 확인: %s:%s PING=%s", env("REDIS_HOST"), env("REDIS_PORT", "6379"), r.ping())
    except Exception as e:
        log.warning("Redis 접속 확인 실패(첫 쓰기 때 다시 시도): %s %s", type(e).__name__, str(e)[:80])

    consumer = Consumer({"bootstrap.servers": bootstrap, "group.id": group, "client.id": "redis-writer-" + host,
                         "enable.auto.commit": False, "auto.offset.reset": "earliest",
                         "session.timeout.ms": 45000, "max.poll.interval.ms": 300000})
    consumer.subscribe([topic])
    log.info("시작: group=%s host=%s 구독=%s 만료=%d초 오래된기준=%d초", group, host, topic, ttl, max_age)

    running = {"on": True}

    def stop(signum, frame):
        log.info("종료 신호 %s", signum)
        running["on"] = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    wrote = deleted = stale = invalid = 0
    last_report = time.time()
    try:
        while running["on"]:
            msg = consumer.poll(1.0)
            if msg is None:
                pass
            elif msg.error():
                log.warning("소비 오류: %s", msg.error())
            else:
                now_ms = int(time.time() * 1000)
                action, cd, payload, why = plan(msg.key(), msg.value(), msg.timestamp()[1], now_ms, max_age)
                if action in ("set", "delete"):
                    write_with_retry(r, action, prefix + cd, payload, ttl, running)
                    if action == "set":
                        wrote += 1
                        log.debug("SET %s%s [%d]@%d", prefix, cd, msg.partition(), msg.offset())
                    else:
                        deleted += 1
                        log.info("DEL %s%s (삭제 표시)", prefix, cd)
                elif why == "오래된 메시지":
                    stale += 1
                    log.debug("건너뜀(오래된 메시지) %s [%d]@%d", cd, msg.partition(), msg.offset())
                else:
                    invalid += 1
                    log.warning("건너뜀(%s) 키=%s [%d]@%d", why, (msg.key() or b"").decode("utf-8", "replace"),
                                msg.partition(), msg.offset())
                consumer.commit(message=msg, asynchronous=False)
            if time.time() - last_report > 60 and (wrote or deleted or stale or invalid):
                log.info("누계 쓰기 %d / 삭제 %d / 오래된 건너뜀 %d / 형식 건너뜀 %d", wrote, deleted, stale, invalid)
                last_report = time.time()
    finally:
        log.info("종료: 쓰기 %d / 삭제 %d / 오래된 건너뜀 %d / 형식 건너뜀 %d", wrote, deleted, stale, invalid)
        consumer.close()
        r.close()
    return 0


if __name__ == "__main__":
    if "--dry-run" in sys.argv:
        sys.exit(dry_run(sys.argv))
    sys.exit(main())
