FROM python:3.11-slim

RUN sed -i 's|deb.debian.org|mirrors.aliyun.com|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends git redis-server \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

# 只把 app.py 和 .env 放进 git 历史；gen_flag.py / entrypoint.sh 不进 git
COPY app.py .env ./
COPY templates templates/
COPY static static/
RUN git config --global user.email "dev@ctf.local" && \
    git config --global user.name "dev" && \
    git init -b main && \
    git add -A && git commit -m "init project" && \
    rm -f .env && echo "*.env" > .gitignore && \
    git add -A && git commit -m "fix: remove .env, load secret from env"

COPY gen_flag.py .
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]
CMD ["gunicorn", "-w", "1", "-b", "0.0.0.0:8000", "app:app"]
