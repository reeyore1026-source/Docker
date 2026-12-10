import json
from datetime import datetime
import pymysql
import redis
from pymongo import MongoClient
from fastapi import APIRouter, Query
import config

router = APIRouter(tags=["4. 키워드별 세부 분석 (A7~A12: 혼잡도 · 연령 · 상권 · 날씨 · 기사)"])


def _maria():
    return pymysql.connect(**config.MARIADB_SLAVE, cursorclass=pymysql.cursors.DictCursor, connect_timeout=3)


def _mongo():
    return MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=2000)


def _redis():
    return redis.Redis(**config.REDIS_CONF, socket_connect_timeout=2)


def _score(ppltn) -> int:
    v = float(ppltn or 0)
    if v <= 0:
        return 20
    return max(10, min(98, int(round((v / 65000.0) * 100))))


@router.get("/api/places/{area_cd}/hourly")
def get_place_hourly(area_cd: str, days: int = Query(7, ge=1, le=90)):
    """A7. 시간대(0~23시)별 평균 인구·혼잡, 미래 예측 및 한산 시간 추천"""
    code = area_cd.strip().upper()
    cur_hour = datetime.now().hour
    conn = _maria()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT area_nm, hour,
                       ROUND(AVG(ppltn_mid), 0) AS avg_ppltn,
                       COUNT(DISTINCT DATE(ts)) AS sample_days
                FROM city_structured
                WHERE area_cd = %s AND ts >= DATE_SUB(NOW(), INTERVAL %s DAY)
                GROUP BY area_nm, hour
                ORDER BY hour ASC
            """, (code, days))
            rows = cur.fetchall()
    finally:
        conn.close()

    area_nm = rows[0]["area_nm"] if rows else code
    sample_days = max((int(r["sample_days"] or 1) for r in rows), default=0)
    hourly_map = {int(r["hour"]): {"avg_ppltn": int(r["avg_ppltn"] or 0), "score": _score(r["avg_ppltn"]), "is_forecast": False} for r in rows}

    # Redis 최신 예측 배열(fcst) 반영
    try:
        raw = _redis().get(f"latest:{code}")
        if raw:
            for f in json.loads(raw).get("fcst", []):
                ft = str(f.get("time") or f.get("fcst_time") or "")
                if len(ft) >= 13 and ft[11:13].isdigit():
                    fh = int(ft[11:13])
                    if fh > cur_hour:
                        f_mid = int(f.get("mid") or (float(f.get("ppltn_min", 0)) + float(f.get("ppltn_max", 0))) / 2)
                        if f_mid > 0:
                            hourly_map[fh] = {"avg_ppltn": f_mid, "score": _score(f_mid), "is_forecast": True}
    except Exception:
        pass

    hourly = [{"hour": h, **hourly_map[h]} for h in sorted(hourly_map.keys())]
    quiet_hours = sorted([h for h in hourly if 9 <= h["hour"] <= 21], key=lambda x: x["score"])[:3]

    return {
        "status": "ok",
        "area_cd": code,
        "area_nm": area_nm,
        "sample_days": sample_days,
        "quiet_hours": quiet_hours,
        "hourly": hourly,
    }


@router.get("/api/places/{area_cd}/weekday")
def get_weekday_weekend(area_cd: str):
    """A8. 평일 vs 주말 시간대별 혼잡 차이 및 혼잡 해소 시각"""
    code = area_cd.strip().upper()
    conn = _maria()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT area_nm, is_weekend, hour, ROUND(AVG(ppltn_mid), 0) AS avg_ppltn
                FROM city_structured
                WHERE area_cd = %s AND hour BETWEEN 8 AND 23
                GROUP BY area_nm, is_weekend, hour
                ORDER BY hour ASC
            """, (code,))
            rows = cur.fetchall()
    finally:
        conn.close()

    area_nm = rows[0]["area_nm"] if rows else code
    wk = {h: 25 for h in range(8, 24)}
    we = {h: 30 for h in range(8, 24)}
    for r in rows:
        sc = _score(r["avg_ppltn"])
        if int(r["is_weekend"] or 0) == 1:
            we[int(r["hour"])] = sc
        else:
            wk[int(r["hour"])] = sc

    def summarize(m: dict):
        pk_h = max(m, key=lambda k: m[k])
        rx_h = next((h for h in range(pk_h + 1, 24) if m[h] < 55), 21)
        return {"peak_hour": pk_h, "peak_score": m[pk_h], "relax_hour": rx_h}

    return {
        "status": "ok",
        "area_cd": code,
        "area_nm": area_nm,
        "threshold": 55,
        "weekday_summary": summarize(wk),
        "weekend_summary": summarize(we),
        "series": [{"hour": h, "weekday": wk[h], "weekend": we[h]} for h in range(8, 24)],
    }


