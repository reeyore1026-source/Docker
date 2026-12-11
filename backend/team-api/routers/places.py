import json
from typing import Optional
import pymysql
import redis
from pymongo import MongoClient
from elasticsearch import Elasticsearch
from fastapi import APIRouter, HTTPException, Query
import config

router = APIRouter(tags=["2. 명소 현황 · 상세 · 검색 · 메인 (A1, A2, A6)"])


def _redis():
    return redis.Redis(**config.REDIS_CONF, socket_connect_timeout=2)


def _mongo():
    return MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=2000)


def _es():
    return Elasticsearch(config.ES_URL, basic_auth=config.ES_AUTH, sniff_on_start=False, request_timeout=2)


def _score(ppltn) -> int:
    try:
        v = float(ppltn or 0)
    except Exception:
        return 20
    if v <= 0:
        return 20
    return max(10, min(98, int(round((v / 65000.0) * 100))))


def _latest(code: str) -> dict:
    """인구·날씨 최신값. live 컬렉션에는 없어서 Redis(latest:POI)와 MariaDB 에서 읽는다. 실패하면 있는 것만 돌려준다."""
    data = {}
    try:
        raw = _redis().get(f"latest:{code}")
        if raw:
            data = json.loads(raw)
    except Exception:
        pass
    try:
        conn = pymysql.connect(**config.MARIADB_SLAVE, cursorclass=pymysql.cursors.DictCursor, connect_timeout=3)
        try:
            with conn.cursor() as cur:
                # 체감온도(sensible_temp)는 파이프라인 데이터에 없다
                cur.execute("SELECT precipitation, pm10_index, pm25_index FROM city_structured "
                            "WHERE area_cd = %s ORDER BY ts DESC LIMIT 1", (code,))
                data.update(cur.fetchone() or {})
        finally:
            conn.close()
    except Exception:
        pass
    return data


@router.get("/api/places/live")
def get_live_places(
    category: Optional[str] = Query(None, description="테마/분류 필터 (고궁, 공원, 발달상권, 인구밀집지역, 관광특구)"),
    level: Optional[str] = Query(None, description="혼잡 단계 필터 (여유, 보통, 약간 붐빔, 붐빔)"),
    quiet_only: bool = Query(False, description="여유·보통 명소만 조회"),
    sort_by: str = Query("default", pattern="^(default|busy|quiet)$", description="정렬 (default, busy, quiet)"),
    limit: Optional[int] = Query(None, ge=1, le=150),
):
    """A1. 121곳 현재 혼잡 목록 (지도 보기 · 테마별 소개 · 우측 사이드바 TOP5 통합)"""
    mc = _mongo()
    try:
        q = {"category": {"$regex": category}} if category else {}
        places = list(mc[config.MONGO_DB]["places"].find(q, {"_id": 0}))
    finally:
        mc.close()

    r = _redis()
    keys = [f"latest:{p['area_cd']}" for p in places]
    raw_vals = r.mget(keys) if keys else []

    items = []
    for p, raw in zip(places, raw_vals):
        loc = p.get("location", {})
        coords = loc.get("coordinates", [None, None]) if isinstance(loc, dict) else [None, None]
        lng = p.get("lng") if p.get("lng") is not None else coords[0]
        lat = p.get("lat") if p.get("lat") is not None else coords[1]

        if raw:
            live = json.loads(raw)
            congest_lvl = live.get("congest_lvl") or "보통"
            congest_lvl_no = live.get("congest_lvl_no", 2)
            ppltn_min = live.get("ppltn_min", 0)
            ppltn_max = live.get("ppltn_max", 0)
            ppltn_mid = live.get("ppltn_mid", 0)
            ts = live.get("ts") or ""
            temp = live.get("temp")
        else:
            congest_lvl = "정보 없음"
            congest_lvl_no = 0
            ppltn_min = None
            ppltn_max = None
            ppltn_mid = 0
            ts = None
            temp = None

        if level and congest_lvl != level:
            continue
        if quiet_only and congest_lvl not in ("여유", "보통"):
            continue

        items.append({
            "area_cd": p.get("area_cd"),
            "area_nm": p.get("area_nm"),
            "gu": p.get("gu", ""),
            "category": p.get("category", ""),
            "lat": lat,
            "lng": lng,
            "congest_lvl": congest_lvl,
            "congest_lvl_no": congest_lvl_no,
            "score": _score(ppltn_mid) if raw else None,
            "ppltn_min": ppltn_min,
            "ppltn_max": ppltn_max,
            "ppltn_mid": ppltn_mid if raw else None,
            "temp": temp,
            "ts": ts,
        })

    if sort_by == "busy":
        items = [x for x in items if x["congest_lvl"] != "정보 없음"]
        items.sort(key=lambda x: (x["congest_lvl_no"], x["ppltn_mid"] or 0), reverse=True)
    elif sort_by == "quiet":
        items.sort(key=lambda x: (x["congest_lvl_no"] if x["congest_lvl_no"] > 0 else 9, x["ppltn_mid"] or 0))

    if limit:
        items = items[:limit]

    return {"status": "ok", "count": len(items), "items": items}


