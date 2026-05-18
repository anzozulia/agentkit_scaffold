# syntax=docker/dockerfile:1.7

# WR-05 fix: drop to the unprivileged `node` user (uid=1000, ships with the
# image) before `npm ci` so postinstall scripts in any transitive package
# do NOT execute as root inside the build container. The runtime stage
# (nginx:1.27-alpine) already drops to its `nginx` user for worker
# processes, so this completes the non-root posture across both stages.
FROM node:22-alpine AS builder

# Vite reads VITE_* env vars at BUILD time and bakes them into the bundle.
# VITE_BACKEND_URL defaults to "" so the bundle emits relative `/api/...`
# paths that the runtime nginx proxies to the backend service.
# VITE_CHATKIT_DOMAIN_KEY is the public ChatKit JS-SDK domain key; must
# be present at build time for the ChatKit widget to initialise.
ARG VITE_BACKEND_URL=""
ARG VITE_CHATKIT_DOMAIN_KEY=""
ENV VITE_BACKEND_URL=$VITE_BACKEND_URL
ENV VITE_CHATKIT_DOMAIN_KEY=$VITE_CHATKIT_DOMAIN_KEY

RUN mkdir -p /app && chown node:node /app
USER node
WORKDIR /app
COPY --chown=node:node package.json package-lock.json ./
RUN --mount=type=cache,target=/home/node/.npm,uid=1000,gid=1000 npm ci
COPY --chown=node:node . .
RUN npm run build

FROM nginx:1.27-alpine AS runtime
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --quiet --spider http://127.0.0.1/ || exit 1
