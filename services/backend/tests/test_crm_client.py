"""CrmClient tests — covers D-15 happy path + error path (httpx MockTransport).

Populated in plan 05-02 (Wave 1). Phase 7.3:
- ``get_order`` now requires ``expected_customer_id`` kwarg (Discretion #2).
- ``list_orders_by_customer_name`` renamed to ``list_my_orders(customer_id=...)``;
  CRM filter is ``GET /api/orders?customer_id=<uuid>``.
- ``ProductsTruncatedPage`` mirror is exercised by search_products (BL-01
  contract drift sentinel).
"""
from __future__ import annotations

import uuid

import httpx
import pytest

from app.crm.client import CrmClient


@pytest.mark.asyncio
async def test_get_order_returns_order_dict() -> None:
    """D-15 happy: 200 OK -> typed Pydantic model, dumped to JSON-serialisable dict.

    Phase 7.3: pass ``expected_customer_id`` matching the response so the
    ownership check passes."""
    customer_id = uuid.uuid4()
    order_id = uuid.uuid4()
    fake_response = {
        "id": str(order_id),
        "customer_id": str(customer_id),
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
        result = await client.get_order(
            order_id, expected_customer_id=customer_id,
        )
    assert result["id"] == str(order_id)
    assert "error" not in result


@pytest.mark.asyncio
async def test_get_order_404_returns_canonical_owner_mismatch_shape() -> None:
    """D-15 error path + BL-03: a CRM 404 is normalised to the canonical
    owner-mismatch 404-shape ``{"error": "order_not_found", "message": "Order
    not found"}`` so genuinely-missing and cross-customer access are
    byte-for-byte indistinguishable from the LLM's view.

    Previously this asserted the upstream HTTP-status int + verbatim CRM
    message (``{"error": 404, "message": "Order not found"}``); that surface
    let the LLM distinguish "doesn't exist" from "belongs to another
    customer" by message wording, defeating D-Discretion #2's locked "no
    existence leak" contract."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="Order abc-123 not found")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.get_order(
            uuid.uuid4(), expected_customer_id=uuid.uuid4(),
        )
    assert result == {"error": "order_not_found", "message": "Order not found"}


@pytest.mark.asyncio
async def test_get_order_owner_mismatch_returns_canonical_404() -> None:
    """Phase 7.3 Discretion #2: cross-customer access returns the canonical
    404-shape ``{"error": "order_not_found", "message": "Order not found"}``."""
    bound_cid = uuid.UUID("11111111-1111-1111-1111-111111111111")
    other_cid = uuid.UUID("22222222-2222-2222-2222-222222222222")
    order_id = uuid.uuid4()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "id": str(order_id),
            "customer_id": str(other_cid),
            "customer_name": "Bob",
            "customer_email": "bob@example.com",
            "status": "shipped",
            "total_cents": 1000,
            "placed_at": "2026-05-04T12:00:00Z",
            "items": [],
        })

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.get_order(
            order_id, expected_customer_id=bound_cid,
        )
    assert result == {"error": "order_not_found", "message": "Order not found"}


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
async def test_list_my_orders_filters_by_customer_id() -> None:
    """Phase 7.3: list_my_orders calls GET /api/orders?customer_id=<uuid>
    (the existing Phase 2 D-02 filter). Returns ``{orders, total}`` envelope."""
    customer_id = uuid.uuid4()
    seen_params: dict[str, str] = {}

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
        for k, v in request.url.params.items():
            seen_params[k] = v
        return httpx.Response(200, json=crm_envelope)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.list_my_orders(customer_id=customer_id)

    assert seen_params.get("customer_id") == str(customer_id)
    # Phase 7.3: the legacy customer_name filter must NOT be sent.
    assert "customer_name" not in seen_params
    assert "error" not in result
    assert isinstance(result["orders"], list)
    assert len(result["orders"]) == 1
    assert result["orders"][0]["customer_id"] == str(customer_id)
    assert result["total"] == 1


@pytest.mark.asyncio
async def test_search_products_returns_truncation_envelope() -> None:
    """Phase 7.3 D-10: search_products parses the new {items, total, truncated, hint}
    envelope returned by CRM /api/products. Verifies the legacy *_cents/q params
    are NOT sent on the wire."""
    crm_envelope = {
        "items": [],
        "total": 0,
        "truncated": False,
        "hint": "",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/products"
        # Phase 7.3: legacy *_cents and q parameter names must NOT be sent.
        assert "min_price_cents" not in request.url.params
        assert "max_price_cents" not in request.url.params
        assert "q" not in request.url.params
        # New names should be present.
        assert request.url.params.get("min_price") == "100"
        assert request.url.params.get("max_price") == "500"
        return httpx.Response(200, json=crm_envelope)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://crm:8000",
    ) as http:
        client = CrmClient(http)
        result = await client.search_products(min_price=100, max_price=500)

    assert "error" not in result
    assert set(result.keys()) == {"items", "total", "truncated", "hint"}
    assert result["truncated"] is False
    assert result["hint"] == ""
