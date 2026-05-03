"""Health, readiness, and metrics endpoint tests — Phase 3 D-19 + ROADMAP SC1.

Phase 1 stub (`test_health_returns_ok`) is preserved verbatim. Phase 3 extends:
- /health stays as the no-DB-probe liveness check (Phase 1 D-02 / WR-09)
- /ready performs SELECT 1 against the Postgres pool (Plan 08 + D-19)
- /metrics exposes the 6 Prometheus collectors registered by Plan 07 (Pitfall #18)
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient

from app.main import app


def test_health_returns_ok() -> None:
    """Phase 1 stub — /health is a no-DB liveness probe; always 200."""
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


@pytest.mark.asyncio
async def test_ready_returns_ok_with_live_postgres(client: AsyncClient) -> None:
    """Phase 3 D-19: /ready performs SELECT 1 against the Postgres pool.

    The `client` fixture binds engine + sessionmaker to app.state, so /ready's
    `request.app.state.sessionmaker` lookup succeeds and SELECT 1 runs against
    the agentkit_test DB.
    """
    resp = await client.get("/ready")
    assert resp.status_code == 200, f"unexpected /ready status: {resp.status_code} body={resp.text}"
    assert resp.json() == {"ok": True}


@pytest.mark.asyncio
async def test_metrics_exposes_all_six_custom_collectors(client: AsyncClient) -> None:
    """ROADMAP Phase 3 SC1: /metrics exposes Prometheus collectors.

    All 6 custom collectors from Plan 07 obs.metrics MUST be present in the
    Prometheus exposition format text response — even with zero observations
    (Pitfall #18 mitigation).
    """
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    body = resp.text

    # The 6 custom collectors — names match Plan 07 obs.metrics module-level instances.
    # Histograms in Prometheus exposition emit `<name>_bucket`, `<name>_count`, `<name>_sum`.
    # Counters emit `<name>` (with optional labels) and `<name>_total` for client-set names.
    # We grep for the metric NAME (without _bucket/_count/_total suffix) — that string
    # appears in the HELP line regardless of metric type.
    expected_collectors = [
        "db_pool_in_use",
        "ai_turn_duration_seconds",
        "ai_tool_call_duration_seconds",
        "conversations_total",
        "turns_total",
        "tool_calls_total",
    ]
    missing = [c for c in expected_collectors if c not in body]
    assert not missing, f"/metrics missing collectors: {missing}\nbody={body[:500]}..."


@pytest.mark.asyncio
async def test_metrics_includes_stock_http_metrics(client: AsyncClient) -> None:
    """prometheus-fastapi-instrumentator (Plan 07 register) adds stock HTTP metrics.

    Trigger an HTTP request first so the instrumentator records at least one observation.
    """
    # Trigger any endpoint to ensure HTTP metrics get observations.
    await client.get("/health")
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    body = resp.text
    # Instrumentator default names — stable across versions; documented in
    # prometheus-fastapi-instrumentator README.
    assert "http_request_duration_seconds" in body or "http_requests_total" in body, (
        f"prometheus-fastapi-instrumentator stock metrics missing\nbody={body[:500]}..."
    )
