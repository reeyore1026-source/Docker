"""팀 API 접속 설정. 값은 모두 환경변수에서 읽는다 (비밀번호는 코드에 적지 않는다).
컨테이너마다 쓰는 DB 가 달라서, 설정이 없는 DB 는 해당 API 를 호출할 때 접속 오류가 난다."""
import os
from urllib.parse import quote_plus

env = os.environ.get

MONGO_DB = env("MONGO_DB", "seoul")
_mongo_auth = f"{quote_plus(env('MONGO_USER'))}:{quote_plus(env('MONGO_PASS', ''))}@" if env("MONGO_USER") else ""
# MONGO_REPLSET 이 없으면 한 대에 직접 접속한다 (단일 몽고).
# 있으면 레플리카셋으로 접속한다. 이때 MONGO_HOST 는 쉼표로 여러 개 (예: mongo1,mongo2,mongo3).
_port = env("MONGO_PORT", "27017")
_hosts = ",".join(h.strip() if ":" in h else f"{h.strip()}:{_port}"
                  for h in env("MONGO_HOST", "mongodb").split(",") if h.strip())
_mongo_opt = (f"replicaSet={env('MONGO_REPLSET')}" if env("MONGO_REPLSET") else "directConnection=true")
MONGO_URI = f"mongodb://{_mongo_auth}{_hosts}/?authSource={env('MONGO_AUTH', 'admin')}&{_mongo_opt}"

REDIS_CONF = {
    "host": env("REDIS_HOST", "redis"),
    "port": int(env("REDIS_PORT", "6379")),
    "username": env("REDIS_USER") or None,
    "password": env("REDIS_PASS") or None,
    "decode_responses": True,
}

ES_URL = env("ES_URL", "http://elasticsearch:9200")
ES_AUTH = (env("ES_USER", ""), env("ES_PASS", ""))

# 단일 MariaDB 이므로 MASTER/SLAVE 가 같은 서버를 가리킨다.
_maria = {
    "host": env("DB_HOST", "mariadb"),
    "port": int(env("DB_PORT", "3306")),
    "user": env("DB_USER", ""),
    "password": env("DB_PASS", ""),
    "database": env("DB_NAME", "seoul"),
    "charset": "utf8mb4",
}
MARIADB_MASTER = dict(_maria)
MARIADB_SLAVE = dict(_maria)
