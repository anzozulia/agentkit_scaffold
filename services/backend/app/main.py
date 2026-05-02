"""
Phase 1 stub. The real app factory + lifespan + persistence + ChatKit + agents
land in Phase 3 (BEND-01..BEND-08), Phase 4 (CHAT-*), Phase 5 (AI-*).

Do NOT add pydantic-settings, structlog, or /metrics here in Phase 1 — those
are explicit deferrals (D-02 in CONTEXT.md). The only purpose of this file
is to keep the Dockerfile HEALTHCHECK green.
"""

from fastapi import FastAPI

app = FastAPI(title="AgentKit Backend (Phase 1 stub)")


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}
