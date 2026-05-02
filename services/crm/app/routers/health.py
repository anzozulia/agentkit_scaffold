"""Health + readiness probes (Phase 1 D-02 / WR-09 split).

/health = liveness (process is up). NO dependency probe. Used by Docker HEALTHCHECK.
/ready = readiness (Postgres reachable). Returns 503 on failure.

CRITICAL: Do NOT switch the Dockerfile HEALTHCHECK to /ready (RESEARCH §lines 2132-2141).
Cascading restart loops on Postgres flap is the failure mode this avoids.
"""
from __future__ import annotations

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, bool]:
    """Liveness probe — process is up. NO dependency probe (Pitfall: DB outage
    should not cause Docker to flap the container)."""
    return {"ok": True}


@router.get("/ready")
async def ready(request: Request, response: Response) -> dict[str, bool]:
    """Readiness probe — Postgres is reachable via the async pool. Returns 503
    if not (so Compose's depends_on `condition: service_healthy` can gate on it).
    """
    sessionmaker = request.app.state.sessionmaker
    try:
        async with sessionmaker() as session:
            await session.execute(text("SELECT 1"))
        return {"ok": True}
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"ok": False}
