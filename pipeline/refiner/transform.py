"""정제 변환 함수 모음 (Kafka 없이 단독 테스트 가능)."""
import hashlib
import json
import math
import re
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
LVL_NO = {"여유": 1, "보통": 2, "약간 붐빔": 3, "붐빔": 4}
TS_TYPE = {"type": "int64", "name": "org.apache.kafka.connect.data.Timestamp", "version": 1}


# ---------- 값 변환 ----------
def blank(v):
    return v is None or (isinstance(v, str) and v.strip() in ("", "null", "-"))


def to_int(v):
    if blank(v):
        return None
    try:
        return int(round(float(str(v).replace(",", ""))))
    except ValueError:
        return None


def to_float(v):
    if blank(v):
        return None
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def to_str(v):
    return None if blank(v) else str(v)


def mid_of(a, b):
    if a is None or b is None:
        return None
    return (a + b) / 2.0


def first(x):
    """리스트면 첫 요소, 딕셔너리면 그대로, 없으면 빈 딕셔너리."""
    if isinstance(x, list):
        return x[0] if x and isinstance(x[0], dict) else {}
    return x if isinstance(x, dict) else {}


def as_list(x):
    return x if isinstance(x, list) else []


def parse_kst(s, fmt="%Y-%m-%d %H:%M"):
    if blank(s):
        return None
    try:
        return datetime.strptime(str(s).strip(), fmt).replace(tzinfo=KST)
    except ValueError:
        return None


def epoch_ms(dt):
    return int(dt.timestamp() * 1000) if dt else None


def iso(dt):
    return dt.isoformat() if dt else None


def point(x, y):
    x, y = to_float(x), to_float(y)
    if x is None or y is None:
        return None
    return {"type": "Point", "coordinates": [x, y]}


def unwrap(raw):
    """citydata.raw 메시지에서 CITYDATA 딕셔너리를 꺼낸다 (전체 응답/CITYDATA 단독 둘 다 허용)."""
    if isinstance(raw, dict) and "CITYDATA" in raw:
        raw = raw["CITYDATA"]
    d = first(raw)
    if not d.get("AREA_CD"):
        raise ValueError("AREA_CD 없음")
    return d


# ---------- 장소(121곳) ----------
def parse_place_row(row):
    return {
        "area_cd": row["area_cd"],
        "area_nm": row.get("area_nm"),
        "category": row.get("category"),
        "lng": to_float(row.get("lng")),
        "lat": to_float(row.get("lat")),
    }


