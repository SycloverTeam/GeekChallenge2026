#!/bin/sh
set -eu

# 1) 平台注入的 flag 落到 /flag：root 只读，且从环境里抹掉
if [ -n "${FLAG:-}" ]; then
    FLAG_VALUE="$FLAG"
else
    FLAG_VALUE='ctfplus{local_development_flag}'
fi
printf '%s\n' "$FLAG_VALUE" > /flag
chown root:root /flag
chmod 0400 /flag
unset FLAG

# 2) 诱饵：可读的假 flag（放在 web 根目录，直接能下载）
printf 'ctfplus{th1s_1s_n0t_th3_r34l_fl4g_d0nt_subm1t}\n' > /var/www/html/flag.bak
chmod 0444 /var/www/html/flag.bak

# 3) 初始化数据库（首次启动）
if [ ! -f /var/www/html/data/app.db ]; then
    php /var/www/html/init.php || true
fi
chown -R www-data:www-data /var/www/html/data /var/www/html/storage || true

# 4) 同时拉起 php-fpm 与 apache
exec /usr/bin/supervisord -c /etc/supervisor/supervisord.conf -n
