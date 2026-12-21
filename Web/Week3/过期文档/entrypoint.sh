#!/bin/sh
# 平台只读 rootfs：唯一可写点是 tmpfs /dev/shm。
# gunicorn 的 WorkerTmp 用 tempfile.mkstemp 建临时文件，根 fs 只读会崩 → 指到 /dev/shm。
mkdir -p /dev/shm/tmp
export TMPDIR=/dev/shm/tmp TMP=/dev/shm/tmp TEMP=/dev/shm/tmp

# 平台动态 flag 优先；未注入时才回退到 hostname 自生成（本地开发用）
if [ -n "$FLAG" ]; then
    case "$FLAG" in
        "SYC{"*) : ;;
        *) FLAG="SYC{$FLAG}" ;;
    esac
else
    FLAG=$(python3 gen_flag.py)
fi
redis-server --daemonize yes --port 6379 --save "" --appendonly no
redis-cli SET flag "$FLAG" >/dev/null
unset FLAG
exec "$@"
