"""지금 가도 돼? — 데이터 API (FastAPI)

실행 전 환경변수 (비밀번호는 코드에 넣지 않습니다):
  DB_HOST, DB_USER, DB_PASS, SESSION_SECRET(두 서버가 같은 값), (선택) DB_NAME=seoul, DB_PORT, COOKIE_SECURE=1
(선택) 실시간 사이드바: REDIS_HOST, REDIS_PORT=6379, REDIS_USER(ACL 계정을 쓰는 경우), REDIS_PASS  (없거나 실패하면 MariaDB 최신값으로 대체)
(선택) 지도: ES_URL=http://192.168.0.221:9200, ES_USER, ES_PASS  (없으면 /api/map 은 503 → 화면은 "예시 지도")
(선택) 기사·업종·예측·행사: MONGO_HOST=192.168.0.221, MONGO_PORT=27017, MONGO_USER, MONGO_PASS, MONGO_AUTH=admin, MONGO_DB=seoul
실행: uvicorn main:app --host 127.0.0.1 --port 8001
"""
import base64
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

import pandas as pd
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

engine = create_engine(
    URL.create(
        "mysql+pymysql",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASS"],
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", 3306)),  # NAT 서버가 MariaDB로 넘겨 주는 포트
        database=os.environ.get("DB_NAME", "seoul"),
    ),
    pool_pre_ping=True,
    pool_recycle=1800,
)
app = FastAPI()
T = "city_structured"

_cache = {}


def q(sql, ttl=120, **params):
    """SQL 결과를 ttl초 동안 캐시 (5분마다 갱신되는 데이터라 매 요청마다 집계하지 않음)"""
    key = (sql, tuple(sorted(params.items())))
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1].copy()
    with engine.connect() as c:
        df = pd.read_sql(text(sql), c, params=params)
    _cache[key] = (time.time(), df)
    return df.copy()


@app.get("/api/now")
def now(limit: int = 5):
    df = q(
        f"SELECT area_cd, area_nm, category, congest_lvl, ppltn_mid, ts FROM {T} "
        f"WHERE ts=(SELECT MAX(ts) FROM {T}) ORDER BY ppltn_mid DESC LIMIT {int(limit)}",
        ttl=60,
    )
    df["ts"] = df.ts.astype(str)
    return df.to_dict("records")


# ======================= 회원 (가입 · 로그인) =======================
SESSION_SECRET = os.environ["SESSION_SECRET"]  # 두 서버가 반드시 같은 값 (openssl rand -hex 32)
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "1") == "1"  # https 로만 쿠키 전송
COOKIE = "city_session"
SESSION_DAYS = 7
ph = PasswordHasher()  # argon2id (비밀번호 원문은 저장하지 않음)
ID_RE = re.compile(r"^[a-z0-9_]{4,20}$")
MAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$")
_fails = {}  # 로그인 실패 기록 (이 서버 메모리에만 있음)


