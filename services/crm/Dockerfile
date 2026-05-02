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
# Phase 2 (CRM-01): bake Alembic migration config + scripts so
# `make migrate-crm` (which runs `docker compose exec -T crm uv run alembic upgrade head`)
# can find script_location=alembic and the per-revision modules at runtime.
COPY alembic.ini ./alembic.ini
COPY alembic ./alembic
# Phase 2 (CRM-08): bake the one-shot parser script so `make refresh-catalog` runs
# inside the container without needing a host-side bind mount.
COPY scripts ./scripts
# Phase 2 (CRM-07): bake the parser-output fixture + images into the runtime image so
# `make demo` works fully offline. The seed/ directory is committed by Plan 08 after the
# first `make refresh-catalog` run; both seed/products.json and seed/images/*.{png,jpg}
# are tracked in git. Plan 03 ships placeholder .gitkeep files so this COPY does not
# break the build before Plan 08 lands real fixtures.
COPY seed ./seed

FROM python:3.13-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"
# CR-01 fix: ship the `uv` binary in the runtime image so `make dev`
# (docker-compose.override.yml command: `uv run uvicorn ...`) and per-container
# `make {lint,test,fmt}-crm` (which exec `uv run ruff/mypy/pytest`) both
# resolve `uv` on PATH. Production CMD still bypasses `uv run` and calls
# uvicorn directly through the venv, so no runtime regression.
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --create-home app
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --from=builder --chown=app:app /app/app /app/app
# Phase 2 (CRM-01): Alembic config + migration scripts so `make migrate-crm`
# (`docker compose exec -T crm uv run alembic upgrade head`) finds
# script_location=alembic at runtime. Without these COPYs alembic exits with
# "FAILED: No 'script_location' key found in configuration."
COPY --from=builder --chown=app:app /app/alembic.ini /app/alembic.ini
COPY --from=builder --chown=app:app /app/alembic /app/alembic
# Phase 2 (CRM-08): one-shot parser script for `make refresh-catalog`.
COPY --from=builder --chown=app:app /app/scripts /app/scripts
# Phase 2 (D-13 option a + CRM-07): ship the parser fixtures + images baked into the
# runtime image; Plan 09's seeder copies seed/images/ -> /app/runtime_images/ at seed
# time and the FastAPI StaticFiles mount (Plan 06) serves /api/images/ from
# /app/runtime_images/. Pre-create the writable runtime dir with `app:app` ownership
# so the seeder doesn't fight permissions on first run.
COPY --from=builder --chown=app:app /app/seed /app/seed
RUN mkdir -p /app/runtime_images && chown app:app /app/runtime_images
# Bring pyproject.toml + uv.lock into the runtime image so `uv sync --frozen`
# in dev mode (override) can install the `dev` extra against the existing
# venv. Keeping these in the runtime image is harmless for production:
# nothing reads them unless `uv sync` is invoked.
COPY --from=builder --chown=app:app /app/pyproject.toml /app/pyproject.toml
COPY --from=builder --chown=app:app /app/uv.lock /app/uv.lock
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request, sys; sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else sys.exit(1)" \
        || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
