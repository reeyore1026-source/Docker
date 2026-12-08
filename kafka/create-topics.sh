#!/bin/bash
# Kafka 토픽 13개를 만든다 (브로커 1대 기준: replication-factor 1, min.insync.replicas 1)
# 원본(브로커 3대)은 replication 3 / min.insync 2 였으므로 값을 바꿨다.
# 출처: 1팀 Kafka명세서, Workbook 토픽 생성 절
set -u

BS="${KAFKA_BOOTSTRAP:-kafka:9092}"
KT=/opt/kafka/bin/kafka-topics.sh

echo "broker 대기: $BS"
until $KT --bootstrap-server "$BS" --list >/dev/null 2>&1; do
  sleep 3
done

# 보관 시간(ms)
H24=86400000
H72=259200000
D7=604800000

create() {  # create 토픽 파티션 [추가 config ...]
  local topic="$1" parts="$2"; shift 2
  local cfg=(--config min.insync.replicas=1)
  for c in "$@"; do cfg+=(--config "$c"); done
  $KT --bootstrap-server "$BS" --create --if-not-exists \
      --topic "$topic" --partitions "$parts" --replication-factor 1 "${cfg[@]}"
}

COMPACT=(cleanup.policy=compact segment.ms=3600000 min.cleanable.dirty.ratio=0.1)

# 원본 토픽
create citydata.raw      3 retention.ms=$H72
create article.raw       1 retention.ms=$H24
create attraction.raw    1 retention.ms=$H24
create click.raw         3 retention.ms=$D7

# 정제 토픽
create city.structured   3 retention.ms=$H72
create city.semi         3 retention.ms=$H72
create city.search       3 retention.ms=$H72
create city.latest       3 "${COMPACT[@]}"     # 3팀 PPT: 제거 예정. 제거 전 redis-writer 경로 확인 필요
create city.events       1 "${COMPACT[@]}"
create city.articles     1 "${COMPACT[@]}"
create city.attractions  1 "${COMPACT[@]}"

# 참조, 실패
create city.places       1 "${COMPACT[@]}"
create citydata.dlq      1 retention.ms=$D7

# TODO: 지하철·버스 도착정보 토픽 추가 (3팀 PPT 5쪽)

echo "완료"
$KT --bootstrap-server "$BS" --list
