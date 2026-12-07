#!/bin/sh
set -eu

if [ -n "${FLAG:-}" ]; then
    FLAG_VALUE=$FLAG
else
    FLAG_VALUE='SYC{pickled_crusade_test_flag}'
fi
printf '%s\n' "$FLAG_VALUE" > /flag
chown ctf:ctf /flag
chmod 0400 /flag

unset FLAG
unset FLAG_VALUE

exec gosu ctf gunicorn -w "${GUNICORN_WORKERS:-2}" -b "0.0.0.0:${PORT:-10083}" app:app
