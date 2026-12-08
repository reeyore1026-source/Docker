#!/bin/bash
# MariaDB 가 처음 뜰 때(데이터 폴더가 빌 때) 한 번만 실행된다.
#  - seoul DB 와 앱 계정(MARIADB_USER)은 환경변수로 이미 만들어진다 (앱 계정은 seoul.* 전체 권한)
#  - 여기서는 Kafka Connect 용 계정만 만든다 (원본: kafka_connect_mariadb1)
#  - city_structured 표는 Connect 의 auto.create 가 만든다. 백엔드의 city_app_users, city_tokens 는 백엔드가 만든다.
set -e
mariadb -uroot -p"${MARIADB_ROOT_PASSWORD}" <<SQL
CREATE USER IF NOT EXISTS 'kafka_connect'@'%' IDENTIFIED BY '${CONNECT_DB_PASSWORD}';
GRANT SELECT, INSERT, UPDATE, CREATE, INDEX, ALTER ON seoul.* TO 'kafka_connect'@'%';
FLUSH PRIVILEGES;
SQL