@router.get("/api/places/{area_cd}/transport")
def get_transport_sync(area_cd: str):
    """혼잡도와 지하철 · 버스 · 따릉이 승하차 동조 추이"""
    code = area_cd.strip().upper()
    conn = _maria()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT area_nm, hour,
                       ROUND(AVG(ppltn_mid), 0) AS avg_ppltn,
                       ROUND(AVG(sub_5wthn_gton_max + sub_5wthn_gtoff_max), 0) AS avg_sub,
                       ROUND(AVG(bus_5wthn_gton_max + bus_5wthn_gtoff_max), 0) AS avg_bus,
                       ROUND(AVG(sbike_parking_sum), 0) AS avg_sbike
                FROM city_structured
                WHERE area_cd = %s AND hour BETWEEN 8 AND 23
                GROUP BY area_nm, hour
                ORDER BY hour ASC
            """, (code,))
            rows = cur.fetchall()
    finally:
        conn.close()

    area_nm = rows[0]["area_nm"] if rows else code
    max_sub = max((float(r["avg_sub"] or 1) for r in rows), default=1)
    max_bus = max((float(r["avg_bus"] or 1) for r in rows), default=1)
    series = [
        {
            "hour": int(r["hour"]),
            "congestion_score": _score(r["avg_ppltn"]),
            "subway_index": int(round((float(r["avg_sub"] or 0) / max_sub) * 90)),
            "bus_index": int(round((float(r["avg_bus"] or 0) / max_bus) * 75)),
            "sbike_count": int(r["avg_sbike"] or 0),
        }
        for r in rows
    ]
    return {"status": "ok", "area_cd": code, "area_nm": area_nm, "series": series}


@router.get("/api/places/{area_cd}/age")
def get_place_age_distribution(area_cd: str):
    """A9-1. 특정 명소의 체류 인구 성별 · 연령대 구성"""
    code = area_cd.strip().upper()
    conn = _maria()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT area_nm,
                       ROUND(AVG(male_rate), 1) AS male_rate,
                       ROUND(AVG(female_rate), 1) AS female_rate,
                       ROUND(AVG(rate_10), 1) AS rate_10,
                       ROUND(AVG(rate_20), 1) AS rate_20,
                       ROUND(AVG(rate_30), 1) AS rate_30,
                       ROUND(AVG(rate_40), 1) AS rate_40,
                       ROUND(AVG(rate_50 + rate_60 + rate_70), 1) AS rate_50plus
                FROM city_structured
                WHERE area_cd = %s
                GROUP BY area_nm
            """, (code,))
            row = cur.fetchone()
    finally:
        conn.close()

    return {"status": "ok", "area_cd": code, "demographics": row or {}}


@router.get("/api/rankings/age")
def get_age_ranking(
    group: str = Query("20", pattern="^(10|20|30|40|50plus)$", description="연령대 (10, 20, 30, 40, 50plus)"),
    limit: int = Query(10, ge=1, le=50),
):
    """A9-2. 연령대별 인기 명소 순위"""
    rate_expr = "(rate_50 + rate_60 + rate_70)" if group == "50plus" else f"rate_{group}"
    conn = _maria()
    try:
        with conn.cursor() as cur:
            cur.execute(f"""
                SELECT area_cd, area_nm, category,
                       ROUND(AVG(ppltn_mid * ({rate_expr} / 100)), 0) AS est_age_ppltn,
                       ROUND(AVG({rate_expr}), 1) AS age_rate
                FROM city_structured
                GROUP BY area_cd, area_nm, category
                ORDER BY est_age_ppltn DESC
                LIMIT %s
            """, (limit,))
            rows = cur.fetchall()
    finally:
        conn.close()

    max_v = max((float(r["est_age_ppltn"] or 1) for r in rows), default=1)
    items = []
    for idx, r in enumerate(rows, start=1):
        v = float(r["est_age_ppltn"] or 0)
        items.append({
            "rank": idx,
            "area_cd": r["area_cd"],
            "area_nm": r["area_nm"],
            "category": r["category"],
            "score": max(15, min(98, int(round((v / max_v) * 94)))),
            "age_rate": r["age_rate"],
            "est_age_ppltn": int(v),
        })
    return {"status": "ok", "age_group": group, "items": items}


