#!/bin/bash
#
# One-shot database bootstrap for the single-container build.
#
# Creates the console role and database, then applies the same schema the
# compose bootstrap job applies (db/bootstrap.sh).
#
set -euo pipefail

DB_NAME="${APP_DB:-console}"
DB_USER="${APP_USER:-console}"
DB_PASSWORD="${APP_PASSWORD:-console_pw_2026}"

for _ in $(seq 1 60); do
    if pg_isready -h 127.0.0.1 -U postgres -q; then
        break
    fi
    sleep 1
done

if ! pg_isready -h 127.0.0.1 -U postgres -q; then
    echo "[bootstrap] postgres did not become ready" >&2
    exit 1
fi

if ! psql -h 127.0.0.1 -U postgres -tAc "SELECT 1 FROM pg_roles WHERE rolname='${DB_USER}'" | grep -q 1; then
    echo "[bootstrap] creating role ${DB_USER}"
    psql -h 127.0.0.1 -U postgres -c "CREATE ROLE ${DB_USER} LOGIN PASSWORD '${DB_PASSWORD}'"
fi

if ! psql -h 127.0.0.1 -U postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${DB_NAME}'" | grep -q 1; then
    echo "[bootstrap] creating database ${DB_NAME}"
    createdb -h 127.0.0.1 -U postgres -O "${DB_USER}" "${DB_NAME}"
fi

APP_HOST=127.0.0.1 \
APP_DB="${DB_NAME}" \
APP_USER="${DB_USER}" \
APP_PASSWORD="${DB_PASSWORD}" \
    bash /opt/db/bootstrap.sh
