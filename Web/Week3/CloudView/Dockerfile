FROM php:8.2-apache

# 1. 安装 curl 扩展和 Python3 运行环境
RUN apt-get update && apt-get install -y --no-install-recommends \
    libcurl4-openssl-dev \
    python3 \
    python3-pip \
    python3-venv \
    && docker-php-ext-install curl \
    && rm -rf /var/lib/apt/lists/*

# 2. 复制并应用 web/ 下的 Apache 配置
RUN rm -f /etc/apache2/sites-enabled/*
COPY web/ports.conf /etc/apache2/ports.conf
COPY web/000-default.conf /etc/apache2/sites-enabled/000-default.conf
COPY web/internal.conf /etc/apache2/sites-enabled/internal.conf

# 3. 复制 web/ 下的 PHP 源码
COPY web/public/ /var/www/public/
COPY web/internal/ /var/www/internal/

# 4. 复制 metadata/ 代码并安装 Flask 依赖
COPY metadata/ /app/metadata/
RUN pip3 install --no-cache-dir --break-system-packages flask==3.0.3

# 5. 创建数据目录与软链接，保证 PHP 和 Python 读取 /data 与 /var/www/data 同步
RUN mkdir -p /var/www/data && chown -R www-data:www-data /var/www/data
RUN ln -s /var/www/data /data

# 6. 复制根目录的 entrypoint.sh 启动脚本
COPY entrypoint.sh /usr/local/bin/cloudview-entrypoint
RUN chmod 755 /usr/local/bin/cloudview-entrypoint

EXPOSE 8080

ENTRYPOINT ["/usr/local/bin/cloudview-entrypoint"]
CMD ["apache2-foreground"]