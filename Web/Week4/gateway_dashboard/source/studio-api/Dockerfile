FROM php:8.2-apache

RUN a2enmod rewrite headers \
    && apt-get update \
    && apt-get install -y --no-install-recommends libpq-dev \
    && docker-php-ext-install pdo_pgsql \
    && rm -rf /var/lib/apt/lists/*

COPY public/ /var/www/html/
COPY app/ /var/www/html/app/

EXPOSE 80
CMD ["apache2-foreground"]
