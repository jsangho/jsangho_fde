# 실습 06 · backend
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src ./src
ENV PORT=4000 DB_PATH=/app/data/pm.db
VOLUME /app/data
EXPOSE 4000
CMD ["node", "--disable-warning=ExperimentalWarning", "src/server.js"]
