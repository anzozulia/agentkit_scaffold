"""
Phase 1 stub. The real CRM (catalog, orders, returns, FAQs, Alembic migrations,
isolated Postgres schema) lands in Phase 2 (CRM-01..CRM-08).

Do NOT add pydantic-settings, sqlalchemy, asyncpg, alembic, polyfactory, or any
HTTP client here in Phase 1 — those are explicit deferrals (D-02 in CONTEXT.md
+ Pitfall #14). The only purpose of this file is to keep the Dockerfile
HEALTHCHECK green.

WR-09 fix: stage `/health` (liveness — process up) and `/ready` (readiness —
dependencies reachable) from day one. Phase 2+ will probe its isolated
Postgres schema inside `/ready` so a degraded CRM reports itself non-ready
instead of silently returning 200 forever.
"""

from fastapi import FastAPI

app = FastAPI(title="AgentKit CRM (Phase 1 stub)")


@app.get("/health")
def health() -> dict[str, bool]:
    """Liveness probe: returns 200 as long as the process is up."""
    return {"ok": True}


@app.get("/ready")
def ready() -> dict[str, bool]:
    """Readiness probe: Phase 2+ probes the CRM Postgres schema here.

    Phase 1 has no dependencies, so the stub returns the same shape as
    /health. Once a real probe lands, this should return {"ok": False}
    with HTTP 503 when the dependency is unreachable.
    """
    return {"ok": True}
