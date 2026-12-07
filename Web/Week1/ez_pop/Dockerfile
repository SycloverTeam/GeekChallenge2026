FROM php:7.0.9-apache

# 拷贝题目源码
COPY src/ /var/www/html/

# 拷贝启动脚本
COPY start.sh /start.sh

# 设置权限与换行符支持
RUN chmod +x /start.sh \
    && chown -R www-data:www-data /var/www/html \
    && chmod -R 755 /var/www/html

EXPOSE 80

CMD ["/start.sh"]