@app.on_event("startup")
def create_users_table():
    try:
        with engine.begin() as c:
            c.execute(text(
                "CREATE TABLE IF NOT EXISTS city_app_users ("
                " id BIGINT AUTO_INCREMENT PRIMARY KEY,"
                " user_id VARCHAR(20) NOT NULL UNIQUE,"
                " name VARCHAR(30) NOT NULL,"
                " email VARCHAR(255) NOT NULL UNIQUE,"
                " pw_hash VARCHAR(255) NOT NULL,"
                " created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),"
                " last_login_at DATETIME(3) NULL"
                ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"))
    except Exception as e:  # 권한이 없으면 표를 직접 만들어야 함
        print("city_app_users 표 생성 실패:", e)


class SignupIn(BaseModel):
    user_id: str
    name: str
    email: str
    password: str


class LoginIn(BaseModel):
    user_id: str
    password: str


def get_user(user_id):
    with engine.connect() as c:
        r = c.execute(text("SELECT user_id, name, email, pw_hash, created_at FROM city_app_users WHERE user_id=:u"), {"u": user_id}).fetchone()
    return r


def profile(r):
    return {"user_id": r.user_id, "name": r.name, "email": r.email, "joined_at": r.created_at.strftime("%Y-%m-%d")}


def set_session(response: Response, user_id):
    exp = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    token = jwt.encode({"sub": user_id, "exp": exp}, SESSION_SECRET, algorithm="HS256")
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True,
                        samesite="lax", secure=COOKIE_SECURE, path="/")


def session_user(request: Request):
    tok = request.cookies.get(COOKIE)
    if not tok:
        return None
    try:
        return get_user(jwt.decode(tok, SESSION_SECRET, algorithms=["HS256"])["sub"])
    except Exception:
        return None


@app.post("/api/auth/signup")
def signup(body: SignupIn, response: Response):
    uid, name, email = body.user_id.strip().lower(), body.name.strip(), body.email.strip().lower()
    if not ID_RE.match(uid):
        raise HTTPException(400, "아이디는 영문 소문자·숫자·_ 4~20자로 입력해 주세요.")
    if not 1 <= len(name) <= 30:
        raise HTTPException(400, "닉네임은 1~30자로 입력해 주세요.")
    if not MAIL_RE.match(email):
        raise HTTPException(400, "이메일 형식이 올바르지 않습니다.")
    if not 8 <= len(body.password) <= 128:
        raise HTTPException(400, "비밀번호는 8자 이상으로 입력해 주세요.")
    try:
        with engine.begin() as c:
            c.execute(text("INSERT INTO city_app_users (user_id, name, email, pw_hash) VALUES (:u, :n, :e, :h)"),
                      {"u": uid, "n": name, "e": email, "h": ph.hash(body.password)})
    except IntegrityError:
        raise HTTPException(409, "이미 사용 중인 아이디 또는 이메일입니다.")
    set_session(response, uid)
    return profile(get_user(uid))


@app.post("/api/auth/login")
def login(body: LoginIn, response: Response):
    uid = body.user_id.strip().lower()
    now = time.time()
    recent = [t for t in _fails.get(uid, []) if now - t < 600]
    _fails[uid] = recent
    if len(recent) >= 5:
        raise HTTPException(429, "로그인 시도가 너무 많습니다. 10분 뒤에 다시 시도해 주세요.")
    r = get_user(uid)
    ok = False
    if r:
        try:
            ok = ph.verify(r.pw_hash, body.password)
        except (VerifyMismatchError, InvalidHashError):
            ok = False
    if not ok:
        _fails[uid].append(now)
        raise HTTPException(401, "아이디 또는 비밀번호가 올바르지 않습니다.")
    _fails.pop(uid, None)
    with engine.begin() as c:
        c.execute(text("UPDATE city_app_users SET last_login_at=CURRENT_TIMESTAMP(3) WHERE user_id=:u"), {"u": uid})
    set_session(response, uid)
    return profile(r)


@app.get("/api/auth/me")
def me(request: Request):
    r = session_user(request)
    if not r:
        raise HTTPException(401, "로그인이 필요합니다.")
    return profile(r)


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


# ======================= 실시간 (Redis latest:* → 없으면 MariaDB) =======================
LVL_ORDER = {"여유": 1, "보통": 2, "약간 붐빔": 3, "붐빔": 4}


def lvl_key(it):
    return (LVL_ORDER.get(it.get("congest_lvl"), 0), it.get("ppltn_mid") or 0)


def redis_latest():
    host = os.environ.get("REDIS_HOST")
    if not host:
        return None
    import redis
    r = redis.Redis(host=host, port=int(os.environ.get("REDIS_PORT", 6379)), username=os.environ.get("REDIS_USER") or None, password=os.environ.get("REDIS_PASS") or None,
                    decode_responses=True, socket_timeout=2, socket_connect_timeout=2)
    items = []
    for k in r.scan_iter("latest:*", count=200):
        try:
            raw = r.get(k)
        except redis.ResponseError:  # 문자열이 아니라 해시로 저장된 경우
            raw = json.dumps(r.hgetall(k))
        try:
            d = json.loads(raw) if raw else None
        except ValueError:
            d = None
        if d and d.get("area_cd"):
            items.append({"area_cd": d.get("area_cd"), "area_nm": d.get("area_nm"), "category": d.get("category"),
                          "congest_lvl": d.get("congest_lvl"), "congest_msg": d.get("congest_msg"),
                          "ppltn_mid": d.get("ppltn_mid"), "temp": d.get("temp"), "ts": d.get("ts"),
                          "precpt_type": d.get("precpt_type"), "rates": d.get("rates") or {}})
    return items


@app.get("/api/live")
def live(limit: int = 5):
    """현재 혼잡 TOP: Redis(최신값) 우선, 실패하면 MariaDB 최신값. source 로 어느 쪽인지 알려 줌"""
    items = None
    try:
        items = redis_latest()
    except Exception as e:
        print("Redis 조회 실패:", type(e).__name__)
    source = "redis"
    if not items:
        source = "mariadb"
        df = q(
            f"SELECT t.area_cd, t.area_nm, t.category, t.congest_lvl, t.ppltn_mid, t.temp, t.ts FROM {T} t "
            f"JOIN (SELECT area_cd, MAX(ts) mts FROM {T} GROUP BY area_cd) m ON t.area_cd=m.area_cd AND t.ts=m.mts",
            ttl=30)
        df["ts"] = df.ts.astype(str)
        items = json.loads(df.to_json(orient="records", force_ascii=False))
    items.sort(key=lvl_key, reverse=True)
    return {"source": source, "count": len(items), "items": items[: max(1, min(limit, 50))]}


# ======================= 지도 · 인근 한산한 명소 (Elasticsearch city.search) =======================
_es = {"t": 0.0, "v": None}


def es_search(body):
    url = os.environ.get("ES_URL")
    if not url:
        return None
    auth = base64.b64encode(f"{os.environ.get('ES_USER', '')}:{os.environ.get('ES_PASS', '')}".encode()).decode()
    req = urllib.request.Request(url.rstrip("/") + "/city.search/_search", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Basic " + auth})
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.load(resp)


def es_places():
    """121곳의 좌표 + 최신 혼잡 (30초 캐시). 실패하면 503"""
    if _es["v"] is not None and time.time() - _es["t"] < 30:
        return _es["v"]
    try:
        res = es_search({"size": 300, "query": {"match_all": {}},
                         "_source": ["area_cd", "area_nm", "category", "congest_lvl", "ppltn_mid", "ts", "location"]})
    except Exception as e:  # 접속 정보가 로그에 남지 않도록 종류만 기록
        print("Elasticsearch 조회 실패:", type(e).__name__)
        raise HTTPException(503, "지도 데이터를 불러올 수 없습니다.")
    if res is None:
        raise HTTPException(503, "지도 데이터가 설정되지 않았습니다.")
    out = []
    for h in res["hits"]["hits"]:
        d = h["_source"]
        loc = d.get("location") or {}
        if "lat" not in loc or "lon" not in loc:
            continue
        out.append({"area_cd": d.get("area_cd"), "area_nm": d.get("area_nm"), "category": d.get("category"),
                    "congest_lvl": d.get("congest_lvl"), "ppltn_mid": d.get("ppltn_mid"),
                    "lat": loc["lat"], "lng": loc["lon"], "ts": d.get("ts")})
    _es["v"], _es["t"] = out, time.time()
    return out


@app.get("/api/map")
def map_data():
    return es_places()


# ======================= 탐색 목록 · 퀵 필터 (121곳, Redis 우선 → MariaDB) =======================
# 테마 메뉴 = 정렬·한정 방식 (서울시 실시간 도시데이터 목록 화면 참고): 혼잡도 높은 순 / 가나다 순 / 혼잡도 낮은 순 /
#   날씨 적합(공원·고궁·문화유산 한정) / 활발한 상권(인구밀집지역·발달상권·관광특구 한정)
OUTDOOR = ("공원", "고궁·문화유산")
COMMERCIAL = ("인구밀집지역", "발달상권", "관광특구")
RATE_COLS = [0, 10, 20, 30, 40, 50, 60, 70]


def latest_all():
    """121곳 최신 상태 + 좌표. (Redis 우선, 실패하면 MariaDB / 좌표는 Elasticsearch, 없으면 None)"""
    items, source = None, "redis"
    try:
        items = redis_latest()
    except Exception as e:
        print("Redis 조회 실패:", type(e).__name__)
    if not items:
        source = "mariadb"
        rc = ", ".join(f"t.rate_{k}" for k in RATE_COLS)
        df = q(
            f"SELECT t.area_cd, t.area_nm, t.category, t.congest_lvl, t.ppltn_mid, t.temp, t.precpt_type, t.ts, {rc} FROM {T} t "
            f"JOIN (SELECT area_cd, MAX(ts) mts FROM {T} GROUP BY area_cd) m ON t.area_cd=m.area_cd AND t.ts=m.mts", ttl=30)
        items = []
        for r in df.to_dict("records"):
            rates = {str(k): (None if pd.isna(r[f"rate_{k}"]) else float(r[f"rate_{k}"])) for k in RATE_COLS}
            items.append({"area_cd": r["area_cd"], "area_nm": r["area_nm"], "category": r["category"],
                          "congest_lvl": r["congest_lvl"], "congest_msg": None,
                          "ppltn_mid": None if pd.isna(r["ppltn_mid"]) else float(r["ppltn_mid"]),
                          "temp": None if pd.isna(r["temp"]) else float(r["temp"]), "ts": str(r["ts"]),
                          "precpt_type": None if pd.isna(r["precpt_type"]) else str(r["precpt_type"]), "rates": rates})
    try:
        geo = {p["area_cd"]: p for p in es_places()}
    except HTTPException:
        geo = {}
    for it in items:
        g = geo.get(it["area_cd"])
        it["lat"], it["lng"] = (g["lat"], g["lng"]) if g else (None, None)
    return source, items


def share(it, k):
    v = (it.get("rates") or {}).get(str(k))
    return float(v) if v is not None else 0.0


def est_visitors(it, k):
    return (it.get("ppltn_mid") or 0) * share(it, k) / 100


def shape(it):
    shares = sorted(((share(it, k), k) for k in RATE_COLS if k >= 10), reverse=True)
    top_ages = [f"{k}대" if k < 60 else f"{k}대+" for v, k in shares[:2] if v > 0]
    pop = it.get("ppltn_mid") or 0
    msg = it.get("congest_msg") or f"{it.get('category')} · 지금 '{it.get('congest_lvl')}' 단계, 추정 인구 약 {round(pop):,}명"
    return {"area_cd": it["area_cd"], "area_nm": it["area_nm"], "category": it["category"],
            "congest_lvl": it["congest_lvl"], "ppltn_mid": it.get("ppltn_mid"), "temp": it.get("temp"),
            "ts": it.get("ts"), "lat": it.get("lat"), "lng": it.get("lng"), "top_ages": top_ages, "summary": msg}


_comm = {"t": 0.0, "v": None}


def commerce_by_place():
    """장소별 업종 소비 목록 (MongoDB live.cmrcl_rsb, 5분 캐시)"""
    if _comm["v"] is not None and time.time() - _comm["t"] < 300:
        return _comm["v"]
    docs = mongo_find("live", {}, {"_id": 0, "area_cd": 1, "cmrcl_rsb": 1})
    _comm["v"] = {d["area_cd"]: d.get("cmrcl_rsb") or [] for d in docs if d.get("area_cd")}
    _comm["t"] = time.time()
    return _comm["v"]


@app.get("/api/commerce_categories")
def commerce_categories(limit: int = 8):
    """데이터에 나온 업종(중분류)을 결제 건수 합계가 큰 순서로 — 상권 필터 버튼을 만드는 데 사용"""
    per = commerce_by_place()
    tot, places = {}, {}
    for rows in per.values():
        seen = set()
        for r in rows:
            m = r.get("mid")
            if not m:
                continue
            tot[m] = tot.get(m, 0) + (r.get("cnt") or 0)
            if m not in seen:
                places[m] = places.get(m, 0) + 1
                seen.add(m)
    names = sorted(tot, key=lambda m: -tot[m])[: max(1, min(limit, 20))]
    return [{"id": f"COMM:{m}", "name": m, "places": places[m], "total": tot[m]} for m in names]


@app.get("/api/explore")
def explore(mode: str = "keyword", sub: str = "", filter: str = "ALL", category: str = "", limit: int = 30):
    """키워드/테마 탐색 목록. filter: ALL, CONGESTION_HIGH/LOW, AGE_10~60, WEATHER_GOOD, ARTICLE, COMM:<업종>, MARKET_HOT"""
    source, items = latest_all()
    limit = max(1, min(limit, 200))
    notice = ""
    flt = filter
    if mode == "theme":
        return theme_list(source, items, sub or "혼잡도 높은 순", category, limit)
    men, metric = {}, {}
    if flt == "ARTICLE" or sub == "기사":  # 기사에 언급된 명소만, 언급 많은 순
        try:
            rows = mongo_agg("articles", [{"$unwind": "$mentioned_places"},
                                          {"$group": {"_id": "$mentioned_places.area_cd", "m": {"$sum": "$mentioned_places.count"}}}])
        except HTTPException:
            return {"source": source, "notice": "기사 데이터를 불러올 수 없습니다.", "count": 0, "items": []}
        men = {r["_id"]: r["m"] for r in rows}
        items = [i for i in items if i["area_cd"] in men]
        if flt in ("ALL", "ARTICLE"):
            flt = "ARTICLE_SORT"
    elif flt == "ALL":  # 키워드 메뉴를 누르면 그 키워드에 맞는 목록
        flt = {"날씨": "WEATHER_GOOD", "상권": "MARKET_HOT", "혼잡도": "CONGESTION_SORT"}.get(sub, "ALL")

    lvl = lambda i: LVL_ORDER.get(i.get("congest_lvl"), 0)
    pop = lambda i: i.get("ppltn_mid") or 0
    m_age = re.match(r"AGE_(\d+)$", flt or "")
    if flt == "ARTICLE_SORT":
        items.sort(key=lambda i: men.get(i["area_cd"], 0), reverse=True)
        metric = {c: f"기사 {n}회 언급" for c, n in men.items()}
    elif flt in ("CONGESTION_HIGH", "CONGESTION_SORT"):
        items = [i for i in items if flt == "CONGESTION_SORT" or lvl(i) >= 3]
        items.sort(key=lambda i: (lvl(i), pop(i)), reverse=True)
    elif flt == "CONGESTION_LOW":
        items = [i for i in items if lvl(i) == 1]
        items.sort(key=pop, reverse=True)  # 한산하지만 규모가 있는 곳부터
    elif flt == "AGE_YOUNG":  # 10~20대 합산 (나만의 동선·추천의 '유행' 버튼)
        est = lambda i: est_visitors(i, 10) + est_visitors(i, 20)
        items.sort(key=est, reverse=True)  # 전체 순위 (개수는 limit 로 자름)
        metric = {i["area_cd"]: f"10~20대 추정 방문 약 {round(est(i)):,}명" for i in items}
    elif m_age:
        k = int(m_age.group(1))
        est = (lambda i: est_visitors(i, 60) + est_visitors(i, 70)) if k >= 60 else (lambda i: est_visitors(i, k))
        items.sort(key=est, reverse=True)
        items = items[:12]
        label = "60대 이상" if k >= 60 else f"{k}대"
        metric = {i["area_cd"]: f"{label} 추정 방문 약 {round(est(i)):,}명" for i in items}
    elif flt == "WEATHER_GOOD":  # 야외 유형 + 기온 5~26도 + 비·눈 없음, 한산한 곳 먼저
        dry = lambda i: not any(w in str(i.get("precpt_type") or "") for w in ("비", "눈", "소나기"))
        items = [i for i in items if i["category"] in OUTDOOR and i.get("temp") is not None and 5 <= i["temp"] <= 26 and dry(i)]
        items.sort(key=lambda i: (lvl(i), pop(i)))
        metric = {i["area_cd"]: f"현재 기온 {i['temp']}℃" for i in items}
        if not items:
            notice = "지금 날씨가 야외 활동에 적합한 야외 명소가 없습니다."
    elif flt.startswith("COMM:"):
        name = flt[5:]
        try:
            per = commerce_by_place()
        except HTTPException:
            return {"source": source, "notice": "업종 데이터를 불러올 수 없습니다.", "count": 0, "items": []}
        score = {}
        for i in items:
            t = sum((r.get("cnt") or 0) for r in per.get(i["area_cd"], []) if r.get("mid") == name or r.get("lrg") == name)
            if t > 0:
                score[i["area_cd"]] = t
        items = [i for i in items if i["area_cd"] in score]
        items.sort(key=lambda i: score[i["area_cd"]], reverse=True)
        items = items[:12]
        metric = {c: f"{name} 결제 {v:,}건" for c, v in score.items()}
        if not items:
            notice = "이 업종 데이터가 있는 명소가 없습니다."
    elif flt == "MARKET_HOT":
        items = [i for i in items if i["category"] in COMMERCIAL]
        items.sort(key=pop, reverse=True)
        items = items[:12]
    else:
        items.sort(key=pop, reverse=True)
    out = [shape(i) for i in items[:limit]]
    for o in out:
        o["metric"] = metric.get(o["area_cd"])
    attach_articles(out)
    return {"source": source, "notice": notice, "count": len(items), "items": out}


def attach_articles(shaped):
    """각 장소를 가장 많이 다룬 기사 1건을 붙임 (MongoDB 연결이 안 되면 건너뜀)"""
    try:
        codes = [i["area_cd"] for i in shaped]
        if not codes:
            return
        docs = mongo_find("articles", {"mentioned_places.area_cd": {"$in": codes}},
                          {"_id": 0, "title": 1, "published": 1, "url": 1, "mentioned_places": 1},
                          sort=[("published", -1)], limit=500)
        best = {}
        for d in docs:
            for m in d.get("mentioned_places") or []:
                c = m.get("area_cd")
                if c in codes and (c not in best or (m.get("count") or 0) > best[c][0]):
                    best[c] = ((m.get("count") or 0), {"title": d.get("title"), "published": d.get("published"), "url": d.get("url")})
        for i in shaped:
            i["article"] = best[i["area_cd"]][1] if i["area_cd"] in best else None
    except HTTPException:
        pass


def theme_list(source, items, sub, category, limit):
    lvl = lambda i: LVL_ORDER.get(i.get("congest_lvl"), 0)
    pop = lambda i: i.get("ppltn_mid") or 0
    notice = ""
    if category and category != "전체보기":
        items = [i for i in items if i["category"] == category]
    if sub == "혼잡도 높은 순":
        items.sort(key=lambda i: (lvl(i), pop(i)), reverse=True)
    elif sub == "혼잡도 낮은 순":
        items.sort(key=lambda i: (lvl(i), pop(i)))
    elif sub == "가나다 순":
        items.sort(key=lambda i: (0 if re.match(r"[가-힣]", i["area_nm"] or "") else 1, i["area_nm"] or ""))
    elif sub == "날씨 적합":
        pool = [i for i in items if i["category"] in OUTDOOR]
        items = [i for i in pool if i.get("temp") is not None and 5 <= i["temp"] <= 26]
        items.sort(key=lambda i: (lvl(i), pop(i)))
        if not items:
            notice = ("지금 기온이 야외 활동에 적합한 공원·고궁·문화유산이 없습니다." if pool
                      else "날씨 적합은 공원·고궁·문화유산에만 적용됩니다.")
    elif sub == "활발한 상권":
        pool = [i for i in items if i["category"] in COMMERCIAL]
        items = sorted(pool, key=pop, reverse=True)
        if not items:
            notice = "활발한 상권은 인구밀집지역·발달상권·관광특구에만 적용됩니다."
    else:
        items.sort(key=pop, reverse=True)
    out = [shape(i) for i in items[:limit]]
    attach_articles(out)
    return {"source": source, "notice": notice, "count": len(items), "items": out}


# ======================= MongoDB (기사 · 업종 · 예측 · 행사) =======================
_mongo = {"c": None}


def mongo_db():
    host = os.environ.get("MONGO_HOST")
    if not host:
        raise HTTPException(503, "MongoDB가 설정되지 않았습니다.")
    if _mongo["c"] is None:
        from pymongo import MongoClient
        port = os.environ.get("MONGO_PORT", "27017")
        replset = os.environ.get("MONGO_REPLSET")
        if replset:
            # 레플리카셋: MONGO_HOST 는 쉼표로 여러 개 (예: mongo1,mongo2,mongo3)
            hosts = [h.strip() if ":" in h else f"{h.strip()}:{port}" for h in host.split(",") if h.strip()]
            kw = dict(host=hosts, replicaSet=replset)
        else:
            kw = dict(host=host, port=int(port), directConnection=True)
        kw.update(serverSelectionTimeoutMS=4000, connectTimeoutMS=4000, readPreference="primaryPreferred")
        if os.environ.get("MONGO_USER"):
            kw.update(username=os.environ["MONGO_USER"], password=os.environ.get("MONGO_PASS"),
                      authSource=os.environ.get("MONGO_AUTH", "admin"))
        _mongo["c"] = MongoClient(**kw)
    return _mongo["c"][os.environ.get("MONGO_DB", "seoul")]


def mongo_find(coll, flt=None, proj=None, sort=None, limit=0):
    try:
        cur = mongo_db()[coll].find(flt or {}, proj or {"_id": 0})
        if sort:
            cur = cur.sort(sort)
        if limit:
            cur = cur.limit(limit)
        return list(cur)
    except HTTPException:
        raise
    except Exception as e:  # 접속 정보가 로그에 남지 않도록 종류만 기록
        print("MongoDB 조회 실패:", type(e).__name__)
        raise HTTPException(503, "MongoDB에서 데이터를 불러올 수 없습니다.")


def mongo_agg(coll, pipeline):
    try:
        return list(mongo_db()[coll].aggregate(pipeline))
    except HTTPException:
        raise
    except Exception as e:
        print("MongoDB 집계 실패:", type(e).__name__)
        raise HTTPException(503, "MongoDB에서 데이터를 불러올 수 없습니다.")


@app.get("/api/events")
def events(limit: int = 6):
    """진행 중이거나 곧 열리는 행사 (종료일이 오늘 이후)"""
    today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    return mongo_find("events", {"end_date": {"$gte": today}},
                      {"_id": 0, "event_id": 1, "name": 1, "period": 1, "start_date": 1, "end_date": 1,
                       "place": 1, "area_nm": 1, "url": 1, "pay_yn": 1},
                      sort=[("start_date", 1)], limit=max(1, min(limit, 30)))


@app.get("/api/articles")
def articles(area_cd: str = "", limit: int = 5):
    flt = {"mentioned_places.area_cd": area_cd} if area_cd else {}
    docs = mongo_find("articles", flt, {"_id": 0, "kon_id": 1, "title": 1, "published": 1, "url": 1, "mentioned_places": 1},
                      sort=[("published", -1)], limit=max(1, min(limit, 20)))
    for d in docs:
        ms = sorted(d.pop("mentioned_places", None) or [], key=lambda m: -(m.get("count") or 0))
        d["places"] = [m.get("area_nm") for m in ms[:3] if m.get("area_nm")]
    return docs


# ======================= 토큰 (팀 API 로그인 사용자 기준, MariaDB 저장) =======================
SIGNUP_TOKENS = 10
FREE_ROUTES = 20  # 3곳 이하 동선 추천은 누적 20회까지 무료, 21회째부터 1회당 토큰 1개
FREE_STOPS = 3


def team_user_id(request: Request) -> int:
    """요청의 Authorization(Bearer) 토큰을 팀 API(/api/auth/me)에 물어 회원을 확인"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "로그인이 필요합니다.")
    base = os.environ.get("TEAM_API", "http://127.0.0.1").rstrip("/")
    req = urllib.request.Request(base + "/api/auth/me", headers={"Authorization": auth})
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            d = json.load(resp)
    except urllib.error.HTTPError:
        raise HTTPException(401, "로그인이 필요합니다.")
    except Exception as e:
        print("회원 확인 실패:", type(e).__name__)
        raise HTTPException(503, "회원 확인 서버에 연결할 수 없습니다.")
    uid = (d.get("user") or {}).get("user_id")
    if uid is None:
        raise HTTPException(401, "로그인이 필요합니다.")
    return int(uid)


@app.on_event("startup")
def create_tokens_table():
    try:
        with engine.begin() as c:
            c.execute(text(
                "CREATE TABLE IF NOT EXISTS city_tokens ("
                " user_id BIGINT NOT NULL PRIMARY KEY,"
                " balance INT NOT NULL,"
                " created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),"
                " updated_at DATETIME(3) NULL"
                ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"))
            c.execute(text("ALTER TABLE city_tokens ADD COLUMN IF NOT EXISTS route_count INT NOT NULL DEFAULT 0"))
    except Exception as e:
        print("city_tokens 표 생성 실패:", e)


@app.get("/api/tokens")
def tokens(request: Request):
    """내 토큰 개수. 처음 조회하는 회원에게는 가입 선물로 10개를 한 번만 지급"""
    uid = team_user_id(request)
    with engine.begin() as c:
        c.execute(text("INSERT IGNORE INTO city_tokens (user_id, balance) VALUES (:u, :b)"), {"u": uid, "b": SIGNUP_TOKENS})
        row = c.execute(text("SELECT balance, route_count FROM city_tokens WHERE user_id=:u"), {"u": uid}).fetchone()
    return {"balance": int(row.balance or 0), "route_count": int(row.route_count or 0), "free_limit": FREE_ROUTES}


@app.post("/api/tokens/spend")
def spend_token(request: Request):
    """토큰 1개 차감 (0개이면 402)"""
    uid = team_user_id(request)
    with engine.begin() as c:
        n = c.execute(text("UPDATE city_tokens SET balance=balance-1, updated_at=CURRENT_TIMESTAMP(3) WHERE user_id=:u AND balance>0"),
                      {"u": uid}).rowcount
        bal = c.execute(text("SELECT balance FROM city_tokens WHERE user_id=:u"), {"u": uid}).scalar()
    if not n:
        raise HTTPException(402, "토큰이 부족합니다.")
    return {"balance": int(bal or 0)}


class RouteUsageIn(BaseModel):
    spots: int


@app.post("/api/route_usage")
def route_usage(body: RouteUsageIn, request: Request):
    """동선 추천 1회 사용: 4곳 이상이거나 누적 20회를 넘으면 토큰 1개 차감, 항상 횟수 +1 (원자적으로 처리)"""
    uid = team_user_id(request)
    n = max(0, int(body.spots))
    with engine.begin() as c:
        c.execute(text("INSERT IGNORE INTO city_tokens (user_id, balance) VALUES (:u, :b)"), {"u": uid, "b": SIGNUP_TOKENS})
        row = c.execute(text("SELECT balance, route_count FROM city_tokens WHERE user_id=:u FOR UPDATE"), {"u": uid}).fetchone()
        bal, used = int(row.balance or 0), int(row.route_count or 0)
        cost = 1 if (n > FREE_STOPS or used >= FREE_ROUTES) else 0
        if cost > bal:
            raise HTTPException(402, "토큰이 부족합니다.")
        c.execute(text("UPDATE city_tokens SET balance=balance-:k, route_count=route_count+1, updated_at=CURRENT_TIMESTAMP(3) WHERE user_id=:u"),
                  {"k": cost, "u": uid})
    return {"balance": bal - cost, "route_count": used + 1, "cost": cost, "free_limit": FREE_ROUTES}


# ======================= 사진 점검 · 사진 프록시 =======================
IMG_HOSTS = ("visitkorea.or.kr", "visitseoul.net", "seoul.go.kr")
_img = {}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # 허용 목록 밖으로 새지 않도록 리다이렉트는 따라가지 않음
        return None


_opener = urllib.request.build_opener(_NoRedirect)
_UA = {"User-Agent": "Mozilla/5.0 (city-app image proxy)", "Accept": "image/*,*/*;q=0.5"}


def norm_img(u):
    u = str(u or "").strip().replace("&amp;", "&")
    if u.startswith("//"):
        u = "https:" + u
    if u.startswith("http://"):
        u = "https://" + u[7:]
    return u


@app.get("/api/img")
def img_proxy(u: str):
    """브라우저가 직접 못 여는 사진을 서버가 대신 받아서 전달 (허용된 사이트만)"""
    u = norm_img(u)
    pu = urllib.parse.urlparse(u)
    host = (pu.hostname or "").lower()
    if pu.scheme != "https" or not any(host == h or host.endswith("." + h) for h in IMG_HOSTS):
        raise HTTPException(400, "허용되지 않은 주소입니다.")
    hit = _img.get(u)
    if hit is None:
        try:
            with _opener.open(urllib.request.Request(u, headers=_UA), timeout=6) as r:
                ctype = r.headers.get("Content-Type", "")
                data = r.read(5_000_001)
        except Exception as e:
            print("이미지 프록시 실패:", type(e).__name__)
            raise HTTPException(502, "이미지를 불러올 수 없습니다.")
        if not ctype.startswith("image/") or len(data) > 5_000_000:
            raise HTTPException(502, "이미지가 아닙니다.")
        if len(_img) > 300:
            _img.pop(next(iter(_img)))
        hit = _img[u] = (ctype, data)
    return Response(hit[1], media_type=hit[0], headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/img_check")
def img_check(limit: int = 60):
    """팀 API가 내려주는 image_url 이 이 서버에서 실제로 열리는지 점검 (결과 요약 + 실패 목록)"""
    from concurrent.futures import ThreadPoolExecutor
    base = os.environ.get("TEAM_API", "http://127.0.0.1").rstrip("/")
    try:
        with urllib.request.urlopen(base + "/api/places/live", timeout=6) as r:
            items = json.load(r).get("items") or []
    except Exception as e:
        raise HTTPException(503, f"팀 API를 불러올 수 없습니다 ({type(e).__name__})")
    rows = [(i.get("area_cd"), i.get("area_nm"), i.get("image_url")) for i in items][: max(1, min(limit, 200))]

    def chk(t):
        cd, nm, u0 = t
        if not u0:
            return {"area_cd": cd, "area_nm": nm, "result": "empty", "url": ""}
        u = norm_img(u0)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=_UA), timeout=4) as r:
                ct = r.headers.get("Content-Type", "")
                r.read(512)
            res = "ok" if ct.startswith("image/") else f"not_image:{ct[:30]}"
        except urllib.error.HTTPError as e:
            res = f"http_{e.code}"
        except Exception as e:
            res = type(e).__name__
        return {"area_cd": cd, "area_nm": nm, "result": res, "url": u0}

    with ThreadPoolExecutor(8) as ex:
        out = list(ex.map(chk, rows))
    return {"checked": len(out), "http_urls": sum(1 for r in out if str(r["url"]).startswith("http://")),
            "summary": dict(Counter(r["result"] for r in out)), "bad": [r for r in out if r["result"] != "ok"][:30]}


@app.get("/api/transit_info")
def transit_info(codes: str):
    """장소별 주변 지하철역·버스정류장 개수 (동선의 이동 수단 비교용 추정에 사용)"""
    cs = [c for c in codes.split(",") if c][:12]
    if not cs:
        return {}
    docs = mongo_find("live", {"area_cd": {"$in": cs}}, {"_id": 0, "area_cd": 1, "subway": 1, "bus_stops": 1})
    return {d["area_cd"]: {"subway": len(d.get("subway") or []), "bus": len(d.get("bus_stops") or [])} for d in docs}
