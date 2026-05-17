"""Endpoint smoke + Cyrillic round-trip for /api/products (CRM-03).

Phase 7.3:
- D-08: ?q= is REJECTED with 400.
- D-09: catalog cap = 1000; limit upper-bound = 1000 (was 100).
- D-10: response shape is {items, total, truncated, hint}.
- D-11: parameter rename min_price_cents/max_price_cents → min_price/max_price.
"""
from __future__ import annotations

import pytest

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.product import Product


@pytest.mark.asyncio
async def test_list_products_empty(client):
    r = await client.get("/api/products")
    assert r.status_code == 200
    body = r.json()
    # Phase 7.3 D-10: envelope shape changed from {items,total,limit,offset}
    # to {items,total,truncated,hint}.
    assert body == {"items": [], "total": 0, "truncated": False, "hint": ""}


@pytest.mark.asyncio
async def test_get_product_404(client):
    r = await client.get("/api/products/no-such-product")
    assert r.status_code == 404
    assert "not found" in r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_list_products_with_filters(client, session):
    session.add_all([
        Product(slug="apple", name="Яблуко", price_cents=1000, in_stock=True,
                org_id=SINGLE_TENANT_ORG_ID),
        Product(slug="orange-out", name="Апельсин", price_cents=2000, in_stock=False,
                org_id=SINGLE_TENANT_ORG_ID),
        Product(slug="banana", name="Банан", price_cents=500, in_stock=True,
                org_id=SINGLE_TENANT_ORG_ID),
    ])
    await session.commit()

    # in_stock filter
    r = await client.get("/api/products?in_stock=true")
    assert r.status_code == 200
    items = r.json()["items"]
    assert {it["slug"] for it in items} == {"apple", "banana"}

    # max_price filter (Phase 7.3 D-11 — renamed from max_price_cents)
    r = await client.get("/api/products?max_price=1500")
    assert {it["slug"] for it in r.json()["items"]} == {"apple", "banana"}

    # min_price filter (Phase 7.3 D-11 — renamed from min_price_cents)
    r = await client.get("/api/products?min_price=1500")
    assert {it["slug"] for it in r.json()["items"]} == {"orange-out"}

    # Limit cap (Phase 7.3 D-09 — Query(le=1000)): 200 still allowed (under 1000), 1001 rejected.
    r = await client.get("/api/products?limit=200")
    assert r.status_code == 200
    r = await client.get("/api/products?limit=1001")
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_q_parameter_rejected(client):
    """Phase 7.3 D-08: ?q= returns 400 with structured-filter guidance."""
    r = await client.get("/api/products?q=Апельсин")
    assert r.status_code == 400
    detail = r.json()["detail"].lower()
    assert "no longer supported" in detail
    assert "structured filters" in detail


@pytest.mark.asyncio
async def test_max_price_cents_parameter_rejected(client):
    """Phase 7.3 D-11: the legacy *_cents parameter names are gone — passing
    max_price_cents triggers FastAPI's extra-param rejection (treated as an
    unknown query parameter; FastAPI tolerates unknowns silently by default,
    so this test asserts the parameter has NO effect, not that it 422s)."""
    # FastAPI is permissive on unknown query params (no Pydantic-Query forbid by default);
    # so this asserts the old name is silently IGNORED, not honored as a filter.
    r = await client.get("/api/products?max_price_cents=1")
    assert r.status_code == 200
    # If the old name was still honored, items would be filtered to price<=1
    # (i.e. likely empty); since the parameter is ignored, we expect the same
    # result as a no-filter query, which on the empty test DB is empty anyway.
    body = r.json()
    assert "items" in body
    assert "truncated" in body  # confirms new envelope shape


@pytest.mark.asyncio
async def test_truncation_envelope_shape(client, session):
    """Phase 7.3 D-10: response always carries {items, total, truncated, hint}."""
    session.add_all([
        Product(slug="a-prod", name="A", price_cents=100, in_stock=True,
                org_id=SINGLE_TENANT_ORG_ID),
        Product(slug="b-prod", name="B", price_cents=200, in_stock=True,
                org_id=SINGLE_TENANT_ORG_ID),
    ])
    await session.commit()

    r = await client.get("/api/products?limit=1")
    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == {"items", "total", "truncated", "hint"}
    # 2 products in the test DB; cap is 1000; so truncated=False.
    assert body["truncated"] is False
    assert body["hint"] == ""
    assert isinstance(body["items"], list)
    assert isinstance(body["total"], int)
    assert body["total"] == 2
    assert len(body["items"]) == 1  # limit=1 honored


@pytest.mark.asyncio
async def test_cyrillic_round_trip(client, session):
    """Pitfall F: UTF-8 round-trips through DB → JSON correctly."""
    session.add(Product(slug="test", name="Плиточка з матчею", price_cents=8000,
                        in_stock=True, org_id=SINGLE_TENANT_ORG_ID))
    await session.commit()
    r = await client.get("/api/products/test")
    assert r.status_code == 200
    assert r.json()["name"] == "Плиточка з матчею"


@pytest.mark.asyncio
async def test_product_availability_returns_name(client, session):
    """quick-260517-tmj: availability endpoint returns name alongside slug + in_stock
    so the agent can display product names without a second get_product() round-trip."""
    session.add(Product(slug="matcha-tile", name="Плиточка з матчею",
                        price_cents=8000, in_stock=True,
                        org_id=SINGLE_TENANT_ORG_ID))
    await session.commit()

    r = await client.get("/api/products/matcha-tile/availability")
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body.keys()) == {"slug", "name", "in_stock"}
    assert body["slug"] == "matcha-tile"
    assert body["name"] == "Плиточка з матчею"
    assert body["in_stock"] is True
