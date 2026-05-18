"""AgentKit CRM — Phase 2.

FastAPI factory:
- @asynccontextmanager lifespan builds engine + sessionmaker on startup; disposes on shutdown.
- Routers: /health, /api/products, /api/orders, /api/returns, /api/customers.
- StaticFiles mount at /api/images served from settings.runtime_images_dir.

Pitfall mitigations applied:
- Pattern 3 (RESEARCH 416-467): atomic startup; engine.dispose() on shutdown.
- Pattern 6 (RESEARCH 552-565): StaticFiles built-in os.commonpath directory-traversal guard.
- Additive Pitfall D (RESEARCH 2183-2188): lifespan keeps startup atomic — no per-step try/except.
"""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.config import settings
from app.routers import customers, health, orders, products, returns

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Startup — build the async engine + sessionmaker; bind to app.state.
    engine: AsyncEngine = create_async_engine(
        str(settings.crm_database_url),
        echo=False,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=5,
    )
    app.state.engine = engine
    app.state.sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    yield
    # Shutdown — dispose the engine cleanly.
    # WR-08: best-effort dispose. If Postgres dies during shutdown (common during
    # `make clean`), engine.dispose() can raise and FastAPI then prints a noisy
    # traceback. The process is exiting anyway — log a warning and move on.
    try:
        await engine.dispose()
    except Exception:
        logger.warning("engine.dispose failed during shutdown", exc_info=True)


app = FastAPI(title="AgentKit CRM", lifespan=lifespan)

# TOOL-01 (Phase 8) — stock HTTP collectors (request count, duration, in-progress).
# Custom CRM collectors out of scope (CONTEXT.md "Claude's Discretion" §"CRM /metrics").
# MUST run at module level — same Starlette constraint as services/backend/app/main.py:198
# (Phase 4 plan 04-09: Starlette refuses add_middleware() after lifespan startup).
Instrumentator().instrument(app).expose(app, include_in_schema=False)

# Routers — health at root (no /api prefix; Dockerfile HEALTHCHECK probes /health);
# every other router is mounted under /api per D-01.
app.include_router(health.router)
app.include_router(products.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(returns.router, prefix="/api")
app.include_router(customers.router, prefix="/api")

# Image serving — D-13 option (a): runtime dir populated by `make seed-crm`.
# StaticFiles built-in os.commonpath guard rejects directory-traversal (RESEARCH §Pattern 6).
app.mount(
    "/api/images",
    StaticFiles(directory=settings.runtime_images_dir),
    name="images",
)
