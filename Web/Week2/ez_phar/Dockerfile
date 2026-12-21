FROM php:7.4-apache

COPY web/ /var/www/html/
COPY www.zip /var/www/html/www.zip
COPY entrypoint.sh /entrypoint.sh

# 平台只读 rootfs 适配：只把「运行时要写」的路径做成指向 tmpfs /dev/shm 的符号链接。
# /var/www/html 本体不动 —— 基镜像 WORKDIR 在此，且 PHP 用它作 CWD 解析相对路径（glob('uploads/*')）。
RUN chmod +x /entrypoint.sh \
 && rm -rf /var/www/html/uploads \
 && ln -s /dev/shm/uploads /var/www/html/uploads \
 && ln -s /dev/shm/shell.php /var/www/html/shell.php \
 && ln -s /dev/shm/flag /flag

EXPOSE 80
ENTRYPOINT ["/entrypoint.sh"]
CMD ["apache2-foreground"]
