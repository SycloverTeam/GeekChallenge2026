#!/bin/bash
# 启动 Apache，并把实际 FLAG 写进书架（幂等，每次起容器都对齐一次）
set -e

/usr/local/bin/php /var/www/html/seed.php &

exec apache2-foreground
