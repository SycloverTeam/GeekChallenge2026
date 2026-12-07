#!/bin/bash
#
# Runs the console database server on loopback only.
#
set -euo pipefail

PG_BIN="$(ls -d /usr/lib/postgresql/*/bin | head -n 1)"

exec "$PG_BIN/postgres" \
    -D /var/lib/postgresql/data \
    -c listen_addresses=127.0.0.1
