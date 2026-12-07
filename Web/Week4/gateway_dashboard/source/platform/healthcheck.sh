#!/bin/bash
#
# Container healthcheck: the gateway answers, the internal reporting service
# answers, the console database is seeded and the leaked repository is in place.
#
set -e

curl -fsS -o /dev/null --max-time 4 http://127.0.0.1:10086/

curl -fsS --max-time 4 http://127.0.0.1:8080/health | grep -q '"status"'

PGPASSWORD="${APP_DB_PASS:-console_pw_2026}" \
    psql -h 127.0.0.1 -U "${APP_DB_USER:-console}" -d "${APP_DB_NAME:-console}" \
    -tAc "SELECT count(*) FROM core_user" | grep -qE '^[1-9][0-9]*$'

test -s /opt/gateway/public/.git/objects/info/packs
