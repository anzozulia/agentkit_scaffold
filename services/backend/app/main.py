"""AgentKit Backend — Phase 3.

Module-level FastAPI factory (D-13 — no create_app() factory function;
TestClient(app) works directly). Lifespan-managed engine + sessionmaker +
Prometheus collector registration + db-pool tick task.

Routes:
- /health (liveness; no DB probe — Phase 1 WR-09 / D-02 split)
- /ready (readiness; SELECT 1 against the Postgres pool — D-19)
- /metrics (Prometheus exposition; Plan 07 obs.metrics mounts it)
- /api/admin/auth/login (public; Plan 06)
- /api/admin/auth/{logout,me} (bearer-protected via router-level dep; Plan 06)

BEND-07 single-worker note: in-process pubsub (Phase 5 ConversationBus,
Phase 6 admin WS) depends on a single uvicorn worker. The Dockerfile CMD
(Plan 01) pins --workers 1; documented swap path = ConversationBus interface
for Redis pubsub. This module assumes single-worker semantics for app.state
fan-out (engine, sessionmaker bound once at startup).

Pitfall mitigations:
- Pattern 7 (CRM main.py): atomic startup; engine.dispose() best-effort on shutdown (WR-08)
- Pitfall #8 (session lifecycle): get_session is yielded inside `async with` (db.py)
- Pitfall #18 (Grafana cold-start): all 6 obs collectors registered (Plan 07)
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from openai import AsyncOpenAI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

# Side-effect imports: the persistence models package has to be imported so
# all 7 model modules register into Base.metadata at process start. This is
# also done by alembic/env.py at migration time; doing it here too means
# TestClient(app) sees the full metadata without needing alembic.
#
# Use the `... as _models` form (binds only `_models`, not `app`) so mypy
# doesn't see a bare side-effect-import line that would bind `app` as a
# module in the local namespace — which would then flag the subsequent
# module-level FastAPI instance as Incompatible-types Module vs FastAPI.
import app.persistence.models as _models  # noqa: F401
from app.api.admin import admin_router
from app.api.chatkit import chatkit_protected_router, chatkit_session_router
from app.chatkit.server import AgentKitServer
from app.crm.client import CrmClient
from app.obs.logging import configure_structlog, make_correlation_id_middleware
from app.obs.metrics import db_pool_in_use
from app.obs.metrics import register as register_metrics
from app.pubsub.bus import ConversationBus
from app.settings import settings

logger = logging.getLogger(__name__)


async def _db_pool_tick(engine: AsyncEngine, interval_seconds: float = 5.0) -> None:
    """Background task: tick db_pool_in_use to the pool's checked-out count.

    Polls every `interval_seconds`. Runs for the lifetime of the app and is
    cancelled on shutdown via the lifespan finally block.
    """
    while True:  # pragma: no cover — loop body exercised; loop condition not testable
        try:
            db_pool_in_use.set(engine.pool.checkedout())  # type: ignore[attr-defined]
        except Exception:
            logger.warning("db_pool_in_use update failed", exc_info=True)
        await asyncio.sleep(interval_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # ---- Startup ----
    # BL-06: pre-declare every resource that the finally block touches so a
    # failure during steps 2-5 (e.g. create_async_engine raises, AgentKitServer
    # raises, httpx.AsyncClient ctor raises, /v1/models block CancelledError)
    # cannot trigger UnboundLocalError inside the finally block — that would
    # mask the original startup error and leak any partially-bound resources.
    engine: AsyncEngine | None = None
    crm_http: httpx.AsyncClient | None = None
    db_pool_task: asyncio.Task[None] | None = None

    try:
        # 1. Structlog FIRST so subsequent startup logs are structured.
        configure_structlog(settings)

        # 2. Engine + sessionmaker; pool params match CRM precedent (D-14).
        engine = create_async_engine(
            str(settings.backend_database_url),
            echo=False,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=5,
        )
        app.state.engine = engine
        app.state.sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

        # 3. ChatKit server (Phase 4 D-09 + D-19) — single AgentKitServer instance
        #    bound to app.state. Stateless aside from the echo Agent reference; Phase 5
        #    extends with hooks but the construction shape stays the same.
        #    Constructed AFTER sessionmaker because the per-request AgentKitContext
        #    (built by app/api/chatkit.py handlers) reads context.db_session from a
        #    SessionDep that depends on app.state.sessionmaker.
        app.state.chatkit_server = AgentKitServer()

        # 4a. Phase 5 D-25 — in-process ConversationBus (no DB dep, pure asyncio).
        #     Single-worker uvicorn dependency (BEND-07 / Pitfall #3); swappable
        #     to Redis pub/sub via the same interface for commercial forks.
        app.state.bus = ConversationBus()

        # 4b. Phase 5 D-15 — singleton httpx.AsyncClient + CrmClient wrapper.
        #     timeout=10.0 (Phase 8 may tune via Grafana data); no automatic
        #     retries (errors surface to the LLM via D-15 error-as-tool-result
        #     convention). Closed best-effort in the finally block below.
        crm_http = httpx.AsyncClient(
            base_url=str(settings.crm_base_url),
            timeout=10.0,
        )
        app.state.crm_client = CrmClient(crm_http)

        # 4c. Phase 5 D-14 — dynamic /v1/models load with fallback.
        #     Phase 6 will validate agent_config.model saves against this list.
        #     NO periodic refresh in v1; demos must boot offline-first, so any
        #     failure (auth error, network, empty result) falls back to D-04 seed.
        openai_client = AsyncOpenAI(api_key=settings.openai_api_key.get_secret_value())
        try:
            page = await openai_client.models.list()
            all_ids = [m.id async for m in page]
            available = sorted(m for m in all_ids if m.startswith("gpt-5"))
            if not available:
                # IN-02: surface the unfiltered count so an operator can see why
                # the list became empty (a model-family rebrand silently empties
                # this list and triggers the D-04 fallback).
                logger.warning(
                    "OpenAI returned %d models but none matched 'gpt-5*' prefix; "
                    "falling back to D-04 seed",
                    len(all_ids),
                )
                raise RuntimeError("No GPT-5 models in /v1/models response")
            app.state.available_models = available
        except Exception as exc:  # noqa: BLE001 - explicit catch-all for offline-first boot per D-14
            logger.warning(
                "OpenAI /v1/models fetch failed; using D-04 seed fallback: %s",
                exc,
            )
            app.state.available_models = ["gpt-5.4", "gpt-5.4-mini"]
        finally:
            await openai_client.close()

        # 5. Spawn the db_pool gauge tick task. (register_metrics is invoked at
        #    module level below — Starlette forbids add_middleware() once the
        #    app has started, and Instrumentator() calls app.add_middleware().)
        db_pool_task = asyncio.create_task(_db_pool_tick(engine))

        # ---- Run ----
        yield
    finally:
        # ---- Shutdown ----
        # BL-06: every cleanup is guarded with `is not None` so a failure
        # earlier in the try block does not turn into a NameError that masks
        # the original exception.
        if db_pool_task is not None:
            db_pool_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await db_pool_task

        # Phase 5: close the CRM HTTP client (best-effort; same WR-08-style
        # try/except as engine.dispose() — failure must not mask an earlier
        # shutdown error or print a noisy traceback during `make clean`).
        if crm_http is not None:
            try:
                await crm_http.aclose()
            except Exception:  # noqa: BLE001
                logger.warning("crm_http.aclose failed during shutdown", exc_info=True)

        # WR-08: best-effort dispose. If Postgres dies during shutdown (common
        # during `make clean`), engine.dispose() can raise and FastAPI then
        # prints a noisy traceback. The process is exiting anyway — log a
        # warning and move on.
        if engine is not None:
            try:
                await engine.dispose()
            except Exception:
                logger.warning("engine.dispose failed during shutdown", exc_info=True)


# D-13 — module-level FastAPI app, no factory function.
app = FastAPI(title="AgentKit Backend", lifespan=lifespan)


# Mount /metrics + Instrumentator (Plan 07 register_metrics).
# MUST run at module level (before any request is served) — Starlette raises
# `RuntimeError: Cannot add middleware after an application has started` if
# Instrumentator().instrument(app) (which calls app.add_middleware()) is
# invoked from inside the lifespan startup. The custom collectors are module-
# level globals registered at import time, so /metrics surfaces them whether
# this is wired in lifespan or at module scope; moving the wiring out of
# lifespan is the correctness fix. (Rule 1 deviation — see SUMMARY.md.)
register_metrics(app)


# ---- CORSMiddleware (Phase 4 D-10) ----
# MUST run AFTER register_metrics so /metrics works without CORS preflight,
# and BEFORE the correlation-ID middleware so CORS headers are set on EVERY
# response including 401/422 from inner handlers (D-10 + RESEARCH §10.2).
#
# allow_credentials=True is MANDATORY for the user-session cookie to traverse
# cross-origin requests from Phase 7's user-FE on :5173 to backend on :8000.
# This is INCOMPATIBLE with allow_origins=["*"] (browser-rejected with credentials),
# which is why frontend_origins is an explicit CSV-parsed allowlist (Phase 4 D-12).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=[],
)


# Correlation-ID ASGI middleware (D-11). Sets request_id contextvar on each
# request; structlog processor in app.obs.logging picks it up automatically.
app.middleware("http")(make_correlation_id_middleware())


# ---- Top-level routes (NOT under /api/admin) ----


@app.get("/health")
async def health() -> dict[str, bool]:
    """Liveness probe — process is up. NO DB probe (Pitfall: DB outage should
    not cause Docker to flap the container).

    Mirrors services/crm/app/routers/health.py /health contract.
    """
    return {"ok": True}


@app.get("/ready")
async def ready(request: Request, response: Response) -> dict[str, bool]:
    """Readiness probe — Postgres reachable via the async pool (D-19).

    Returns 503 if not. Plan 01's Dockerfile HEALTHCHECK probes /ready.
    Mirrors services/crm/app/routers/health.py /ready contract.
    """
    sessionmaker: Any = request.app.state.sessionmaker
    try:
        async with sessionmaker() as session:
            await session.execute(text("SELECT 1"))
        return {"ok": True}
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"ok": False}


# ---- Routers ----

# /api/admin/* (Plan 06). The admin_router applies router-level
# Depends(get_current_admin) to everything except /auth/login.
app.include_router(admin_router, prefix="/api")

# /api/chatkit/* (Plan 04). chatkit_session_router has NO cookie dep (it ISSUES
# the cookie at /session); chatkit_protected_router applies router-level
# Depends(get_user_session) covering POST '', POST/PUT /attachments/{id}/upload,
# GET /attachments/{id}/content. Sibling-mount under the same /api prefix
# because both routers carry prefix="/chatkit" themselves (RESEARCH §3.2).
app.include_router(chatkit_session_router, prefix="/api")
app.include_router(chatkit_protected_router, prefix="/api")
