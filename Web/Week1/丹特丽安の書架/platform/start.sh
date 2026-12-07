#!/bin/bash
set -Eeuo pipefail

db_pid=""
web_pid=""
log_pid=""

cleanup() {
    trap - EXIT TERM INT
    for pid in "$web_pid" "$db_pid" "$log_pid"; do
        if [ -n "$pid" ]; then
            kill -TERM "$pid" 2>/dev/null || true
        fi
    done
    if [ -n "$db_pid" ]; then wait "$db_pid" 2>/dev/null || true; fi
    if [ -n "$web_pid" ]; then wait "$web_pid" 2>/dev/null || true; fi
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

if [ -z "${FLAG:-}" ]; then
    echo '[platform] ERROR: FLAG is missing; configure dynamic answer variable FLAG.' >&2
    exit 1
fi

mkdir -p /var/lib/mysql /var/lib/mysql-files /run/mysqld /var/log/mysql
chown mysql:mysql /var/lib/mysql /var/lib/mysql-files /run/mysqld /var/log/mysql
chmod 750 /var/lib/mysql-files
touch /var/log/mysql/error.log
chown mysql:mysql /var/log/mysql/error.log
tail -n 0 -F /var/log/mysql/error.log &
log_pid=$!

# This six-row challenge does not need MySQL's large production defaults.
server_options=(
    --no-defaults --user=mysql --basedir=/usr --datadir=/var/lib/mysql
    --character-set-server=utf8mb4 --collation-server=utf8mb4_general_ci
    --innodb-buffer-pool-size=32M --innodb-log-buffer-size=8M
    --key-buffer-size=8M --max-connections=32 --performance-schema=OFF
)

if [ ! -d /var/lib/mysql/mysql ]; then
    echo '[platform] Initializing MySQL data directory.'
    mysqld "${server_options[@]}" --initialize-insecure \
        --log-error=/var/log/mysql/error.log
fi

mysqld "${server_options[@]}" --socket=/run/mysqld/mysqld.sock \
    --pid-file=/run/mysqld/mysqld.pid --bind-address=127.0.0.1 \
    --port=3306 --mysqlx=0 \
    --log-error=/var/log/mysql/error.log &
db_pid=$!

MYSQL_PID="$db_pid" php /opt/dantalian/bootstrap.php
php /var/www/html/seed.php
php /opt/dantalian/check.php --database-only

echo '[platform] Database and dynamic flag are ready; starting HTTP port 10087.'
apache2-foreground &
web_pid=$!

# A failure in either service terminates the instance instead of serving a broken site.
set +e
wait -n "$db_pid" "$web_pid"
status=$?
set -e
echo "[platform] A required service exited (status=$status)." >&2
exit 1
