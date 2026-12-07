FROM php:7.4-apache

WORKDIR /var/www/html

COPY src/ /var/www/html/
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
COPY php-security.ini /usr/local/etc/php/conf.d/zz-security.ini

RUN chown -R www-data:www-data /var/www/html /usr/local/bin/docker-entrypoint.sh && \
    chmod 0555 /usr/local/bin/docker-entrypoint.sh

EXPOSE 80
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
