# syntax=docker/dockerfile:1
FROM php:8.3-fpm-bookworm

ENV DEBIAN_FRONTEND=noninteractive

# apache（入口 + mod_cgi 旁路）、supervisor（同时拉起 fpm 与 apache）、gcc（编译 readflag）
RUN apt-get update && apt-get install -y --no-install-recommends \
        apache2 supervisor gcc libc6-dev ca-certificates unzip \
    && a2enmod proxy proxy_fcgi cgi headers rewrite \
    && rm -rf /var/lib/apt/lists/*

# APCu：每进程缓存，本题"重置码只活在生成它的 worker 里"就靠它
RUN pecl install apcu \
    && docker-php-ext-enable apcu

# Twig：公告模板渲染（SSTI 的载体）
COPY --from=composer:2 /usr/bin/composer /usr/bin/composer

WORKDIR /var/www/html
COPY app/composer.json ./
RUN composer install --no-dev --no-interaction --no-progress --optimize-autoloader
COPY app/ ./
# 官方 php 镜像自带一个占位 index.html，会抢走 DirectoryIndex
RUN rm -f /var/www/html/index.html

COPY docker/php.ini /usr/local/etc/php/conf.d/zz-challenge.ini
COPY docker/php-fpm.conf /usr/local/etc/php-fpm.d/zzz-challenge.conf
COPY docker/apache.conf /etc/apache2/sites-available/000-default.conf
COPY docker/server.conf /etc/apache2/conf-available/zz-challenge-server.conf
RUN a2enconf zz-challenge-server
COPY docker/supervisord.conf /etc/supervisor/conf.d/challenge.conf

# setuid 的 /readflag：flag 只能通过它拿到
COPY docker/readflag.c /tmp/readflag.c
RUN gcc -O2 -o /readflag /tmp/readflag.c \
    && chown root:root /readflag \
    && chmod 4755 /readflag \
    && rm -f /tmp/readflag.c

# 可写目录：导出报表 / SQLite / CGI 目录（www-data 可写）
RUN mkdir -p /var/www/html/storage/reports /var/www/html/data /usr/lib/cgi-bin \
    && chown -R www-data:www-data /var/www/html/storage /var/www/html/data \
    && chmod 0777 /usr/lib/cgi-bin

COPY docker/entrypoint.sh /usr/local/bin/challenge-entrypoint.sh
RUN chmod 0555 /usr/local/bin/challenge-entrypoint.sh

EXPOSE 80
ENTRYPOINT ["/usr/local/bin/challenge-entrypoint.sh"]
