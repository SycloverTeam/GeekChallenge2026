#!/bin/bash
#
# One-shot bootstrap job for the console database.
#
#  1. waits for the application database
#  2. creates the console schema (users, password-reset tokens, sessions)
#  3. seeds the operator accounts
#
# The instance flag is NOT handled here: it is injected into the internal
# reporting service by the platform and never touches this database.
#
set -euo pipefail

APP_HOST="${APP_HOST:-pg-app}"
APP_DB="${APP_DB:-console}"
APP_USER="${APP_USER:-console}"
APP_PASSWORD="${APP_PASSWORD:-${MB_DB_PASS:-console_pw_2026}}"

log() {
    printf '[bootstrap] %s\n' "$1"
}

wait_for() {
    local host="$1" user="$2" db="$3" label="$4"
    for _ in $(seq 1 60); do
        if pg_isready -h "$host" -U "$user" -d "$db" >/dev/null 2>&1; then
            log "$label is ready"
            return 0
        fi
        sleep 2
    done
    log "$label did not become ready"
    return 1
}

psql_app() {
    PGPASSWORD="$APP_PASSWORD" psql -h "$APP_HOST" -U "$APP_USER" -d "$APP_DB" "$@"
}

wait_for "$APP_HOST" "$APP_USER" "$APP_DB" "application database"

log "provisioning console schema"
psql_app -v ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE IF NOT EXISTS console_settings (
    id     SERIAL PRIMARY KEY,
    name   VARCHAR(64)  NOT NULL UNIQUE,
    value  VARCHAR(255) NOT NULL
);

INSERT INTO console_settings (name, value) VALUES
    ('console.title', 'gateway_dashboard'),
    ('console.timezone', 'UTC'),
    ('console.support_email', 'ops@example.com'),
    ('datasource.probe_timeout', '10')
ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value;

-- Operator accounts. Local passwords are intentionally left unset: these
-- accounts normally sign in through the identity provider, and the
-- break-glass reset flow is the only way to give one a local password.
CREATE TABLE IF NOT EXISTS core_user (
    id            SERIAL PRIMARY KEY,
    email         VARCHAR(255) NOT NULL UNIQUE,
    display_name  VARCHAR(255) NOT NULL DEFAULT '',
    is_superuser  BOOLEAN      NOT NULL DEFAULT false,
    is_active     BOOLEAN      NOT NULL DEFAULT true,
    password_hash TEXT         NOT NULL DEFAULT '',
    created_at    BIGINT       NOT NULL DEFAULT 0
);

-- The directory is imported from the identity provider, so the console has no
-- way of telling which of these accounts runs the place: only is_superuser
-- does.
INSERT INTO core_user (email, display_name, is_superuser, is_active, created_at)
SELECT
    name || '@example.com',
    initcap(replace(name, '.', ' ')),
    false,
    true,
    1789000000 + (row_number() OVER (ORDER BY name)::bigint * 137)
FROM unnest(ARRAY[
    'ada.lindqvist', 'ana.moreau', 'analyst', 'ben.okonkwo', 'cara.devereux',
    'dario.mancini', 'elif.kaya', 'farid.nasser', 'greta.holm', 'hugo.pereira',
    'ines.tanaka', 'jonas.weber', 'kaori.saito', 'lucas.mbeki', 'mira.petrova',
    'nils.bergstrom', 'omar.haddad', 'ops', 'priya.raman', 'quentin.laurent',
    'rosa.ibarra', 'sven.olsen', 'tamar.benari', 'udo.krause', 'vera.novak',
    'wim.devries', 'xiomara.paz', 'yara.mansour', 'zoran.ilic', 'juno.marsh'
]) AS name
ON CONFLICT (email) DO NOTHING;

-- The one account that matters.
INSERT INTO core_user (email, display_name, is_superuser, is_active, created_at)
VALUES ('s.whitfield@example.com', 'S. Whitfield', true, true, 1793000000)
ON CONFLICT (email) DO NOTHING;

-- One-shot tokens handed out by the password reset endpoint.
CREATE TABLE IF NOT EXISTS password_reset (
    token      VARCHAR(64) PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES core_user(id),
    created_at BIGINT  NOT NULL,
    used_at    BIGINT
);

-- Sessions issued by the login endpoint. The session id travels in the
-- X-Metabase-Session header, which the gateway relays to this service.
CREATE TABLE IF NOT EXISTS core_session (
    id         VARCHAR(64) PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES core_user(id),
    created_at BIGINT  NOT NULL,
    expires_at BIGINT  NOT NULL
);
SQL

log "bootstrap complete"
