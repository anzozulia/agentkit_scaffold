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


# ---- BL-01 contract drift sentinel: CRM-shaped product round-trip ----

@pytest.mark.asyncio
async def test_get_product_round_trips_crm_shaped_payload() -> None:
    """BL-01: ProductResponse must mirror services/crm/app/schemas/products.py
    (ProductRead) — same field set, same types. Failing this test means the
    backend mirror has drifted from the CRM source-of-truth."""
    product_id = uuid.uuid4()
    crm_payload = {
        "id": str(product_id),
        "slug": "moroccan-tea-150g",
        "name": "Moroccan tea 150g",
        "kbju": "K:0/B:0/J:0/U:0",
        "volume": "150g",
        "composition": "tea, mint",
        "price_cents": 1299,
        "discount_cents": None,
        "in_stock": True,
        "image_filename": "moroccan-tea.png",
        "created_at": "2026-05-04T12:00:00Z",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/products/moroccan-tea-150g"
        return httpx.Response(200, json=crm_payload)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.get_product("moroccan-tea-150g")
    assert "error" not in result
    assert result["id"] == str(product_id)
    assert result["slug"] == "moroccan-tea-150g"
    assert result["image_filename"] == "moroccan-tea.png"
    assert result["price_cents"] == 1299


@pytest.mark.asyncio
async def test_list_orders_returns_page_envelope() -> None:
    """BL-03: CRM /api/orders returns Page[OrderRead] envelope, not a bare list.
    The client must extract .items and dump them as {orders, total}."""
    customer_id = uuid.uuid4()
    crm_envelope = {
        "items": [
            {
                "id": str(uuid.uuid4()),
                "customer_id": str(customer_id),
                "customer_name": "Alice",
                "customer_email": "alice@example.com",
                "status": "shipped",
                "total_cents": 5000,
                "placed_at": "2026-05-04T12:00:00Z",
                "items": [],
            },
        ],
        "total": 1,
        "limit": 20,
        "offset": 0,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/orders"
        assert request.url.params.get("customer_name") == "Alice"
        return httpx.Response(200, json=crm_envelope)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.list_orders_by_customer_name("Alice")
    assert "error" not in result
    assert isinstance(result["orders"], list)
    assert len(result["orders"]) == 1
    assert result["orders"][0]["customer_name"] == "Alice"
    assert result["total"] == 1
