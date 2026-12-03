# CausalTwin dashboard image: Vite build served by nginx, which proxies /api to the API.
#   docker build -t causaltwin-web frontend
#   docker build --build-arg VITE_USE_MOCK=true -t causaltwin-web-mock frontend   (no API needed)
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_USE_MOCK=false
ENV VITE_USE_MOCK=$VITE_USE_MOCK
RUN npm run build

FROM nginx:1.29-alpine
# The official image renders templates/*.template with the environment at startup.
ENV API_UPSTREAM=http://api:8000
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD wget -qO /dev/null http://127.0.0.1/ || exit 1
