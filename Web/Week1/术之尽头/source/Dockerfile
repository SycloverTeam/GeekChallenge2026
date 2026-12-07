FROM php:8.2-apache

COPY php.ini /usr/local/etc/php/conf.d/challenge.ini
COPY src/ /var/www/html/
COPY start.sh /start.sh

RUN set -eux; \
    printf '%s\n' 'AddType text/html .txt' > /etc/apache2/conf-available/robots-html.conf; \
    a2enconf robots-html; \
    chown -R root:root /var/www/html; \
    chmod -R 755 /var/www/html; \
    mkdir -p /var/www/html/primary /var/www/html/marstream; \
    chmod 777 /var/www/html/primary; \
    chmod 755 /var/www/html/marstream; \
    chmod +x /start.sh

EXPOSE 80
CMD ["/bin/bash", "/start.sh"]