def haversine_m(lat1, lng1, lat2, lng2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# ---------- city.structured : 와이드 1행 ----------
def _build_columns():
    cols = [("area_cd", "string"), ("area_nm", "string"), ("category", "string"),
            ("ts", "ts"), ("weekday", "int32"), ("hour", "int32"), ("is_weekend", "int32"),
            ("congest_lvl", "string"), ("congest_lvl_no", "int32"),
            ("ppltn_min", "int64"), ("ppltn_max", "int64"), ("ppltn_mid", "double"),
            ("male_rate", "double"), ("female_rate", "double")]
    cols += [("rate_%d" % a, "double") for a in range(0, 80, 10)]
    cols += [("resnt_rate", "double"), ("non_resnt_rate", "double"),
             ("replace_yn", "string"), ("fcst_yn", "string"),
             ("temp", "double"), ("max_temp", "double"), ("min_temp", "double"),
             ("humidity", "int32"), ("wind_dirct", "string"), ("wind_spd", "double"),
             ("precipitation", "string"), ("precpt_type", "string"), ("uv_index", "int32"),
             ("pm25", "int32"), ("pm25_index", "string"), ("pm10", "int32"), ("pm10_index", "string"),
             ("air_idx", "string"), ("air_idx_mvl", "double")]
    for kind in ("sub", "bus"):
        for p in ("acml", "30wthn", "10wthn", "5wthn"):
            for d in ("gton", "gtoff"):
                for m in ("min", "max"):
                    cols.append(("%s_%s_%s_%s" % (kind, p, d, m), "int64"))
        cols.append(("%s_stn_cnt" % kind, "int32"))
    cols += [("cmrcl_lvl", "string"), ("cmrcl_cnt", "int64"),
             ("cmrcl_amt_min", "int64"), ("cmrcl_amt_max", "int64"),
             ("cmrcl_male_rate", "double"), ("cmrcl_female_rate", "double")]
    cols += [("cmrcl_%d_rate" % a, "double") for a in range(10, 70, 10)]
    cols += [("cmrcl_personal_rate", "double"), ("cmrcl_corporation_rate", "double"),
             ("road_idx", "string"), ("road_spd", "double"),
             ("sbike_spot_cnt", "int32"), ("sbike_parking_sum", "int32"), ("sbike_rack_sum", "int32"),
             ("prk_cnt", "int32"), ("prk_cpcty_sum", "int32"), ("prk_cur_sum", "int32"),
             ("prk_realtime_cnt", "int32"), ("event_cnt", "int32")]
    return cols


COLUMNS = _build_columns()


def _schema(name, cols):
    fields = []
    for fname, ftype in cols:
        if ftype == "ts":
            f = dict(TS_TYPE)
        else:
            f = {"type": ftype}
        f["optional"] = True
        f["field"] = fname
        fields.append(f)
    return {"type": "struct", "fields": fields, "optional": False, "name": name}


STRUCTURED_SCHEMA = _schema("city_structured", COLUMNS)


def _common(d, places):
    """모든 출력에 공통으로 쓰는 값."""
    pop = first(d.get("LIVE_PPLTN_STTS"))
    area_cd = d["AREA_CD"]
    pl = places.get(area_cd) or {}
    dt = parse_kst(pop.get("PPLTN_TIME"))
    return {
        "area_cd": area_cd,
        "area_nm": d.get("AREA_NM") or pl.get("area_nm"),
        "category": pl.get("category"),
        "dt": dt,
        "pop": pop,
        "place": pl,
    }


def build_structured(d, places):
    c = _common(d, places)
    pop, dt = c["pop"], c["dt"]
    if dt is None:
        raise ValueError("PPLTN_TIME 해석 실패: %r" % pop.get("PPLTN_TIME"))
    row = {"area_cd": c["area_cd"], "area_nm": c["area_nm"], "category": c["category"],
           "ts": epoch_ms(dt), "weekday": dt.weekday(), "hour": dt.hour,
           "is_weekend": 1 if dt.weekday() >= 5 else 0}
    lvl = to_str(pop.get("AREA_CONGEST_LVL"))
    pmin, pmax = to_int(pop.get("AREA_PPLTN_MIN")), to_int(pop.get("AREA_PPLTN_MAX"))
    row.update({"congest_lvl": lvl, "congest_lvl_no": LVL_NO.get(lvl),
                "ppltn_min": pmin, "ppltn_max": pmax, "ppltn_mid": mid_of(pmin, pmax),
                "male_rate": to_float(pop.get("MALE_PPLTN_RATE")),
                "female_rate": to_float(pop.get("FEMALE_PPLTN_RATE"))})
    for a in range(0, 80, 10):
        row["rate_%d" % a] = to_float(pop.get("PPLTN_RATE_%d" % a))
    row.update({"resnt_rate": to_float(pop.get("RESNT_PPLTN_RATE")),
                "non_resnt_rate": to_float(pop.get("NON_RESNT_PPLTN_RATE")),
                "replace_yn": to_str(pop.get("REPLACE_YN")), "fcst_yn": to_str(pop.get("FCST_YN"))})
    w = first(d.get("WEATHER_STTS"))
    row.update({"temp": to_float(w.get("TEMP")), "max_temp": to_float(w.get("MAX_TEMP")),
                "min_temp": to_float(w.get("MIN_TEMP")), "humidity": to_int(w.get("HUMIDITY")),
                "wind_dirct": to_str(w.get("WIND_DIRCT")), "wind_spd": to_float(w.get("WIND_SPD")),
                "precipitation": to_str(w.get("PRECIPITATION")), "precpt_type": to_str(w.get("PRECPT_TYPE")),
                "uv_index": to_int(w.get("UV_INDEX")), "pm25": to_int(w.get("PM25")),
                "pm25_index": to_str(w.get("PM25_INDEX")), "pm10": to_int(w.get("PM10")),
                "pm10_index": to_str(w.get("PM10_INDEX")), "air_idx": to_str(w.get("AIR_IDX")),
                "air_idx_mvl": to_float(w.get("AIR_IDX_MVL"))})
    for kind, block in (("sub", first(d.get("LIVE_SUB_PPLTN"))), ("bus", first(d.get("LIVE_BUS_PPLTN")))):
        for p in ("acml", "30wthn", "10wthn", "5wthn"):
            for g in ("gton", "gtoff"):
                for m in ("min", "max"):
                    key = "%s_%s_%s_PPLTN_%s" % (kind.upper(), p.upper(), g.upper(), m.upper())
                    row["%s_%s_%s_%s" % (kind, p, g, m)] = to_int(block.get(key))
        row["%s_stn_cnt" % kind] = to_int(block.get("%s_STN_CNT" % kind.upper()))
    cm = first(d.get("LIVE_CMRCL_STTS"))
    row.update({"cmrcl_lvl": to_str(cm.get("AREA_CMRCL_LVL")), "cmrcl_cnt": to_int(cm.get("AREA_SH_PAYMENT_CNT")),
                "cmrcl_amt_min": to_int(cm.get("AREA_SH_PAYMENT_AMT_MIN")),
                "cmrcl_amt_max": to_int(cm.get("AREA_SH_PAYMENT_AMT_MAX")),
                "cmrcl_male_rate": to_float(cm.get("CMRCL_MALE_RATE")),
                "cmrcl_female_rate": to_float(cm.get("CMRCL_FEMALE_RATE"))})
    for a in range(10, 70, 10):
        row["cmrcl_%d_rate" % a] = to_float(cm.get("CMRCL_%d_RATE" % a))
    row.update({"cmrcl_personal_rate": to_float(cm.get("CMRCL_PERSONAL_RATE")),
                "cmrcl_corporation_rate": to_float(cm.get("CMRCL_CORPORATION_RATE"))})
    avg = first((d.get("ROAD_TRAFFIC_STTS") or {}).get("AVG_ROAD_DATA") if isinstance(d.get("ROAD_TRAFFIC_STTS"), dict) else None)
    row.update({"road_idx": to_str(avg.get("ROAD_TRAFFIC_IDX")), "road_spd": to_float(avg.get("ROAD_TRAFFIC_SPD"))})
    bikes = as_list(d.get("SBIKE_STTS"))
    row.update({"sbike_spot_cnt": len(bikes),
                "sbike_parking_sum": sum(to_int(b.get("SBIKE_PARKING_CNT")) or 0 for b in bikes),
                "sbike_rack_sum": sum(to_int(b.get("SBIKE_RACK_CNT")) or 0 for b in bikes)})
    prks = as_list(d.get("PRK_STTS"))
    cur = [to_int(p.get("CUR_PRK_CNT")) for p in prks]
    row.update({"prk_cnt": len(prks), "prk_cpcty_sum": sum(to_int(p.get("CPCTY")) or 0 for p in prks),
                "prk_cur_sum": sum(x for x in cur if x is not None) if any(x is not None for x in cur) else None,
                "prk_realtime_cnt": sum(1 for p in prks if p.get("CUR_PRK_YN") == "Y"),
                "event_cnt": len(as_list(d.get("EVENT_STTS")))})
    value = {"schema": STRUCTURED_SCHEMA, "payload": {k: row.get(k) for k, _ in COLUMNS}}
    return c["area_cd"], value


# ---------- city.semi : 중첩 문서 ----------
def build_semi(d, places):
    c = _common(d, places)
    pop, dt = c["pop"], c["dt"]
    doc = {"area_cd": c["area_cd"], "area_nm": c["area_nm"], "category": c["category"], "ts": iso(dt)}
    doc["fcst_ppltn"] = []
    for f in as_list(pop.get("FCST_PPLTN")):
        lo, hi = to_int(f.get("FCST_PPLTN_MIN")), to_int(f.get("FCST_PPLTN_MAX"))
        lvl = to_str(f.get("FCST_CONGEST_LVL"))
        doc["fcst_ppltn"].append({"time": iso(parse_kst(f.get("FCST_TIME"))), "lvl": lvl,
                                  "lvl_no": LVL_NO.get(lvl), "min": lo, "max": hi, "mid": mid_of(lo, hi)})
    w = first(d.get("WEATHER_STTS"))
    doc["fcst_weather"] = [{"dt": iso(parse_kst(f.get("FCST_DT"), "%Y%m%d%H%M")), "temp": to_float(f.get("TEMP")),
                            "precipitation": to_str(f.get("PRECIPITATION")), "precpt_type": to_str(f.get("PRECPT_TYPE")),
                            "rain_chance": to_int(f.get("RAIN_CHANCE")), "sky": to_str(f.get("SKY_STTS"))}
                           for f in as_list(w.get("FCST24HOURS"))]
    cm = first(d.get("LIVE_CMRCL_STTS"))
    doc["cmrcl_rsb"] = [{"lrg": to_str(r.get("RSB_LRG_CTGR")), "mid": to_str(r.get("RSB_MID_CTGR")),
                         "pay_lvl": to_str(r.get("RSB_PAYMENT_LVL")), "cnt": to_int(r.get("RSB_SH_PAYMENT_CNT")),
                         "amt_min": to_int(r.get("RSB_SH_PAYMENT_AMT_MIN")), "amt_max": to_int(r.get("RSB_SH_PAYMENT_AMT_MAX")),
                         "mct_cnt": to_int(r.get("RSB_MCT_CNT")), "mct_time": to_str(r.get("RSB_MCT_TIME"))}
                        for r in as_list(cm.get("CMRCL_RSB"))]
    doc["sbike"] = [{"id": to_str(b.get("SBIKE_SPOT_ID")), "name": to_str(b.get("SBIKE_SPOT_NM")),
                     "shared": to_int(b.get("SBIKE_SHARED")), "parking_cnt": to_int(b.get("SBIKE_PARKING_CNT")),
                     "rack_cnt": to_int(b.get("SBIKE_RACK_CNT")), "location": point(b.get("SBIKE_X"), b.get("SBIKE_Y"))}
                    for b in as_list(d.get("SBIKE_STTS"))]
    doc["parking"] = [{"cd": to_str(p.get("PRK_CD")), "name": to_str(p.get("PRK_NM")), "type": to_str(p.get("PRK_TYPE")),
                       "cpcty": to_int(p.get("CPCTY")), "cur_cnt": to_int(p.get("CUR_PRK_CNT")),
                       "cur_yn": to_str(p.get("CUR_PRK_YN")), "pay_yn": to_str(p.get("PAY_YN")),
                       "rates": to_int(p.get("RATES")), "address": to_str(p.get("ADDRESS")),
                       "location": point(p.get("LNG"), p.get("LAT"))}
                      for p in as_list(d.get("PRK_STTS"))]
    doc["subway"] = [{"name": to_str(s.get("SUB_STN_NM")), "line": to_str(s.get("SUB_STN_LINE")),
                      "addr": to_str(s.get("SUB_STN_RADDR")), "location": point(s.get("SUB_STN_X"), s.get("SUB_STN_Y"))}
                     for s in as_list(d.get("SUB_STTS"))]
    doc["bus_stops"] = [{"id": to_str(b.get("BUS_STN_ID")), "ars_id": to_str(b.get("BUS_ARS_ID")),
                         "name": to_str(b.get("BUS_STN_NM")), "location": point(b.get("BUS_STN_X"), b.get("BUS_STN_Y"))}
                        for b in as_list(d.get("BUS_STN_STTS"))]
    # 뉴스는 본문(YNA_CN)을 저장하지 않는다
    doc["news"] = [{"step": to_str(n.get("YNA_STEP_NM")), "title": to_str(n.get("YNA_TTL")),
                    "time": iso(parse_kst(n.get("YNA_YMD"), "%Y-%m-%d %H:%M:%S")), "writer": to_str(n.get("YNA_WRTR_NM"))}
                   for n in as_list(d.get("LIVE_YNA_NEWS"))]
    stamp = dt.strftime("%Y%m%d%H%M") if dt else "unknown"
    return "%s_%s" % (c["area_cd"], stamp), doc


# ---------- city.search / city.latest ----------
def build_search(d, places):
    c = _common(d, places)
    pop, dt, pl = c["pop"], c["dt"], c["place"]
    lvl = to_str(pop.get("AREA_CONGEST_LVL"))
    lo, hi = to_int(pop.get("AREA_PPLTN_MIN")), to_int(pop.get("AREA_PPLTN_MAX"))
    doc = {"area_cd": c["area_cd"], "area_nm": c["area_nm"], "category": c["category"],
           "congest_lvl": lvl, "congest_lvl_no": LVL_NO.get(lvl), "ppltn_mid": mid_of(lo, hi),
           "ts": iso(dt), "weekday": dt.weekday() if dt else None, "hour": dt.hour if dt else None}
    if pl.get("lat") is not None and pl.get("lng") is not None:
        doc["location"] = {"lat": pl["lat"], "lon": pl["lng"]}
    return c["area_cd"], doc


def build_latest(d, places):
    c = _common(d, places)
    pop, dt = c["pop"], c["dt"]
    w = first(d.get("WEATHER_STTS"))
    cm = first(d.get("LIVE_CMRCL_STTS"))
    avg = (d.get("ROAD_TRAFFIC_STTS") or {}).get("AVG_ROAD_DATA") if isinstance(d.get("ROAD_TRAFFIC_STTS"), dict) else {}
    avg = avg or {}
    lvl = to_str(pop.get("AREA_CONGEST_LVL"))
    lo, hi = to_int(pop.get("AREA_PPLTN_MIN")), to_int(pop.get("AREA_PPLTN_MAX"))
    fc = []
    for f in as_list(pop.get("FCST_PPLTN")):
        flo, fhi = to_int(f.get("FCST_PPLTN_MIN")), to_int(f.get("FCST_PPLTN_MAX"))
        fl = to_str(f.get("FCST_CONGEST_LVL"))
        fc.append({"time": iso(parse_kst(f.get("FCST_TIME"))), "lvl": fl, "lvl_no": LVL_NO.get(fl), "mid": mid_of(flo, fhi)})
    doc = {"area_cd": c["area_cd"], "area_nm": c["area_nm"], "category": c["category"], "ts": iso(dt),
           "congest_lvl": lvl, "congest_lvl_no": LVL_NO.get(lvl), "congest_msg": to_str(pop.get("AREA_CONGEST_MSG")),
           "ppltn_min": lo, "ppltn_max": hi, "ppltn_mid": mid_of(lo, hi),
           "male_rate": to_float(pop.get("MALE_PPLTN_RATE")), "female_rate": to_float(pop.get("FEMALE_PPLTN_RATE")),
           "rates": {str(a): to_float(pop.get("PPLTN_RATE_%d" % a)) for a in range(0, 80, 10)},
           "temp": to_float(w.get("TEMP")), "precpt_type": to_str(w.get("PRECPT_TYPE")),
           "road_idx": to_str(avg.get("ROAD_TRAFFIC_IDX")), "road_spd": to_float(avg.get("ROAD_TRAFFIC_SPD")),
           "cmrcl_lvl": to_str(cm.get("AREA_CMRCL_LVL")), "fcst": fc}
    return c["area_cd"], doc


# ---------- city.events ----------
def build_events(d, places):
    c = _common(d, places)
    out = []
    for e in as_list(d.get("EVENT_STTS")):
        nm, period = to_str(e.get("EVENT_NM")), to_str(e.get("EVENT_PERIOD"))
        if not nm:
            continue
        key = hashlib.md5(("%s|%s|%s" % (c["area_cd"], nm, period)).encode("utf-8")).hexdigest()[:16]
        start = end = None
        if period and "~" in period:
            start, end = [x.strip() or None for x in period.split("~", 1)]
        out.append((key, {"event_id": key, "area_cd": c["area_cd"], "area_nm": c["area_nm"], "name": nm,
                          "period": period, "start_date": start, "end_date": end, "place": to_str(e.get("EVENT_PLACE")),
                          "location": point(e.get("EVENT_X"), e.get("EVENT_Y")), "pay_yn": to_str(e.get("PAY_YN")),
                          "url": to_str(e.get("URL")), "etc": to_str(e.get("EVENT_ETC_DETAIL")),
                          "seen_ts": iso(c["dt"])}))
    return out


# ---------- 기사 정제 (본문은 저장하지 않고 키워드·명소만 남긴다) ----------
KEYWORDS = {
    "time": {"새벽": "새벽", "아침": "아침", "낮": r"낮(?![은게추아])", "오후": "오후", "저녁": "저녁",
             "밤": r"밤(?!새)", "노을": "노을", "야경": "야경"},
    "theme": {k: k for k in ("카페", "산책", "전시", "사진", "맛집", "쇼핑", "데이트", "공연", "체험",
                             "한옥", "미술관", "박물관", "공원", "시장")},
    "season": {"봄": "봄", "여름": "여름", "가을": "가을", "겨울": "겨울"},
    "crowd": {"북적": "북적", "한산": "한산", "한적": "한적", "줄 서": r"줄\s*서", "붐빔": r"붐(?:비|빈|빌|빔|빕)", "인파": "인파"},
}
ZERO_WIDTH = re.compile("[\\u200b\\u200c\\u200d\\u2060\\ufeff]")
NOISE = re.compile(r"https?://\S+|@\w+|\+?\d{2,4}[-\s]\d{3,4}[-\s]\d{4}|\d{2,3}-\d{3,4}-\d{4}")


def clean_text(text):
    text = ZERO_WIDTH.sub("", text or "")
    text = NOISE.sub(" ", text)
    seen, out = set(), []
    for s in re.split(r"(?<=[.!?다])\s+|\n+", text):
        s = s.strip()
        if len(s) < 4:
            continue
        if len(s) > 20 and s in seen:
            continue
        seen.add(s)
        out.append(s)
    return " ".join(out)


def count_keywords(text):
    res = {}
    for group, words in KEYWORDS.items():
        res[group] = {w: len(re.findall(p, text)) for w, p in words.items() if re.search(p, text)}
    return res


def place_patterns(places):
    pats = []
    for cd, p in places.items():
        nm = p.get("area_nm") or ""
        aliases = {nm, re.sub(r"\(.*?\)", "", nm).strip()}
        aliases.update(x.strip() for x in nm.split("·"))
        good = [a for a in aliases if len(a) >= 3 or a == "서촌"]
        for a in good:
            tail = r"(?!사)" if a.endswith("역") else r"(?!역)"
            pats.append((cd, a, re.compile(re.escape(a) + tail)))
    return pats


def match_places(text, pats):
    found = {}
    for cd, alias, rx in pats:
        n = len(rx.findall(text))
        if n:
            found[cd] = found.get(cd, 0) + n
    return found


def build_article(art, places, pats=None):
    if not isinstance(art, dict) or not art.get("kon_id"):
        raise ValueError("kon_id 없음")
    pats = pats if pats is not None else place_patterns(places)
    text = clean_text(art.get("content"))
    found = match_places(text, pats)
    doc = {"kon_id": art["kon_id"], "url": art.get("url"), "title": art.get("title"),
           "published": art.get("published"), "content_len": len(text),
           "keywords": count_keywords(text),
           "mentioned_places": [{"area_cd": cd, "area_nm": (places.get(cd) or {}).get("area_nm"), "count": n}
                                for cd, n in sorted(found.items(), key=lambda x: -x[1])],
           "linked_places": art.get("linked_places") or [],
           "tags": art.get("tags") or []}
    return art["kon_id"], doc


# ---------- 명소 정제 (소개문은 저장하지 않는다) ----------
DROP_FIELDS = {"description", "content", "body", "text", "html"}


def build_attraction(att, places):
    if not isinstance(att, dict) or not att.get("kon_id"):
        raise ValueError("kon_id 없음")
    lat = to_float(att.get("latitude", att.get("lat")))
    lng = to_float(att.get("longitude", att.get("lng")))
    doc = {}
    for k, v in att.items():
        if k in DROP_FIELDS:
            continue
        doc[k] = v[:300] if isinstance(v, str) else v
    doc["latitude"], doc["longitude"] = lat, lng
    doc["location"] = point(lng, lat)
    near = []
    if lat is not None and lng is not None:
        for cd, p in places.items():
            if p.get("lat") is None:
                continue
            near.append((haversine_m(lat, lng, p["lat"], p["lng"]), cd))
        near.sort()
    if near:
        doc["nearest_area_cd"] = near[0][1]
        doc["nearest_area_nm"] = places[near[0][1]].get("area_nm")
        doc["nearest_dist_m"] = int(round(near[0][0]))
        doc["within_1km"] = [cd for dist, cd in near if dist <= 1000]
    return att["kon_id"], doc
