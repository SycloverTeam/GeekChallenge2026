FROM php:8.2-apache

COPY php.ini /usr/local/etc/php/conf.d/challenge.ini
COPY web/ /var/www/html/
COPY start.sh /start.sh

RUN set -eux; \
    docker-php-ext-install -j"$(nproc)" mysqli; \
    chown -R root:root /var/www/html; \
    chmod -R 755 /var/www/html; \
    chmod +x /start.sh

EXPOSE 80
CMD ["/bin/bash", "/start.sh"]
