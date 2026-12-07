FROM php:7.4-apache

WORKDIR /var/www/html/

# 将源码复制到容器内
COPY src/ /var/www/html/

# 创建 uploads 目录并设置权限
RUN mkdir -p /var/www/html/uploads && \
    chown -R www-data:www-data /var/www/html/uploads && \
    chmod 777 /var/www/html/uploads

# 配置 Apache
RUN echo "<Directory /var/www/html/>\n\
    Options Indexes FollowSymLinks\n\
    AllowOverride All\n\
    Require all granted\n\
</Directory>" > /etc/apache2/conf-available/allow-htaccess.conf \
    && a2enconf allow-htaccess \
    && a2enmod rewrite \
    && a2enmod headers

# 复制入口脚本并赋予可执行权限
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 80

# 容器启动时运行入口脚本
ENTRYPOINT ["/entrypoint.sh"]