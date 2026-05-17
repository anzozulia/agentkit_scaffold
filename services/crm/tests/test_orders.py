"""Endpoint smoke for /api/orders (CRM-04, D-02, D-08)."""
from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.customer import Customer
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product


@pytest.mark.asyncio
async def test_place_order_happy_path(client, session):
    """POST /api/orders happy path — resolves customer + product, snapshots prices, returns 201."""
    session.add_all([
        Customer(name="Анна Іваненко", email="anna@example.com", org_id=SINGLE_TENANT_ORG_ID),
        Product(slug="apple", name="Яблуко", price_cents=1000, in_stock=True,
                org_id=SINGLE_TENANT_ORG_ID),
    ])
    await session.commit()

    r = await client.post("/api/orders", json={
        "customer_email": "anna@example.com",
        "items": [{"product_slug": "apple", "quantity": 2}],
    })
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["customer_name"] == "Анна Іваненко"  # D-02 denorm
    assert body["customer_email"] == "anna@example.com"
    assert body["status"] == "pending"
    assert body["total_cents"] == 2000  # 1000 * 2
    assert len(body["items"]) == 1
    assert body["items"][0]["product_slug"] == "apple"
    assert body["items"][0]["price_cents_snapshot"] == 1000


@pytest.mark.asyncio
async def test_place_order_400_no_customer(client):
    """Neither customer_id nor customer_email provided → 400."""
    r = await client.post("/api/orders", json={"items": [{"product_slug": "x", "quantity": 1}]})
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_place_order_404_unknown_customer(client):
    """customer_email points to nonexistent customer → 404."""
    r = await client.post("/api/orders", json={
        "customer_email": "nobody@example.com",
        "items": [{"product_slug": "x", "quantity": 1}],
    })
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_place_order_422_empty_items(client):
    """items list is empty → Pydantic 422 (Field(min_length=1))."""
    r = await client.post("/api/orders", json={
        "customer_email": "anna@example.com",
        "items": [],
    })
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_cancel_order_409_when_shipped(client, session):
    """D-08: cancel returns 409 when order is in {CANCELLED, SHIPPED}."""
    cust = Customer(name="Petro", email="petro@example.com", org_id=SINGLE_TENANT_ORG_ID)
    prod = Product(slug="x", name="X", price_cents=100, in_stock=True,
                   org_id=SINGLE_TENANT_ORG_ID)
    session.add_all([cust, prod])
    await session.flush()
    order = Order(
        customer_id=cust.id, customer_name=cust.name, customer_email=cust.email,
        status=OrderStatus.SHIPPED, total_cents=100,
        placed_at=datetime.now(UTC),
        org_id=SINGLE_TENANT_ORG_ID,
        items=[OrderItem(
            product_id=prod.id, product_slug="x", quantity=1, price_cents_snapshot=100,
            org_id=SINGLE_TENANT_ORG_ID,
        )],
    )
    session.add(order)
    await session.commit()

    r = await client.post(f"/api/orders/{order.id}/cancel")
    assert r.status_code == 409
    assert "shipped" in r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_cancel_order_happy_path(client, session):
    """Cancel a PENDING order → status becomes CANCELLED."""
    cust = Customer(name="P", email="p@example.com", org_id=SINGLE_TENANT_ORG_ID)
    prod = Product(slug="y", name="Y", price_cents=50, in_stock=True,
                   org_id=SINGLE_TENANT_ORG_ID)
    session.add_all([cust, prod])
    await session.flush()
    order = Order(
        customer_id=cust.id, customer_name=cust.name, customer_email=cust.email,
        status=OrderStatus.PENDING, total_cents=50,
        placed_at=datetime.now(UTC),
        org_id=SINGLE_TENANT_ORG_ID,
        items=[OrderItem(
            product_id=prod.id, product_slug="y", quantity=1, price_cents_snapshot=50,
            org_id=SINGLE_TENANT_ORG_ID,
        )],
    )
    session.add(order)
    await session.commit()

    r = await client.post(f"/api/orders/{order.id}/cancel")
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_list_orders_by_customer_name_ilike(client, session):
    """D-02: case-insensitive ILIKE on denormalised Order.customer_name."""
    cust = Customer(name="Олена Мельник", email="olena@example.com",
                    org_id=SINGLE_TENANT_ORG_ID)
    prod = Product(slug="z", name="Z", price_cents=100, in_stock=True,
                   org_id=SINGLE_TENANT_ORG_ID)
    session.add_all([cust, prod])
    await session.flush()
    order = Order(
        customer_id=cust.id, customer_name=cust.name, customer_email=cust.email,
        status=OrderStatus.PENDING, total_cents=100,
        placed_at=datetime.now(UTC),
        org_id=SINGLE_TENANT_ORG_ID,
        items=[OrderItem(
            product_id=prod.id, product_slug="z", quantity=1, price_cents_snapshot=100,
            org_id=SINGLE_TENANT_ORG_ID,
        )],
    )
    session.add(order)
    await session.commit()

    # Lowercase ILIKE matches Cyrillic
    r = await client.get("/api/orders?customer_name=олена")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["customer_name"] == "Олена Мельник"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("order_status", "expected_tracking_status"),
    [
        (OrderStatus.PENDING, "label_created"),
        (OrderStatus.CONFIRMED, "label_created"),
        (OrderStatus.SHIPPED, "in_transit"),
        (OrderStatus.DELIVERED, "delivered"),
    ],
)
async def test_get_order_tracking_success_statuses(
    client, session, order_status, expected_tracking_status,
):
    """GET /api/orders/{id}/tracking covers every non-cancelled status.

    Regression for the OrderStatus.PAID typo at routers/orders.py:194 — the
    status_map referenced a non-existent enum member, so the endpoint crashed
    with AttributeError on EVERY tracking lookup regardless of order status.
    Parametrised across all 4 success statuses so the next contract drift gets
    caught by the test suite, not by a confused demo user.
    """
    cust = Customer(name="T", email=f"t-{order_status.value}@example.com",
                    org_id=SINGLE_TENANT_ORG_ID)
    prod = Product(slug=f"trk-{order_status.value}", name="Trk",
                   price_cents=100, in_stock=True, org_id=SINGLE_TENANT_ORG_ID)
    session.add_all([cust, prod])
    await session.flush()
    order = Order(
        customer_id=cust.id, customer_name=cust.name, customer_email=cust.email,
        status=order_status, total_cents=100,
        placed_at=datetime.now(UTC),
        org_id=SINGLE_TENANT_ORG_ID,
        items=[OrderItem(
            product_id=prod.id, product_slug=prod.slug, quantity=1,
            price_cents_snapshot=100, org_id=SINGLE_TENANT_ORG_ID,
        )],
    )
    session.add(order)
    await session.commit()

    r = await client.get(f"/api/orders/{order.id}/tracking")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == expected_tracking_status
    assert body["carrier"] == "DemoExpress"
    assert body["tracking_number"].startswith("TR-")


@pytest.mark.asyncio
async def test_get_order_tracking_409_when_cancelled(client, session):
    """Cancelled orders have no tracking — 409 per the docstring contract."""
    cust = Customer(name="C", email="c@example.com", org_id=SINGLE_TENANT_ORG_ID)
    prod = Product(slug="trk-cancel", name="Trk", price_cents=100,
                   in_stock=True, org_id=SINGLE_TENANT_ORG_ID)
    session.add_all([cust, prod])
    await session.flush()
    order = Order(
        customer_id=cust.id, customer_name=cust.name, customer_email=cust.email,
        status=OrderStatus.CANCELLED, total_cents=100,
        placed_at=datetime.now(UTC),
        org_id=SINGLE_TENANT_ORG_ID,
        items=[OrderItem(
            product_id=prod.id, product_slug=prod.slug, quantity=1,
            price_cents_snapshot=100, org_id=SINGLE_TENANT_ORG_ID,
        )],
    )
    session.add(order)
    await session.commit()

    r = await client.get(f"/api/orders/{order.id}/tracking")
    assert r.status_code == 409
