import json
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, List, Literal, Optional, Union
from fastapi import APIRouter, HTTPException
from kafka import KafkaProducer
from pydantic import BaseModel, ConfigDict, Field, ValidationError

logger = logging.getLogger("clickstream")
router = APIRouter(tags=["1. 클릭스트림 수집 (A5)"])

KST = timezone(timedelta(hours=9))
KAFKA_BROKERS = os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092").split(",")
TOPIC_NAME = "click.raw"

AREA_REQUIRED_EVENTS = {"view_area", "click_area", "route_request"}
PII_PATTERN = re.compile(r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})|(01[0-9]-?\d{3,4}-?\d{4})")

_producer: Optional[KafkaProducer] = None


def _get_producer() -> KafkaProducer:
    global _producer
    if _producer is None:
        _producer = KafkaProducer(
            bootstrap_servers=KAFKA_BROKERS,
            acks="all",
            compression_type="lz4",
            retries=3,
            key_serializer=lambda k: k.encode("utf-8"),
            value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
        )
    return _producer


class ClickEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: Optional[str] = None
    session_id: str = Field(..., min_length=1, max_length=128)
    event_type: Literal["view_area", "click_area", "search", "route_request", "click_recommend"]
    ts: Optional[str] = None
    area_cd: Optional[str] = Field(None, max_length=20)
    page: Optional[str] = Field(None, max_length=120)
    element: Optional[str] = Field(None, max_length=120)
    keyword: Optional[str] = Field(None, max_length=120)
    device: Optional[Literal["mobile", "desktop"]] = None


@router.post("/api/events")
def collect_click_events(payload: Union[dict, List[dict]]):
    """A5. 사용자 클릭·검색·동선 요청 이벤트 수집 -> Kafka click.raw 전송"""
    raw_list = payload if isinstance(payload, list) else [payload]
    if not raw_list:
        raise HTTPException(status_code=400, detail="빈 이벤트 배열입니다.")

    messages: List[dict] = []
    for raw in raw_list:
        try:
            ev = ClickEventIn(**raw)
        except ValidationError:
            raise HTTPException(status_code=400, detail="이벤트 필드 규격이 올바르지 않습니다.")

        if PII_PATTERN.search(ev.session_id) or (ev.keyword and PII_PATTERN.search(ev.keyword)):
            raise HTTPException(status_code=400, detail="개인정보(이메일·전화번호 등)는 포함할 수 없습니다.")

        if ev.event_type in AREA_REQUIRED_EVENTS and not (ev.area_cd and ev.area_cd.strip()):
            raise HTTPException(status_code=400, detail=f"{ev.event_type} 이벤트에는 area_cd가 필수입니다.")

        if ev.event_type == "search" and not (ev.keyword and ev.keyword.strip()):
            raise HTTPException(status_code=400, detail="search 이벤트에는 keyword가 필수입니다.")

        msg: dict[str, Any] = {
            "event_id": str(uuid.uuid4()),
            "session_id": ev.session_id.strip(),
            "event_type": ev.event_type,
            "ts": datetime.now(KST).isoformat(timespec="milliseconds"),
        }
        if ev.area_cd:
            msg["area_cd"] = ev.area_cd.strip().upper()
        if ev.page:
            msg["page"] = ev.page.strip()
        if ev.element:
            msg["element"] = ev.element.strip()
        if ev.keyword:
            msg["keyword"] = ev.keyword.strip()
        if ev.device:
            msg["device"] = ev.device
        messages.append(msg)

    queued = 0
    try:
        producer = _get_producer()
        for msg in messages:
            producer.send(TOPIC_NAME, key=msg["session_id"], value=msg)
            queued += 1
        producer.flush(timeout=3)
    except Exception as e:
        logger.error(f"[clickstream] Kafka 전송 실패 (화면 무중단 처리): {e}")

    return {"status": "ok", "received": len(messages), "queued": queued}
