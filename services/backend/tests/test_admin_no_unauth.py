"""401 inheritance check — Phase 6 Plan 06-06 / REST-06 / AUTH-04 inheritance.

Every Phase 6 admin REST endpoint MUST return 401 without a bearer (Phase 3
D-10 inheritance via authenticated_router mount). The WS endpoint is OUTSIDE
authenticated_router by design (D-48 — subprotocol auth in handler) and is
covered by test_admin_ws_conversation.py::test_no_bearer_closes_1008.
"""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/admin/conversations"),
        ("GET", f"/api/admin/conversations/{uuid.uuid4()}"),
        ("GET", "/api/admin/agents"),
        ("GET", "/api/admin/agents/models"),
        ("PATCH", "/api/admin/agents/triage"),
        ("GET", "/api/admin/stats/overview"),
    ],
)
@pytest.mark.asyncio
async def test_endpoint_returns_401_without_bearer(
    client: AsyncClient, method: str, path: str
) -> None:
    """REST-06 / AUTH-04: every Phase 6 REST endpoint requires a bearer."""
    if method == "GET":
        resp = await client.get(path)
    elif method == "PATCH":
        resp = await client.patch(path, json={"model": "gpt-5.4"})
    else:
        pytest.fail(f"unsupported method {method}")
    assert resp.status_code == 401, (
        f"{method} {path} should be 401 without bearer; got {resp.status_code}"
    )


@pytest.mark.asyncio
async def test_invalid_bearer_returns_401(client: AsyncClient) -> None:
    """REST-06 / AUTH-04: invalid bearer → 401 (no enumeration vector)."""
    resp = await client.get(
        "/api/admin/conversations",
        headers={"Authorization": "Bearer not-a-jwt"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_logout_returns_401_without_bearer(client: AsyncClient) -> None:
    """AUTH-06 server-side scope (Phase 6 carry-forward verification, B1).

    POST /api/admin/auth/logout was already shipped by Phase 3 D-10 (returns 204
    on success). The FE-side scope of AUTH-06 (storing the JWT, redirecting on
    401) is Phase 7 per CONTEXT.md D-45. Phase 6's contribution to AUTH-06 is
    verifying the server-side endpoint remains 401-protected via authenticated_router
    inheritance — i.e., this test gives AUTH-06 its Phase 6 verification footprint
    even though no new endpoint code was added in Phase 6.
    """
    resp = await client.post("/api/admin/auth/logout")
    assert resp.status_code == 401, (
        f"AUTH-06 server-side scope: POST /api/admin/auth/logout without bearer "
        f"should be 401 (Phase 3 D-10 authenticated_router inheritance); got {resp.status_code}"
    )
