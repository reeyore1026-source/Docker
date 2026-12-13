# 「지금 가도 돼?」 API 사용 현황

기준: 저장소 `frontend/src/App.jsx`(아래 "줄"은 이 파일의 줄 번호), `backend/`, `1팀_API명세서.xlsx`, `1팀_지금가도돼_WorkBook`.
코드를 읽어 확인한 내용입니다. 예전 서버의 실제 접속 기록은 확인하지 못했습니다.

## 1. 요약

| 구분 | 개수 |
|---|---|
| 백엔드에 코드가 있는 API | 38 (팀 API 21 + city-api 17) |
| **컨테이너로 만든 API** | **22** |
| 그중 프론트 코드에 요청이 있는 것 | **21** |
| 그중 지금 실제로 전송되는 것 | **20** (클릭 로그는 꺼져 있음) |
| 프론트가 아직 부르지 않는데 만든 것 | 1 (`hourly`, 12시간 예측 시간표용) |

- **23이라는 숫자**: API 컨테이너 22개 + MongoDB 컨테이너 1개 = 컨테이너 23개입니다. 23번째 API(지하철 도착정보)는 아직 만들지 않았습니다.
- **API 명세서의 13개**: 팀 API만 적혀 있습니다. 13개 모두 프론트 코드에 있습니다.
- **명세서에 없는 8개**: city-api(`/city-api/...`)입니다. 프론트가 이것도 부릅니다. WorkBook(PDF 10쪽, 12쪽)에는 city-api를 8001번으로 띄우고 `/city-api/`를 연결한 설정이 있습니다.

```
22 = 명세서의 팀 API 13 + city-api 8 + 새 기능용 1(hourly)
```

## 2. 13개만 띄우면 어떻게 되나

| 빠지는 city-api | 영향 |
|---|---|
| `route_usage` | **동선 추천이 아예 안 됨.** 추천 전에 이 API가 성공해야 다음으로 넘어감 (1367줄) |
| `explore` | 키워드·테마 소개 화면이 예시 데이터로 표시됨 (1204~1215줄) |
| `commerce_categories` | 상권 필터 버튼이 나오지 않음 |
| `tokens` | 토큰 잔액이 표시되지 않음 |
| `transit_info` | 이동 수단 비교가 표시되지 않음 |
| `img` | 직접 열리지 않는 사진이 대체 그림으로 표시됨 |
| `events`, `articles` | 평소에는 영향 없음 (메인 피드가 비었을 때의 예비) |

## 3. 팀 API 명세서의 13개

| # | API | 화면·동작 | 줄 | 구분 |
|---|---|---|---|---|
| 1 | `POST /api/auth/signup` | 회원가입 창 제출 | 1457 | 필수 |
| 2 | `POST /api/auth/login` | 로그인 창 제출 | 1457 | 필수 |
| 3 | `GET /api/auth/me` | 새로고침 시 로그인 유지 | 1337 | 필수 |
| 4 | `GET /api/users/bookmarks` | 로그인 직후 관심 명소 불러오기 | 1342 | 필수 |
| 5 | `POST /api/users/bookmarks/toggle` | 관심 명소 추가·해제, "근처 명소 추천받기" | 1407, 1439 | 필수 |
| 6 | `GET /api/places/live` | 앱을 열면 바로, 이후 60초마다. 실시간 TOP5 등 | 1065 | 우선 (실패하면 city `explore`) |
| 7 | `GET /api/places/{area_cd}` | 지도에서 장소 선택: 혼잡 안내·날씨·상권 | 978 | 필수 |
| 8 | `GET /api/portal/main-feed` | 메인 화면의 행사·기사·추천 명소 | 1060 | 우선 |
| 9 | `GET /api/attractions/nearby` | 지도에서 장소 선택: 주변 관광지 | 979 | 필수 |
| 10 | `GET /api/places/{area_cd}/articles` | 지도에서 장소 선택: 관련 기사 2건 | 980 | 필수 |
| 11 | `POST /api/route-recommend` | 동선 추천받기 | 1373 | 우선 (실패하거나 출발지를 지정하면 화면에서 직접 계산) |
| 12 | `GET /api/search` | 명소 검색창 입력 0.3초 뒤 | 770 | 우선 (실패하면 화면 안에서 검색) |
| 13 | `POST /api/events` | 클릭·검색 기록 | 654 | **꺼짐** (`TRACK_EVENTS = false`, 649줄) |

