FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=10084

EXPOSE 10084

# flag 由运行时通过 -e FLAG=... 注入，镜像里不落盘。
#
# 必须 --preload：FLAG 缺失时让容器直接退出，而不是反复拉起失败 worker。
# 必须 -w 1：实例在进程内生成，多 worker 会各生成一份，
# /trace 与 /verify 就对不上，选手交的链永远过不了。
CMD ["gunicorn", "--preload", "-w", "1", "-k", "gthread", "--threads", "8", \
     "-b", "0.0.0.0:10084", "--timeout", "60", "app:app"]
