#!/bin/sh
set -e


if [ -n "${FLAG:-}" ]; then
    RAW_FLAG="$FLAG"
    echo "[cloudview] flag source: env FLAG" >&2
else
    
    RAW_FLAG="SYC{part1_test_part2_test}"
    echo "[cloudview] WARNING: FLAG env is empty, using LOCAL TEST flag." >&2
fi


PREFIX=${RAW_FLAG%%\{*}          
INNER=${RAW_FLAG#*\{}            
INNER=${INNER%\}}                

if [ "$INNER" = "$RAW_FLAG" ] || [ -z "$INNER" ] || [ -z "$PREFIX" ]; then
    echo "[cloudview] FATAL: FLAG must look like PREFIX{...}, got: $RAW_FLAG" >&2
    exit 1
fi

LEN=${#INNER}
HALF=$(( (LEN + 1) / 2 ))        

PART1="${PREFIX}{$(printf '%s' "$INNER" | cut -c1-$HALF)"
PART2="$(printf '%s' "$INNER" | cut -c$((HALF + 1))-)}"

# ---------- 3. 注入 Apache 环境变量 ----------
sed -i '/^export FLAG_PART[12]=/d' /etc/apache2/envvars 2>/dev/null || true
{
    echo "export FLAG_PART1=\"${PART1}\""
    echo "export FLAG_PART2=\"${PART2}\""
} >> /etc/apache2/envvars

# 清除环境变量，减少泄露面
unset FLAG RAW_FLAG PREFIX INNER PART1 PART2

# ---------- 2. 将内部服务名 metadata 映射到 127.0.0.1----------
if ! grep -q "metadata" /etc/hosts; then
    echo "127.0.0.1 metadata" >> /etc/hosts 2>/dev/null || true
fi

# ---------- 3. 清理上一轮 runtime 数据 ----------
find /var/www/data -mindepth 1 -maxdepth 1 -exec rm -rf -- {} + 2>/dev/null || true

# ---------- 4. 后台启动 metadata 服务----------
python3 /app/metadata/app.py >/dev/null 2>&1 &

# ---------- 5. 前台启动 Apache ----------
exec "$@"