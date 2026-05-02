"""Endpoint smoke for /api/images (StaticFiles mount + path traversal guard)."""
from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_image_404_for_unknown_slug(client):
    r = await client.get("/api/images/no-such-product.png")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_image_path_traversal_blocked(client):
    """T-2-06-01: StaticFiles os.commonpath guard rejects directory traversal.

    A request like /api/images/../../../etc/passwd must be rejected — Starlette's
    commonpath guard rejects paths that escape the StaticFiles directory. The exact
    status code depends on whether Starlette's URL normalisation collapses the
    traversal before routing (404 — no matching route) or the StaticFiles handler
    catches it (404/400 from the os.commonpath check).
    """
    r = await client.get("/api/images/../../../etc/passwd")
    assert r.status_code in (404, 400)
