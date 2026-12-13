# MongoDB 데이터 적재 스크립트

`1팀_지금가도돼_데이터.gz`(Kafka 토픽 덤프)를 MongoDB `seoul` DB 에 직접 넣는다.
Kafka Connect 가 없을 때 화면·API 를 확인하려는 용도이며, 원본 데이터 파일은 저장소에 없다 (용량, 별도 전달).

| 스크립트 | 넣는 양 | 시간 |
|---|---|---|
| `mongo_load_sample.py` | 장소·최신상태 전부, 나머지는 일부 (history 약 400건, 행사 20, 기사 30, 명소 30) | 약 1분 |
| `mongo_load_full.py` | 전체 (history 36만 6천 건, 행사 197, 기사 380, 명소 318) | 약 8분 |

## 실행
저장소 맨 위 폴더에서, `mongodb` 와 백엔드가 떠 있는 상태로 실행한다.
컨테이너가 `db-net` 에서 `mongodb:27017` 로 접속하므로 포트를 열 필요가 없다.

```bash
docker compose run --rm --no-deps -T \
  -v "$PWD/mongodb/load/mongo_load_full.py:/load.py:ro" \
  -v "/데이터가/있는/경로/1팀_지금가도돼_데이터.gz:/data.gz:ro" \
  team-me python /load.py
```

## 주의
- 샘플은 컬렉션이 **비어 있을 때만** 실행된다. 전체는 비어 있거나 샘플 수준일 때만 비우고 다시 넣는다.
- Kafka Connect 가 같은 데이터를 다시 넣으면 `history` 가 중복된다. 연결 전에 `history` 를 비운다.
- 몽고 비밀번호는 `.env` 에서 읽는다 (스크립트에 적혀 있지 않다).
- 몽고에 넣지 않는 토픽: `city.latest`(Redis), `city.structured`(MariaDB), `city.search`(Elasticsearch).
