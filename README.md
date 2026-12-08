# 지금 가도 돼? — Docker 확장 프로젝트 (3팀)

서울 주요 121곳의 실시간 혼잡도를 보여 주고, 한산한 명소와 방문 시간·동선을 추천하는 서비스를
Docker Compose / Docker Swarm 으로 확장한다.

- 원본(Python 프로젝트): 1팀 「지금 가도 돼?」 (VM 기반)
- 추가 기능: 12시간 예측 혼잡도 시간표, 주변 지하철역·버스정류장 도착정보
- 변경: Kafka 브로커 3대 → 1대 / `city.latest` 토픽 제거 예정 (redis-writer 경로 확인 필요)

## 역할

| 담당 | 서비스 | 폴더 |
|---|---|---|
| 최준호 (팀장) | Monitoring, Elasticsearch (Prometheus, Grafana, ES, Kibana, cAdvisor, Portainer) | `monitoring/`, `elasticsearch/` |
| 김민규 | Frontend, Redis | `frontend/`, `redis/` |
| 이고은 | 데이터 파이프라인 (collector, Kafka, refiner, Connect), MariaDB | `pipeline/`, `kafka/`, `mariadb/` |
| 남현식 | Backend, MongoDB | `backend/`, `mongodb/` |

모든 담당자는 자기 서비스의 Docker 이미지화(Dockerfile)까지 맡는다.

## 발표 시연

1. single node: `docker compose` 로 배포
2. swarm cluster: `docker stack` 으로 배포

## 서버(VM) 구성

| PC | 이름 | IP | 용도 |
|---|---|---|---|
| PC1 | Master | 192.168.0.230 | Swarm manager |
| PC1 | Worker1 | 192.168.0.231 | Monitoring |
| PC1 | Harbor | 192.168.0.239 | 이미지 저장소 |
| PC2 | Worker2 | 192.168.0.232 | FE / BE / Kafka |
| PC2 | Worker3 | 192.168.0.233 | DB |
| PC2 | Worker4 | 192.168.0.234 | FE / BE |

보완 예정: PC2 에 서비스가 몰려 있어, FE/BE 하나를 PC1 에도 둔다. Kafka 는 1대라 한 노드에만 둔다.

## 폴더 구조

```
frontend/      React + nginx
backend/       FastAPI (main.py, requirements.txt)
kafka/         Kafka 설정, 토픽 생성 스크립트
pipeline/      collector, refiner, redis-writer, kafka-connect
mariadb/init/  처음 뜰 때 실행되는 SQL (스키마, 계정)
mongodb/  redis/  elasticsearch/  monitoring/
docs/          설계도, 명세서
docker-compose.yml   한 대에서 시험 실행
stack.yml            Swarm 배포
.env.example         변수 이름 (값은 .env 에 직접 작성, git 에 올리지 않음)
```

## 실행 방법

한 대에서 시험 (Compose):

```bash
cp .env.example .env      # 값 채우기
docker compose up -d
docker compose ps
```

Swarm 배포: `stack.yml` 맨 위 주석의 사전 준비(노드 label, secret, 변수)를 한 뒤

```bash
set -a; source .env; set +a
docker stack deploy -c stack.yml --with-registry-auth seoul
docker stack services seoul
```

## Git 규칙

1. `main` 은 직접 수정하지 않는다. 항상 실행되는 상태로 둔다.
2. 브랜치를 만들어 작업한다. 예: `feature/kafka-single`, `feature/mariadb-init`
3. Pull Request 를 올리고 팀원 1명이 확인한 뒤 merge 한다.
4. merge 전에 `git pull origin main` 으로 최신 상태를 받는다.
5. 커밋 메시지는 서비스 이름으로 시작한다. 예: `kafka: 브로커 1대 설정으로 변경`
6. `docker-compose.yml`, `stack.yml` 은 여러 명이 같이 고치므로 수정 전에 팀에 알린다.

## 절대 올리지 않는 것

비밀번호, 토큰, `.env`, `secrets.properties`, 인증서(`*.pem`, `*.key`), 이미지 백업(`*.tar.gz`), 대용량 데이터.
한 번 올라가면 지워도 기록에 남는다. 실수로 올렸다면 바로 팀에 알리고 비밀번호를 바꾼다.

## 진행 체크리스트

- [ ] VM 6대 구축, PC 간 ping 확인
- [ ] 모든 노드 Docker 설치, 방화벽 포트 (2377/tcp, 7946/tcp·udp, 4789/udp)
- [ ] Harbor 구축 (https 인증서), 모든 노드 `docker login`
- [ ] 서비스별 Dockerfile 작성 → 이미지 빌드 → Harbor push
- [ ] `docker-compose.yml` 로 한 대에서 전체 동작 확인
- [ ] Swarm 구성 (`init`, `join`), 노드 label
- [ ] `stack.yml` 배포
- [ ] 모니터링 연결 (cAdvisor, Prometheus, Grafana)
- [ ] 보안·자동화·백업 (Trivy, Jenkins, 이미지 백업)
- [ ] 시연 (scale, 장애 복구, 무중단 업데이트)

## 미결정 사항

- `city.latest` 토픽을 제거하면 redis-writer 가 읽을 토픽을 다시 정해야 한다 (파이프라인 ↔ Redis 담당 협의)
- MariaDB 복제(Master/Slave)는 1차에서 제외, 단일 컨테이너로 시작
- 지하철·버스 도착정보 토픽 이름과 스키마
