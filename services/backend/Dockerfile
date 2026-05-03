# syntax=docker/dockerfile:1.7

FROM python:3.13-slim-bookworm AS builder
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev
COPY app ./app
# Alembic config + migrations needed by `make migrate-backend` (Plan 04)
# which runs `docker compose exec -T backend uv run alembic upgrade head`
# inside the running container. Mirrors services/crm/Dockerfile precedent.
COPY alembic.ini ./alembic.ini
COPY alembic ./alembic

FROM python:3.13-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"
# CR-01 fix: ship the `uv` binary in the runtime image so `make dev`
# (docker-compose.override.yml command: `uv run uvicorn ...`) and per-container
# `make {lint,test,fmt}-backend` (which exec `uv run ruff/mypy/pytest`) both
# resolve `uv` on PATH. Production CMD still bypasses `uv run` and calls
# uvicorn directly through the venv, so no runtime regression.
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
WORKDIR /app
# Non-root user (security baseline; Phase 8 may harden further)
RUN groupadd --system app && useradd --system --gid app --create-home app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --from=builder --chown=app:app /app/app /app/app
# Bring pyproject.toml + uv.lock into the runtime image so `uv sync --frozen`
# in dev mode (override) can install the `dev` extra against the existing
# venv. Keeping these in the runtime image is harmless for production:
# nothing reads them unless `uv sync` is invoked.
COPY --from=builder --chown=app:app /app/pyproject.toml /app/pyproject.toml
COPY --from=builder --chown=app:app /app/uv.lock /app/uv.lock
# Alembic config + migrations: needed by `make migrate-backend` which execs
# `alembic upgrade head` inside the running container. Mirrors CRM precedent.
COPY --from=builder --chown=app:app /app/alembic.ini /app/alembic.ini
COPY --from=builder --chown=app:app /app/alembic /app/alembic
# Phase 4 D-05: pre-create the runtime_attachments mount-point with `app:app`
# ownership so the named volume mounted at /app/runtime_attachments inherits
# this ownership (Docker copies the underlying dir's ownership to the new
# volume on first creation). Mirrors Phase 2 services/crm/Dockerfile's
# `mkdir -p /app/runtime_images && chown app:app /app/runtime_images` precedent.
RUN mkdir -p /app/runtime_attachments && chown app:app /app/runtime_attachments
USER app
EXPOSE 8000
# D-19 (Phase 3): probe /ready once Postgres is wired. INTENTIONALLY diverges from
# services/crm/Dockerfile (which keeps /health to avoid Postgres-flap restart loops).
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request, sys; sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).status == 200 else sys.exit(1)" \
        || exit 1
# BEND-07 + Pitfall #3: pin to single worker. In-process ConversationBus
# (Phase 5/6) requires this — multi-worker uvicorn would split publishers
# from subscribers across processes and silently drop admin WS events.
# Documented swap path: replace ConversationBus with Redis pub/sub through
# the same interface to scale workers (FORK_CHECKLIST §"scaling beyond v1").
#
# WR-03: --proxy-headers + --forwarded-allow-ips=* lets uvicorn trust
# X-Forwarded-Proto / X-Forwarded-Host / X-Forwarded-For when behind a
# reverse proxy (nginx in Phase 7/8 demo + prod forks). Without these,
# Starlette's request.url_for() (used by AttachmentStoreImpl.create_attachment
# to mint per-attachment upload URLs) returns the inner http://backend:8000
# scheme/host instead of the public https://example.com — and the FE then
# cannot reach the upload URL. Trusting all source IPs is acceptable for v1
# because the container only exposes :8000 to the docker network behind nginx;
# commercial forks that expose the container directly to the internet should
# narrow this to the proxy's IP range.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips=*"]
