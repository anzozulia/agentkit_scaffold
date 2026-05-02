"""
Phase 1 stub. The real app factory + lifespan + persistence + ChatKit + agents
land in Phase 3 (BEND-01..BEND-08), Phase 4 (CHAT-*), Phase 5 (AI-*).

Do NOT add pydantic-settings, structlog, or /metrics here in Phase 1 — those
are explicit deferrals (D-02 in CONTEXT.md). The only purpose of this file
is to keep the Dockerfile HEALTHCHECK green.

WR-09 fix: stage `/health` (liveness — process up) and `/ready` (readiness —
dependencies reachable) from day one. Phase 3+ will probe Postgres + Redis
inside `/ready` so a degraded backend reports itself non-ready instead of
silently returning 200 forever. The Dockerfile HEALTHCHECK still targets
`/health` in Phase 1 because no dependencies exist yet; downstream phases
should switch the HEALTHCHECK to `/ready` once the readiness probe has
real signal.
"""

from fastapi import FastAPI

app = FastAPI(title="AgentKit Backend (Phase 1 stub)")


@app.get("/health")
def health() -> dict[str, bool]:
    """Liveness probe: returns 200 as long as the process is up."""
    return {"ok": True}


@app.get("/ready")
def ready() -> dict[str, bool]:
    """Readiness probe: Phase 3+ probes Postgres + Redis here.

    Phase 1 has no dependencies, so the stub returns the same shape as
    /health. Once a real probe lands, this should return {"ok": False}
    with HTTP 503 when any dependency is unreachable.
    """
    return {"ok": True}
