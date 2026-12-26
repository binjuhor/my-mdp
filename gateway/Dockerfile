FROM node:24-alpine AS ui
WORKDIR /ui
RUN --mount=type=bind,source=web,target=/src \
    test -f /src/package-lock.json || { echo "web/ is empty. Run: git submodule update --init"; exit 1; }
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=ui /ui/dist /srv/homejuke/app
