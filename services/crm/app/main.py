"""
Phase 1 stub. The real CRM (catalog, orders, returns, FAQs, Alembic migrations,
isolated Postgres schema) lands in Phase 2 (CRM-01..CRM-08).

Do NOT add pydantic-settings, sqlalchemy, asyncpg, alembic, polyfactory, or any
HTTP client here in Phase 1 — those are explicit deferrals (D-02 in CONTEXT.md
+ Pitfall #14). The only purpose of this file is to keep the Dockerfile
HEALTHCHECK green.
"""

from fastapi import FastAPI

app = FastAPI(title="AgentKit CRM (Phase 1 stub)")


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}
