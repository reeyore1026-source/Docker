import json
import math
from typing import List, Optional
import pymysql
import redis
from pymongo import MongoClient
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
import config
from routers.auth import ensure_users_table, get_current_user

router = APIRouter(tags=["6. 마이페이지 관심 명소 · 나만의 동선 (A4)"])

def _ensure_bookmarks_table():
    ensure_users_table()
    conn = pymysql.connect(**config.MARIADB_MASTER, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_bookmarks (
                    bookmark_id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    area_cd VARCHAR(20) NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY uq_user_area (user_id, area_cd)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
    finally:
        conn.close()

def _make_tip(area_nm: str, category: str, weather_text: str, congest_lvl: str) -> str:
    if "비" in weather_text or "눈" in weather_text:
        return "실내 위주 관람 · 카페 추천"
    if "경복궁" in area_nm:
        return "맑음 · 경복궁 돌담길 산책 추천"
    if "서촌" in area_nm or "북촌" in area_nm:
        return "골목 산책 · 갤러리 투어 최적"
    if "성수" in area_nm:
        return "서울숲 공원 산책 + 팝업 투어"
    if "한강" in area_nm or "공원" in category:
        return "강바람 · 피크닉 · 자전거 추천"
    if "고궁" in category or "문화유산" in category:
        return "맑음 · 고궁 관람 및 산책 추천"
    if "발달상권" in category or "관광특구" in category:
        return "실내외 카페 · 공연 · 맛집 밀집"
    return f"현재 혼잡도 '{congest_lvl}' 상태"

def _resolve_area_codes(raw_inputs: List[str]) -> List[str]:
    if not raw_inputs:
        return []
    name_to_code = {}
    try:
        mc = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=2000)
        for doc in mc[config.MONGO_DB]["places"].find({}, {"_id": 0, "area_cd": 1, "area_nm": 1}):
            if doc.get("area_nm") and doc.get("area_cd"):
                name_to_code[doc["area_nm"].strip()] = doc["area_cd"].strip().upper()
        mc.close()
    except Exception:
        pass

    resolved = []
    for item in raw_inputs:
        val = item.strip()
        if not val:
            continue
        upper_val = val.upper()
        if upper_val.startswith("POI"):
            code = upper_val
        else:
            code = name_to_code.get(val)
            if not code:
                for nm, cd in name_to_code.items():
                    if val in nm or nm in val:
                        code = cd
                        break
        if code and code not in resolved:
            resolved.append(code)
    return resolved

def _enrich_spots(area_codes: List[str]) -> List[dict]:
    if not area_codes:
        return []
    places_map = {}
    try:
        mc = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=2000)
        for doc in mc[config.MONGO_DB]["places"].find({"area_cd": {"$in": area_codes}}, {"_id": 0}):
            places_map[doc["area_cd"]] = doc
        mc.close()
    except Exception:
        pass

    r = redis.Redis(**config.REDIS_CONF, socket_connect_timeout=2)
    result = []
    for code in area_codes:
        live = {}
        try:
            raw = r.get(f"latest:{code}")
            if raw:
                live = json.loads(raw)
        except Exception:
            pass

        meta = places_map.get(code, {})
        loc = meta.get("location", {})
        coords = loc.get("coordinates", [None, None]) if isinstance(loc, dict) else [None, None]
        area_nm = live.get("area_nm") or meta.get("area_nm") or code
        category = live.get("category") or meta.get("category", "")
        congest_lvl = live.get("congest_lvl", "보통")
        temp = live.get("temp")
        weather_text = f"맑음 ({temp}°C)" if temp is not None else "맑음"

        result.append({
            "area_cd": code,
            "area_nm": area_nm,
            "gu": meta.get("gu", ""),
            "category": category,
            "congest_lvl": congest_lvl,
            "congest_lvl_no": live.get("congest_lvl_no", 2),
            "ppltn_mid": live.get("ppltn_mid", 0),
            "weather": weather_text,
            "tip": _make_tip(area_nm, category, weather_text, congest_lvl),
            "lng": meta.get("lng") if meta.get("lng") is not None else coords[0],
            "lat": meta.get("lat") if meta.get("lat") is not None else coords[1],
        })
    return result

class BookmarkToggleRequest(BaseModel):
    area_cd: str = Field(..., examples=["POI008"])

class RouteRecommendRequest(BaseModel):
    area_codes: Optional[List[str]] = Field(None, examples=[["POI008", "POI067", "POI054"]])

