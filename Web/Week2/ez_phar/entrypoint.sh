#!/bin/sh
# 平台运行在只读 rootfs 上，唯一可写点是 tmpfs /dev/shm。
# 建 /dev/shm 下的目录，供 webroot 里的符号链接（uploads/、shell.php）以及 Apache、PHP 使用。
mkdir -p /dev/shm/uploads /dev/shm/tmp /dev/shm/apache2 /dev/shm/apache2-lock
chmod 777 /dev/shm/uploads /dev/shm/tmp

# 动态 flag：平台注入 $FLAG（裸值）时套 SYC{}；已带壳或本地静态值原样写入
if [ -n "$FLAG" ]; then
    case "$FLAG" in
        "SYC{"*) : ;;
        *) FLAG="SYC{$FLAG}" ;;
    esac
fi
echo "$FLAG" > /dev/shm/flag
unset FLAG

# Apache 的 pid/lock 与 PHP 上传临时目录指向 /dev/shm（envvars 里是 := 赋值，不会覆盖已设值）
APACHE_RUN_DIR=/dev/shm/apache2
APACHE_LOCK_DIR=/dev/shm/apache2-lock
APACHE_PID_FILE=/dev/shm/apache2/apache2.pid
TMPDIR=/dev/shm/tmp
TMP=/dev/shm/tmp
TEMP=/dev/shm/tmp
export APACHE_RUN_DIR APACHE_LOCK_DIR APACHE_PID_FILE TMPDIR TMP TEMP

exec "$@"