@router.get("/api/places/{area_cd}")
def get_place_detail(area_cd: str):
    """A2. 한 장소의 현재 상세 정보 (인구 · 혼잡 · 날씨 · 교통 승하차 · 분류 · 상권 82곳)"""
    code = area_cd.strip().upper()
    mc = _mongo()
    try:
        db = mc[config.MONGO_DB]
        place = db["places"].find_one({"area_cd": code}, {"_id": 0})
        live = db["live"].find_one({"area_cd": code}, {"_id": 0})
    finally:
        mc.close()

    if not place and not live:
        raise HTTPException(status_code=404, detail=f"존재하지 않는 장소 코드입니다: {code}")

    place = place or {}
    live = {**(live or {}), **_latest(code)}
    loc = place.get("location", {})
    coords = loc.get("coordinates", [None, None]) if isinstance(loc, dict) else [None, None]
    commerce = live.get("cmrcl_rsb") if live.get("cmrcl_rsb") else None

    return {
        "status": "ok",
        "area_cd": code,
        "area_nm": live.get("area_nm") or place.get("area_nm") or code,
        "gu": place.get("gu", ""),
        "category": live.get("category") or place.get("category", ""),
        "lat": place.get("lat") if place.get("lat") is not None else coords[1],
        "lng": place.get("lng") if place.get("lng") is not None else coords[0],
        "ts": live.get("ts", ""),
        "population": {
            "congest_lvl": live.get("congest_lvl", "정보 없음"),
            "congest_lvl_no": live.get("congest_lvl_no", 0),
            "congest_msg": live.get("congest_msg", ""),
            "ppltn_min": live.get("ppltn_min"),
            "ppltn_max": live.get("ppltn_max"),
            "ppltn_mid": live.get("ppltn_mid"),
            "male_rate": live.get("male_rate"),
            "female_rate": live.get("female_rate"),
        },
        "weather": {
            "temp": live.get("temp"),
            "sensible_temp": live.get("sensible_temp"),
            "precpt_type": live.get("precpt_type"),
            "precipitation": live.get("precipitation"),
            "pm10_index": live.get("pm10_index"),
            "pm25_index": live.get("pm25_index"),
        },
        "transport": {
            "subway": live.get("subway", []),
            "bus": live.get("bus_stops", []),
            "sbike": live.get("sbike", []),
        },
        "commerce": commerce,
    }


@router.get("/api/search")
def search_places(q: str = Query(..., min_length=1, description="검색어 (예: 경복궁, 홍대)")):
    """A6. Elasticsearch city.search 기반 이름 · 지역 검색"""
    keyword = q.strip()
    try:
        es = _es()
        res = es.search(
            index="city.search",
            size=20,
            query={
                "bool": {
                    "should": [
                        {"wildcard": {"area_nm": f"*{keyword}*"}},
                        {"match": {"area_nm": keyword}},
                        {"match": {"category": keyword}},
                        {"match": {"gu": keyword}},
                    ]
                }
            },
        )
        hits = [h["_source"] for h in res.get("hits", {}).get("hits", [])]
        if hits:
            return {"status": "ok", "source": "elasticsearch", "count": len(hits), "items": hits}
    except Exception:
        pass

    mc = _mongo()
    try:
        docs = list(
            mc[config.MONGO_DB]["places"].find(
                {"$or": [{"area_nm": {"$regex": keyword}}, {"gu": {"$regex": keyword}}, {"category": {"$regex": keyword}}]},
                {"_id": 0},
            ).limit(20)
        )
        return {"status": "ok", "source": "mongodb", "count": len(docs), "items": docs}
    finally:
        mc.close()


@router.get("/api/portal/main-feed")
def get_main_feed():
    """메인 페이지용 서울 UPCOMING 행사 · 기사 · 추천 명소 카드 피드"""
    mc = _mongo()
    try:
        db = mc[config.MONGO_DB]
        events = list(db["events"].find({}, {"_id": 0}).sort("start_date", -1).limit(6))
        articles = list(db["articles"].find({}, {"_id": 0, "content": 0}).limit(6))
        attractions = list(db["attractions"].find({"image_url": {"$nin": [None, ""]}}, {"_id": 0}).limit(6))
    finally:
        mc.close()

    # 행사 데이터에는 name 만 있고 화면은 title 을 읽는다
    for e in events:
        e.setdefault("title", e.get("name"))

    return {
        "status": "ok",
        "upcoming_events": events,
        "articles": articles,
        "featured_attractions": attractions,
    }
