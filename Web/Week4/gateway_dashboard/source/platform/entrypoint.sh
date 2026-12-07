#!/bin/bash
#
# Single-container entrypoint.
#
#  1. refuse to start without an instance flag (a known placeholder answer must
#     never be served by accident)
#  2. keep the compose service names resolvable inside the container, so the
#     solution that works against the compose deployment also works here
#  3. prepare the postgres data directory
#  4. hand over to supervisord
#
set -euo pipefail

if [ -z "${FLAG:-}" ]; then
    echo "[entrypoint] FLAG is not set; refusing to start so that a placeholder" >&2
    echo "[entrypoint] answer can never be served by accident." >&2
    exit 1
fi

# The deployment artefact describes the stack in terms of the compose service
# names. /etc/hosts is rewritten by docker on every container start, so the
# aliases have to be added here rather than at build time.
if ! grep -q 'flagd' /etc/hosts; then
    printf '127.0.0.1\tlocalhost flagd studio-api pg-app\n' >> /etc/hosts
fi

PGDATA=/var/lib/postgresql/data
PG_BIN="$(ls -d /usr/lib/postgresql/*/bin | head -n 1)"

install -d -o postgres -g postgres /var/run/postgresql

if [ ! -s "$PGDATA/PG_VERSION" ]; then
    echo "[entrypoint] initialising the console database cluster"
    install -d -o postgres -g postgres "$PGDATA"
    su postgres -c "$PG_BIN/initdb -D $PGDATA -A trust -U postgres" >/dev/null
fi

exec /usr/bin/supervisord -c /opt/platform/supervisord.conf
