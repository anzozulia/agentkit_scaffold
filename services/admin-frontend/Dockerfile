# syntax=docker/dockerfile:1.7

# WR-05 fix: drop to the unprivileged `node` user (uid=1000, ships with the
# image) before `npm ci` so postinstall scripts in any transitive package
# do NOT execute as root inside the build container. The runtime stage
# (nginx:1.27-alpine) already drops to its `nginx` user for worker
# processes, so this completes the non-root posture across both stages.
FROM node:22-alpine AS builder

# Vite reads VITE_* env vars at BUILD time and bakes them into the bundle.
# Without an explicit ARG the build runs with VITE_BACKEND_URL undefined,
# producing a bundle that emits literal "undefined/api/..." for every backend
# call. Default to empty string so the bundle emits relative `/api/...` paths
# that the runtime nginx proxies to backend:8000.
ARG VITE_BACKEND_URL=""
ENV VITE_BACKEND_URL=$VITE_BACKEND_URL

RUN mkdir -p /app && chown node:node /app
USER node
WORKDIR /app
COPY --chown=node:node package.json package-lock.json ./
RUN --mount=type=cache,target=/home/node/.npm,uid=1000,gid=1000 npm ci --legacy-peer-deps
COPY --chown=node:node . .
RUN npm run build

FROM nginx:1.27-alpine AS runtime
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --quiet --spider http://127.0.0.1/ || exit 1
