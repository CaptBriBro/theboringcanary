FROM node:22-bookworm-slim AS build
WORKDIR /app
ARG REQUIRE_LOCKS=0
COPY package*.json ./
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; elif [ "$REQUIRE_LOCKS" = "1" ]; then echo "Missing package-lock.json" >&2; exit 1; else npm install --no-audit --no-fund; fi
COPY . .
ENV VITE_API_URL=/api VITE_GROWTH_ANALYTICS_ENABLED=false
RUN npm run check && npm run build && npm prune --omit=dev
FROM node:22-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=3000 BODY_SIZE_LIMIT=64K
COPY --from=build --chown=node:node /app/build ./build
COPY --from=build --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/package.json ./package.json
USER node
EXPOSE 3000
CMD ["node","build"]
