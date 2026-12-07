FROM node:20-alpine

WORKDIR /app
COPY package.json ./
RUN npm install --omit=dev --ignore-scripts && npm cache clean --force
COPY app.js ./
COPY admin ./admin
COPY public ./public

RUN addgroup -S ctf && adduser -S -G ctf ctf && chown -R ctf:ctf /app
USER ctf
EXPOSE 3000
CMD ["node", "app.js"]
