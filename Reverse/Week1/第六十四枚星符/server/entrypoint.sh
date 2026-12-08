#!/bin/sh
set -eu

: "${FLAG_ENV_NAME:=SYC_FLAG}"
: "${FLAG_WRAP:=SYC}"
: "${GENERATE_DYNAMIC_FLAG:=1}"

eval "flag_token=\${$FLAG_ENV_NAME:-}"

if [ -z "${FLAG:-}" ] && [ -z "$flag_token" ] && [ "$GENERATE_DYNAMIC_FLAG" = "1" ]; then
    flag_token="$(python -c 'import secrets; print(secrets.token_hex(16))')"
    export "$FLAG_ENV_NAME=$flag_token"
fi

exec python /app/server.py "$@"
