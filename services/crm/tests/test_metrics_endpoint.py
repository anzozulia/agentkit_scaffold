"""TOOL-01 — CRM exposes /metrics in Prometheus exposition format.

Mirrors services/backend/app/obs/metrics.py + the test surface that backend
tests already cover. Custom CRM collectors are out of scope for v1 (CONTEXT.md
Discretion §"CRM /metrics"); stock HTTP suffices for per-service uptime + 4xx/5xx panels.
"""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_metrics_endpoint_exposes_prometheus_format():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Hit a real route first so Instrumentator records at least one observation.
        await client.get("/health")
        resp = await client.get("/metrics")
    assert resp.status_code == 200
    assert "text/plain" in resp.headers["content-type"]
    # Stock Instrumentator collectors should appear after at least one request:
    assert "http_requests_total" in resp.text or "http_request_duration" in resp.text


@pytest.mark.asyncio
async def test_metrics_endpoint_not_in_openapi():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json().get("paths", {})
    assert "/metrics" not in paths, "/metrics must not appear in OpenAPI schema (include_in_schema=False)"
