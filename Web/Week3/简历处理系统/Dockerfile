FROM python:3.9-slim


RUN useradd -m ctf

WORKDIR /app


COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


COPY app/ /app/

# 拷贝入口脚本并赋权
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh


EXPOSE 5000


ENTRYPOINT ["/entrypoint.sh"]