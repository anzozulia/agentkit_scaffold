"""Quick-260517-k7a — coverage for the new place_order tool body + CrmClient.place_order.

Mirrors test_crm_client.py's httpx.MockTransport idiom. Tests cover:
- happy path (201 -> typed OrderResponse dump)
- 404 -> unknown_product
- 409 -> out_of_stock
- 422 -> validation_error
- 404 fallback wording when CRM body is non-JSON

The wrapper-level tool body is NOT exercised directly (no AgentContext
fixture is in scope at the unit-test layer); that's covered by the agent
factory test in test_agent_factory.py asserting the tool is present.
"""
from __future__ import annotations

import json as _json
import uuid

import httpx
import pytest

from app.crm.client import CrmClient


@pytest.mark.asyncio
async def test_place_order_happy_path() -> None:
    """201 OK -> typed Pydantic dump containing id, status, total_cents, items."""
    customer_id = uuid.uuid4()
    order_id = uuid.uuid4()
    fake_response = {
        "id": str(order_id),
        "customer_id": str(customer_id),
        "customer_name": "Alice",
        "customer_email": "alice@demo.local",
        "status": "pending",
        "total_cents": 4500,
        "placed_at": "2026-05-17T12:00:00Z",
        "items": [
            {"product_slug": "tea-150g", "product_name": "Чай 150г",
             "quantity": 2, "price_cents_snapshot": 1500},
            {"product_slug": "cookie-pack", "product_name": "Пачка печива",
             "quantity": 1, "price_cents_snapshot": 1500},
        ],
    }

    captured_body: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/orders"
        assert request.method == "POST"
        captured_body.update(_json.loads(request.content))
        return httpx.Response(201, json=fake_response)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.place_order(
            customer_id=customer_id,
            items=[
                {"product_slug": "tea-150g", "quantity": 2},
                {"product_slug": "cookie-pack", "quantity": 1},
            ],
        )

    assert result["id"] == str(order_id)
    assert result["status"] == "pending"
    assert result["total_cents"] == 4500
    assert len(result["items"]) == 2
    assert "error" not in result
    # Identity flows in via the kwarg, not as a top-level item field.
    assert captured_body["customer_id"] == str(customer_id)
    assert captured_body["items"] == [
        {"product_slug": "tea-150g", "quantity": 2},
        {"product_slug": "cookie-pack", "quantity": 1},
    ]


@pytest.mark.asyncio
async def test_place_order_404_unknown_product() -> None:
    """CRM 404 -> ``{"error": "unknown_product", "message": ...}``."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "Unknown products: ['fake-slug']"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.place_order(
            customer_id=uuid.uuid4(),
            items=[{"product_slug": "fake-slug", "quantity": 1}],
        )

    assert result == {
        "error": "unknown_product",
        "message": "Unknown products: ['fake-slug']",
    }


@pytest.mark.asyncio
async def test_place_order_409_out_of_stock() -> None:
    """CRM 409 -> ``{"error": "out_of_stock", "message": ...}``."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"detail": "Out of stock: ['tea-150g']"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.place_order(
            customer_id=uuid.uuid4(),
            items=[{"product_slug": "tea-150g", "quantity": 1}],
        )

    assert result == {
        "error": "out_of_stock",
        "message": "Out of stock: ['tea-150g']",
    }


@pytest.mark.asyncio
async def test_place_order_422_validation_error() -> None:
    """CRM 422 -> ``{"error": "validation_error", "message": ...}``.

    Triggered when the request body fails Pydantic constraints
    (e.g., quantity > 100 or items list > 20).
    """
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            422, json={"detail": "Input should be less than or equal to 100"},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.place_order(
            customer_id=uuid.uuid4(),
            items=[{"product_slug": "tea-150g", "quantity": 999}],
        )

    assert result == {
        "error": "validation_error",
        "message": "Input should be less than or equal to 100",
    }


@pytest.mark.asyncio
async def test_place_order_404_falls_back_to_default_message_on_non_json_body() -> None:
    """``_safe_detail`` returns None on non-JSON body -> fallback wording lands."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="not json")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.place_order(
            customer_id=uuid.uuid4(),
            items=[{"product_slug": "any", "quantity": 1}],
        )

    assert result == {"error": "unknown_product", "message": "Unknown product"}
