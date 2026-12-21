FROM node:20-slim

# 用发行版自带的 chromium，而不是 puppeteer 内置的那份（2GB -> 约 450MB）
RUN apt-get update && apt-get install -y --no-install-recommends \
        chromium ca-certificates fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

ENV CHROME_PATH=/usr/bin/chromium

WORKDIR /app
COPY package.json .
RUN npm install --registry=https://registry.npmmirror.com
COPY bot.js .

CMD ["node", "bot.js"]
