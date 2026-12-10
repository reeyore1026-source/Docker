// MongoDB 초기화 스크립트 (원본 WorkBook 119~120쪽 설계를 단일 노드로 옮긴 것)
// 데이터 볼륨이 비어 있는 상태로 처음 뜰 때 한 번만 실행된다 (root(admin) 로 인증된 상태).
// 스크립트를 고쳤다면 mongodb 볼륨을 지우고 다시 띄워야 반영된다.
// 비밀번호는 코드에 적지 않고 컨테이너 환경변수(process.env)로 받는다.

const need = (name) => {
  const v = process.env[name];
  if (!v) throw new Error("환경변수 " + name + " 이(가) 비어 있습니다 (.env 확인)");
  return v;
};

// ---- 계정: 원본과 같이 admin DB 에 만든다 (접속 시 authSource=admin) ----
// admin 은 컨테이너가 MONGO_INITDB_ROOT_USERNAME 으로 이미 만든다.
const a = db.getSiblingDB("admin");
a.createUser({ user: "kafka_connect", pwd: need("MONGO_CONNECT_PASSWORD"),
  roles: [{ role: "readWrite", db: "seoul" }] });
a.createUser({ user: "backend", pwd: need("MONGO_BACKEND_PASSWORD"),
  roles: [{ role: "readWrite", db: "seoul" }] });
a.createUser({ user: "reader", pwd: need("MONGO_READER_PASSWORD"),
  roles: [{ role: "read", db: "seoul" }] });

// ---- seoul DB: 컬렉션 7개 ----
const s = db.getSiblingDB("seoul");

// places: 121 장소 기본 정보
s.createCollection("places");
s.places.createIndex({ area_cd: 1 }, { unique: true, name: "uq_area_cd" });
s.places.createIndex({ location: "2dsphere" }, { name: "geo_location" });
s.places.createIndex({ category: 1 }, { name: "ix_category" });

// live: 장소별 최신 상태 1건
s.createCollection("live");
s.live.createIndex({ area_cd: 1 }, { unique: true, name: "uq_area_cd" });

// history: 5분 스냅샷 시계열, 90일 보관 (Time-Series 는 unique 인덱스 불가, (area_cd, ts) 인덱스는 자동 생성)
s.createCollection("history", {
  timeseries: { timeField: "ts", metaField: "area_cd", granularity: "minutes" },
  expireAfterSeconds: 60 * 60 * 24 * 90,
});

// attractions / events / articles: 원본 WorkBook 에는 인덱스 생성 스크립트가 없고
// 데이터명세서에만 키 인덱스가 정의되어 있어 명세서대로 만든다.
s.createCollection("attractions");
s.attractions.createIndex({ kon_id: 1 }, { unique: true });
s.attractions.createIndex({ location: "2dsphere" });
s.createCollection("events");
s.events.createIndex({ event_id: 1 }, { unique: true });
// events 에는 2dsphere 를 두지 않는다: 수집 데이터 일부의 location 이 {latitude, longitude} 형식이라
// 지도 인덱스가 있으면 저장이 거부된다 (원본 WorkBook 에도 events 인덱스는 없음).
s.createCollection("articles");
s.articles.createIndex({ kon_id: 1 }, { unique: true });

// transit: 장소별 지하철·버스 최신 정보 1건 (3팀 추가 기능).
// live 는 Connect 가 문서를 통째로 덮어쓰므로, 다른 토픽에서 오는 값은 컬렉션을 분리한다.
// 토픽 이름·필드는 파이프라인 담당과 확정 전이라 upsert 키(area_cd)만 정해 둔다.
s.createCollection("transit");
s.transit.createIndex({ area_cd: 1 }, { unique: true, name: "uq_area_cd" });

print("mongodb init 완료: seoul DB, 계정 3개(kafka_connect/backend/reader), 컬렉션 7개");