### 요청 코드
```jsx
// 로그인·회원가입 (1457)
await teamApi(`/api/auth/${isSignup ? "signup" : "login"}`, { method: "POST", body });
// 로그인 유지 (1337)
teamApi("/api/auth/me")
// 관심 명소 (1342, 1439)
await teamApi("/api/users/bookmarks");
await teamApi("/api/users/bookmarks/toggle", { method: "POST", body: { area_cd: id } });
// 실시간 목록 (1065)
const teamLive = usePoll("/api/places/live", 60000);
// 지도 장소 상세 (978~980)
useApi(`/api/places/${spot.id}`)
useApi(`/api/attractions/nearby?lat=${spot.lat}&lng=${spot.lng}&radius_m=1500&limit=4`)
useApi(`/api/places/${spot.id}/articles?limit=2`)
// 메인 피드 (1060)
useApi("/api/portal/main-feed")
// 동선 (1373)
await teamApi("/api/route-recommend", { method: "POST", body: { area_codes: codes } });
// 검색 (770)
await teamApi(`/api/search?q=${encodeURIComponent(q)}`);
```
`teamApi`(624줄)는 저장된 로그인 토큰을 `Authorization: Bearer`로 붙여 보내는 공통 함수입니다.

## 4. city-api 8개

| # | 브라우저 요청 | 화면·동작 | 줄 | 구분 |
|---|---|---|---|---|
| 14 | `GET /city-api/explore` | 키워드·테마 목록, "유행" 버튼, 실시간 목록의 예비 | 843, 1066, 1204, 1298 | 필수 |
| 15 | `GET /city-api/commerce_categories` | 상권 필터 버튼 목록 | 1061 | 필수 |
| 16 | `GET /city-api/events` | 메인 화면 행사 | 1063 | **예비** (main-feed에 행사가 없을 때만 사용) |
| 17 | `GET /city-api/articles` | 메인 화면 기사 | 1064 | **예비** (main-feed에 기사가 없을 때만 사용) |
| 18 | `GET /city-api/img` | 사진이 직접 안 열릴 때 서버를 거쳐 다시 받기 | 95 | 조건부 |
| 19 | `GET /city-api/tokens` | 로그인 후 토큰 잔액 | 1353 | 필수 |
| 20 | `POST /city-api/route_usage` | 동선 추천 1회 사용 처리(횟수·토큰) | 1367 | 필수 |
| 21 | `GET /city-api/transit_info` | "이동 수단 비교" 체크 시 | 1301 | 필수 |

예비(16, 17)는 화면에 쓰지 않을 때도 **요청 자체는 앱을 열 때마다 보냅니다.**

### 요청 코드
```jsx
useApi("/city-api/explore?mode=keyword&sub=연령&filter=AGE_YOUNG&limit=12")  // 843
usePoll("/city-api/explore?filter=ALL&limit=200", 60000)                      // 1066
useFetch(`/city-api/explore?mode=theme&sub=${...}&category=${...}&limit=200`) // 1200~1204
useApi("/city-api/commerce_categories?limit=12")                              // 1061
useApi("/city-api/events?limit=4")                                            // 1063
useApi("/city-api/articles?limit=3")                                          // 1064
`/city-api/img?u=${encodeURIComponent(direct)}`                               // 95
teamApi("/city-api/tokens")                                                   // 1353
teamApi("/city-api/route_usage", { method: "POST", body: { spots: n } })      // 1367
useApi(`/city-api/transit_info?codes=${transitIds}`)                          // 1301
```

## 5. 새 기능용 1개

| # | API | 상태 |
|---|---|---|
| 22 | `GET /api/places/{area_cd}/hourly` | **프론트에 요청 코드 없음.** 12시간 예측 시간표 화면을 만들면 사용 |

## 6. 코드는 있지만 만들지 않은 16개 (프론트 요청 없음)

| 구분 | API |
|---|---|
| 팀 API 7 | `attractions/{kon_id}`, `places/{area_cd}/weekday`, `places/{area_cd}/transport`, `places/{area_cd}/age`, `places/{area_cd}/commerce`, `rankings/age`, `analysis/weather-congestion` |
| city-api 9 | `auth/signup`, `auth/login`, `auth/me`, `auth/logout`, `now`, `live`, `map`, `tokens/spend`, `img_check` |

city-api의 회원 4개는 팀 API와 겹칩니다. 프론트는 팀 API를 씁니다.

## 7. API는 있지만 화면과 안 맞는 부분

| 내용 | 원인 | 담당 |
|---|---|---|
| 메인 화면 행사 제목이 비어 보임 → **수정 완료 (백엔드 0.1.1)** | 화면은 `title`을 읽는데(1097줄) 행사 데이터에는 `name`만 있음 (996건 확인). `main-feed` 응답에 `title`을 추가함 | 백엔드 |
| 장소 상세의 체감온도가 비어 있음 | 데이터에 `sensible_temp` 항목이 없음 | 파이프라인 |
| 장소 상세의 지하철·버스는 화면에 안 나옴 | 백엔드는 보내지만 화면에 표시하는 코드가 없음 | 프론트 |

## 8. 팀에서 정할 것
1. city-api 8개를 계속 쓸지. 뺀다면 2번 표의 기능이 동작하지 않습니다.
2. 예비용 2개(`city-events`, `city-articles`)를 유지할지.
3. 클릭 로그를 켤지.
