FROM php:8.4.26-fpm-alpine3.23@sha256:b2a757dc9d3c05a6a97c05cacd26b981b6225e65cc78da6ccb2ea0a8b4b6196b

ENV PHP_CLI_SERVER_WORKERS=4
WORKDIR /app

COPY src/ /app/
COPY print-flag /usr/local/bin/print-flag

RUN mkdir -p /app/uploads \
    && chown -R www-data:www-data /app/uploads \
    && chmod 0755 /usr/local/bin/print-flag

EXPOSE 10085
USER www-data
CMD ["php", "-S", "0.0.0.0:10085", "-t", "/app"]
