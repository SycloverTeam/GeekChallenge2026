FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN apt-get update \
    && apt-get install -y --no-install-recommends gosu \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY entrypoint.sh .

RUN useradd -m -u 1000 ctf \
    && touch /flag \
    && chown -R ctf:ctf /app \
    && chmod +x /app/entrypoint.sh

EXPOSE 10083

ENTRYPOINT ["/app/entrypoint.sh"]
