import json
import math
import redis
from pymongo import MongoClient
from fastapi import APIRouter, HTTPException, Query
import config

router = APIRouter(prefix="/api/attractions", tags=["3. 명소 카드 · TourAPI (A3)"])


def _mongo():
    return MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=2000)


def _redis():
    return redis.Redis(**config.REDIS_CONF, socket_connect_timeout=2)


def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return int(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def _format_attraction(doc: dict, r_client) -> dict:
    nearest_cd = doc.get("nearest_area_cd")
    nearest_live = {}
    if nearest_cd:
        try:
            raw = r_client.get(f"latest:{nearest_cd}")
            if raw:
                nearest_live = json.loads(raw)
        except Exception:
            pass

    img_url = doc.get("image_url") or ""
    img_license = doc.get("image_license") or ""

    return {
        "kon_id": doc.get("kon_id"),
        "title": doc.get("title", ""),
        "address": doc.get("address", ""),
        "latitude": doc.get("latitude"),
        "longitude": doc.get("longitude"),
        "tags": doc.get("tags", []),
        "hours": doc.get("hours", ""),
        "closed": doc.get("closed", ""),
        "fee": doc.get("fee", ""),
        "tour_overview": doc.get("tour_overview") or "",
        "image_url": img_url,
        "image_license": img_license,
        "image_source": "한국관광공사" if img_url else None,
        "allow_image_transform": False if img_license == "Type3" else True,
        "nearest_area_cd": nearest_cd,
        "nearest_area_nm": nearest_live.get("area_nm") or doc.get("nearest_area_nm", ""),
        "nearest_congest_lvl": nearest_live.get("congest_lvl", "정보 없음"),
        "nearest_dist_m": doc.get("nearest_dist_m"),
        "within_1km": doc.get("within_1km", []),
    }


@router.get("/nearby")
def get_nearby_attractions(
    lat: float = Query(..., description="위도"),
    lng: float = Query(..., description="경도"),
    radius_m: int = Query(1500, ge=100, le=10000, description="반경(m)"),
    limit: int = Query(20, ge=1, le=100),
):
    """A3-2. 좌표 반경 내 주변 명소 카드 목록"""
    mc = _mongo()
    r = _redis()
    try:
        docs = list(mc[config.MONGO_DB]["attractions"].find({}, {"_id": 0}))
        matched = []
        for d in docs:
            alat, alng = d.get("latitude"), d.get("longitude")
            if alat is None or alng is None:
                continue
            dist = _haversine_m(lat, lng, float(alat), float(alng))
            if dist <= radius_m:
                item = _format_attraction(d, r)
                item["distance_m"] = dist
                matched.append(item)

        matched.sort(key=lambda x: x["distance_m"])
        return {"status": "ok", "count": len(matched[:limit]), "items": matched[:limit]}
    finally:
        mc.close()


@router.get("/{kon_id}")
def get_attraction_card(kon_id: str):
    """A3-1. 개별 명소 카드 상세 조회 (소개글 · 사진 · 한국관광공사 출처 · 인근 혼잡도)"""
    mc = _mongo()
    r = _redis()
    try:
        doc = mc[config.MONGO_DB]["attractions"].find_one({"kon_id": kon_id.strip()}, {"_id": 0})
        if not doc:
            raise HTTPException(status_code=404, detail=f"명소 카드를 찾을 수 없습니다: {kon_id}")
        return {"status": "ok", "attraction": _format_attraction(doc, r)}
    finally:
        mc.close()
