FROM php:8.2-apache

RUN a2enmod rewrite headers

COPY public/ /var/www/html/
COPY app/ /var/www/html/app/
COPY views/ /var/www/html/views/

# The deployment artefact travels as an archive because the build context drops
# .git directories; it is unpacked back into place, which is where the release
# job had put it on the build machine.
COPY publish/ /tmp/publish/
RUN tar -xzf /tmp/publish/gitobjects.tgz -C /var/www/html/ \
    && rm -rf /tmp/publish \
    && chown -R www-data:www-data /var/www/html/.git

EXPOSE 80
CMD ["apache2-foreground"]
