# 실습 06 · frontend · 빌드(Vite) → nginx 로 정적 파일 제공 + /api 를 backend 로 전달
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# 같은 주소(/api)로 부르고 nginx 가 backend 로 넘김 → CORS 설정 불필요
ENV VITE_USE_MOCK=false VITE_API_BASE_URL=/api
RUN npx vite build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