@router.get("/api/users/bookmarks")
def get_my_bookmarks(authorization: Optional[str] = Header(None)):
    """내 관심 명소 목록 조회"""
    user = get_current_user(authorization)
    _ensure_bookmarks_table()
    conn = pymysql.connect(**config.MARIADB_MASTER, cursorclass=pymysql.cursors.DictCursor)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT area_cd FROM user_bookmarks WHERE user_id = %s ORDER BY bookmark_id ASC",
                (user["user_id"],),
            )
            codes = [row["area_cd"] for row in cur.fetchall()]
    finally:
        conn.close()

    spots = _enrich_spots(codes)
    return {"status": "ok", "count": len(spots), "selected_codes": codes, "bookmarks": spots}

@router.post("/api/users/bookmarks/toggle")
def toggle_bookmark(req: BookmarkToggleRequest, authorization: Optional[str] = Header(None)):
    """관심 명소 추가/해제 토글"""
    user = get_current_user(authorization)
    _ensure_bookmarks_table()
    resolved = _resolve_area_codes([req.area_cd])
    code = resolved[0] if resolved else req.area_cd.strip().upper()

    conn = pymysql.connect(**config.MARIADB_MASTER, cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT bookmark_id FROM user_bookmarks WHERE user_id = %s AND area_cd = %s",
                (user["user_id"], code),
            )
            exists = cur.fetchone()
            if exists:
                cur.execute("DELETE FROM user_bookmarks WHERE bookmark_id = %s", (exists["bookmark_id"],))
                action = "removed"
            else:
                cur.execute("INSERT INTO user_bookmarks (user_id, area_cd) VALUES (%s, %s)", (user["user_id"], code))
                action = "added"

            cur.execute(
                "SELECT area_cd FROM user_bookmarks WHERE user_id = %s ORDER BY bookmark_id ASC",
                (user["user_id"],),
            )
            codes = [row["area_cd"] for row in cur.fetchall()]
    finally:
        conn.close()

    spots = _enrich_spots(codes)
    return {"status": "ok", "action": action, "area_cd": code, "count": len(spots), "selected_codes": codes, "bookmarks": spots}

def _haversine_km(lat1, lng1, lat2, lng2) -> float:
    if None in (lat1, lng1, lat2, lng2):
        return 3.0
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)

@router.post("/api/route-recommend")
def recommend_my_course(req: RouteRecommendRequest, authorization: Optional[str] = Header(None)):
    """A4. 나만의 서울 동선 추천 (방문 순서 + 코스별 예상 이동시간 + 누적 시간 + 코멘트)"""
    codes = _resolve_area_codes(req.area_codes or [])
    if not codes and authorization:
        user = get_current_user(authorization)
        _ensure_bookmarks_table()
        conn = pymysql.connect(**config.MARIADB_MASTER, cursorclass=pymysql.cursors.DictCursor)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT area_cd FROM user_bookmarks WHERE user_id = %s ORDER BY bookmark_id ASC",
                    (user["user_id"],),
                )
                codes = [row["area_cd"] for row in cur.fetchall()]
        finally:
            conn.close()

    if len(codes) < 2:
        raise HTTPException(status_code=400, detail="동선 추천을 위해 명소를 2개 이상 선택해 주세요.")

    spots = _enrich_spots(codes)
    remaining = sorted(spots, key=lambda x: (x["congest_lvl_no"], x["ppltn_mid"]))
    ordered = [remaining.pop(0)]
    ordered[0]["dist_from_prev_km"] = 0.0
    ordered[0]["travel_minutes"] = 0

    total_minutes = 0
    while remaining:
        cur = ordered[-1]
        remaining.sort(
            key=lambda x: (
                _haversine_km(cur["lat"], cur["lng"], x["lat"], x["lng"]),
                x["congest_lvl_no"],
            )
        )
        nxt = remaining.pop(0)
        dist_km = _haversine_km(cur["lat"], cur["lng"], nxt["lat"], nxt["lng"])
        mins = max(5, round(8 + dist_km * 3))
        nxt["dist_from_prev_km"] = dist_km
        nxt["travel_minutes"] = mins
        total_minutes += mins
        ordered.append(nxt)

    for idx, item in enumerate(ordered, start=1):
        item["step"] = idx
        item["course_label"] = f"{idx}코스"

    return {
        "status": "ok",
        "total_spots": len(ordered),
        "total_travel_minutes": total_minutes,
        "summary_text": f"총 {len(ordered)}개 명소 연결 · 예상 누적 이동시간 약 {total_minutes}분",
        "course": ordered,
    }
