FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py challenge_core.py ./

RUN useradd --create-home --uid 10001 challenge
USER challenge

EXPOSE 10081

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "10081", "--workers", "1"]
