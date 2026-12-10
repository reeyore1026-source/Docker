# 백엔드

API 하나당 컨테이너 하나. 이미지는 1개이고 `SERVICE` 환경변수가 켤 API 를 정한다.

| 폴더·파일 | 내용 |
|---|---|
| `team-api/` | 팀 API (포트 8000) |
| `city-api/` | city-api (포트 8001) |
| `services.py` | `SERVICE` 값과 API 의 대응표 |
| `entry.py` | 선택한 API 만 켜서 실행 |

```bash
docker compose build city-events     # 이미지 빌드 (한 번)
docker compose up -d mongodb city-events
```
필요한 값은 저장소의 `.env.example` 참고. `TOKEN_SECRET` 이 비어 있으면 팀 API 컨테이너는 뜨지 않는다.

## Gateway 연결 표

네트워크는 `back-net`. 상태 확인은 모든 컨테이너가 `GET /api/health`.

### `/api/*` (경로 그대로 전달)
| 메서드 | 경로 | 컨테이너:포트 | 상태 |
|---|---|---|---|
| POST | `/api/auth/signup` | `team-signup:8000` | 올라감 |
| POST | `/api/auth/login` | `team-login:8000` | 올라감 |
| GET | `/api/auth/me` | `team-me:8000` | 올라감 |
| GET | `/api/users/bookmarks` | `team-bookmarks:8000` | 예정 |
| POST | `/api/users/bookmarks/toggle` | `team-bookmark-toggle:8000` | 예정 |
| POST | `/api/route-recommend` | `team-route:8000` | 예정 |
| GET | `/api/places/live` | `team-places-live:8000` | 예정 |
| GET | `/api/places/{area_cd}` | `team-place-detail:8000` | 올라감 (인구·날씨는 미완) |
| GET | `/api/places/{area_cd}/articles` | `team-place-articles:8000` | 올라감 |
| GET | `/api/places/{area_cd}/hourly` | `team-hourly:8000` | 예정 |
| GET | `/api/search` | `team-search:8000` | 예정 |
| GET | `/api/portal/main-feed` | `team-main-feed:8000` | 올라감 |
| GET | `/api/attractions/nearby` | `team-nearby:8000` | 예정 |
| POST | `/api/events` | `team-click:8000` | 예정 |

`/api/places/live` 는 `/api/places/{area_cd}` 보다 **먼저** 매칭해야 한다 (nginx 는 `location = /api/places/live`).

### `/city-api/*` (`/api/*` 로 바꿔서 전달)
| 메서드 | 브라우저 경로 | 컨테이너:포트 | 상태 |
|---|---|---|---|
| GET | `/city-api/explore` | `city-explore:8001` | 예정 |
| GET | `/city-api/commerce_categories` | `city-commerce:8001` | 올라감 |
| GET | `/city-api/events` | `city-events:8001` | 올라감 |
| GET | `/city-api/articles` | `city-articles:8001` | 올라감 |
| GET | `/city-api/img` | `city-img:8001` | 올라감 |
| GET | `/city-api/tokens` | `city-tokens:8001` | 올라감 |
| POST | `/city-api/route_usage` | `city-route-usage:8001` | 올라감 |
| GET | `/city-api/transit_info` | `city-transit:8001` | 올라감 |
