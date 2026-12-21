FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

COPY app.py .
# sentinel 真产物（sdk.js / loader / frame.html / 网页 chunk），app.py 从 /app/assets 读取
COPY assets ./assets

EXPOSE 80
CMD ["gunicorn", "-k", "gevent", "-w", "1", "--timeout", "120", "-b", "0.0.0.0:80", "app:app"]
