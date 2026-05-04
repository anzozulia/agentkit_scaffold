"""CrmClient tests — covers D-15 happy path + error path (httpx MockTransport).

Populated in plan 05-02 (Wave 1).
"""
from __future__ import annotations

import uuid

import httpx
import pytest

from app.crm.client import CrmClient


@pytest.mark.asyncio
async def test_get_order_returns_order_dict() -> None:
    """D-15 happy: 200 OK -> typed Pydantic model, dumped to JSON-serialisable dict."""
    order_id = uuid.uuid4()
    fake_response = {
        "id": str(order_id),
        "customer_id": str(uuid.uuid4()),
        "customer_name": "Alice",
        "customer_email": "alice@example.com",
        "status": "shipped",
        "total_cents": 5000,
        "placed_at": "2026-05-04T12:00:00Z",
        "items": [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == f"/api/orders/{order_id}"
        return httpx.Response(200, json=fake_response)

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.get_order(order_id)
    assert result["id"] == str(order_id)
    assert "error" not in result


@pytest.mark.asyncio
async def test_get_order_404_returns_error_dict() -> None:
    """D-15 error: HTTPStatusError -> {error, message} dict (no exception)."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="Order not found")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.get_order(uuid.uuid4())
    assert result == {"error": 404, "message": "Order not found"}