@router.get("/api/places/{area_cd}/commerce")
def get_place_commerce(area_cd: str):
    """A10. 상권 업종별 소비 비중 (82곳만 데이터 존재, 나머지 null)"""
    code = area_cd.strip().upper()
    mc = _mongo()
    try:
        doc = mc[config.MONGO_DB]["live"].find_one({"area_cd": code}, {"_id": 0, "area_nm": 1, "cmrcl_rsb": 1})
    finally:
        mc.close()

    if not doc or not doc.get("cmrcl_rsb"):
        return {
            "status": "ok",
            "area_cd": code,
            "area_nm": doc.get("area_nm", code) if doc else code,
            "has_commerce_data": False,
            "items": None,
        }

    agg = {}
    for item in doc["cmrcl_rsb"]:
        cat = item.get("mid") or item.get("lrg") or "기타"
        cnt = float(item.get("cnt") or 1)
        agg[cat] = agg.get(cat, 0.0) + cnt

    total = sum(agg.values()) or 1.0
    sorted_cats = sorted(agg.items(), key=lambda x: x[1], reverse=True)
    top5 = sorted_cats[:5]
    etc_sum = sum(v for _, v in sorted_cats[5:])
    if etc_sum > 0:
        top5.append(("기타", etc_sum))

    items = [{"category": k, "ratio_pct": int(round((v / total) * 100))} for k, v in top5]
    return {
        "status": "ok",
        "area_cd": code,
        "area_nm": doc.get("area_nm", code),
        "has_commerce_data": True,
        "items": items,
    }


@router.get("/api/analysis/weather-congestion")
def get_weather_congestion():
    """A11. 기상 조건별 실외 명소 vs 실내 명소 평균 혼잡 비교"""
    conn = _maria()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    CASE
                        WHEN precpt_type LIKE '%%비%%' THEN '비'
                        WHEN precpt_type LIKE '%%눈%%' THEN '눈'
                        WHEN temp >= 30 THEN '폭염'
                        WHEN temp <= 0 THEN '한파'
                        WHEN pm10_index IN ('나쁨', '매우나쁨') OR pm25_index IN ('나쁨', '매우나쁨') THEN '미세먼지 나쁨'
                        ELSE '맑음'
                    END AS weather_label,
                    CASE
                        WHEN category IN ('공원', '고궁·문화유산') THEN 'outdoor'
                        ELSE 'indoor'
                    END AS space_type,
                    ROUND(AVG(ppltn_mid), 0) AS avg_ppltn
                FROM city_structured
                GROUP BY weather_label, space_type
            """)
            rows = cur.fetchall()
    finally:
        conn.close()

    labels = ["맑음", "흐림", "비", "눈", "폭염", "한파", "미세먼지 나쁨"]
    data_map = {k: {"outdoor": None, "indoor": None} for k in labels}
    for r in rows:
        lbl = r["weather_label"]
        if lbl in data_map:
            data_map[lbl][r["space_type"]] = _score(r["avg_ppltn"])

    items = [{"weather": lbl, **data_map[lbl]} for lbl in labels]
    return {"status": "ok", "items": items}


@router.get("/api/places/{area_cd}/articles")
def get_place_articles(area_cd: str, limit: int = Query(10, ge=1, le=30)):
    """A12. 특정 명소가 언급된 Visit Seoul 기사 및 키워드 (본문 제외)"""
    code = area_cd.strip().upper()
    mc = _mongo()
    try:
        docs = list(
            mc[config.MONGO_DB]["articles"].find(
                {"mentioned_places.area_cd": code},
                {"_id": 0, "content": 0},
            ).limit(limit)
        )
    finally:
        mc.close()

    return {"status": "ok", "area_cd": code, "count": len(docs), "articles": docs}
