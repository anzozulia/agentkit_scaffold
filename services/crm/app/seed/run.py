"""Wipe and reseed the CRM database.

Invoked by `make seed-crm` via `python -m app.seed.run`. Deterministic via a
THREE-source seed (Additive Pitfall A — the Faker class seed, the Faker instance
seed, AND the stdlib random module seed must ALL be set; otherwise generators
that internally use random.choices / random.sample (e.g., orders.py) will drift
even when faker output is identical).

D-07: wipe-and-reseed on every run. TRUNCATE order is children-before-parents
(returns → order_items → orders → customers → products) plus RESTART IDENTITY
CASCADE so any FKs we missed get cascaded and sequences reset.

D-13: copy seed/images/ → settings.runtime_images_dir at the end so the FastAPI
StaticFiles mount (Plan 06) serves /api/images/{slug}.{ext}.
"""
from __future__ import annotations

import asyncio
import json
import random
import shutil

from faker import Faker
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.models.base import SINGLE_TENANT_ORG_ID
from app.models.product import Product
from app.seed.customers import generate_customers
from app.seed.orders import generate_orders
from app.seed.returns import generate_returns

SEED = 42  # locked — same seed twice produces identical data


async def main() -> None:
    print("[seed-crm] starting wipe-and-reseed (D-07)")
    # 1. Determinism: seed BOTH faker AND stdlib random (Additive Pitfall A)
    fake = Faker(["uk_UA"])
    Faker.seed(SEED)            # global Faker class seed
    fake.seed_instance(SEED)    # instance-level seed
    random.seed(SEED)           # stdlib random (used by random.choices, random.sample)

    engine = create_async_engine(str(settings.crm_database_url))
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)

    async with sessionmaker() as session:
        # 2. Wipe (D-07: child-before-parent FK order)
        print("[seed-crm] TRUNCATE returns, order_items, orders, customers, products")
        await session.execute(text(
            "TRUNCATE TABLE returns, order_items, orders, customers, products "
            "RESTART IDENTITY CASCADE"
        ))

        # 3. Load products from fixture
        products_json_path = settings.seed_images_dir.parent / "products.json"
        with products_json_path.open("r", encoding="utf-8") as f:
            product_rows = json.load(f)
        products = [Product(**row, org_id=SINGLE_TENANT_ORG_ID) for row in product_rows]
        session.add_all(products)
        await session.flush()
        print(f"[seed-crm] inserted {len(products)} products")

        # 4. Generate customers (D-06: ~15-20)
        customers = generate_customers(fake, count=18)
        session.add_all(customers)
        await session.flush()
        print(f"[seed-crm] inserted {len(customers)} customers")

        # 5. Generate orders (D-06: 50+ across 30 days, business-hours clustered,
        # status mix, outliers — see app/seed/orders.py for the recipe)
        orders = generate_orders(fake, customers, products, count=55)
        session.add_all(orders)
        await session.flush()
        n_items = sum(len(o.items) for o in orders)
        print(f"[seed-crm] inserted {len(orders)} orders + {n_items} order items")

        # 6. Generate returns (~10% of shipped orders → ~5)
        returns = generate_returns(fake, orders)
        session.add_all(returns)
        await session.flush()
        print(f"[seed-crm] inserted {len(returns)} returns")

        await session.commit()

    # 7. Copy images from baked-in /app/seed/images to runtime mount
    # /app/runtime_images (D-13 option a; FastAPI StaticFiles serves them).
    settings.runtime_images_dir.mkdir(parents=True, exist_ok=True)
    n_images = 0
    for img in settings.seed_images_dir.glob("*"):
        if img.is_file() and img.name != ".gitkeep":
            shutil.copy(img, settings.runtime_images_dir / img.name)
            n_images += 1
    print(f"[seed-crm] copied {n_images} images to {settings.runtime_images_dir}")

    await engine.dispose()
    print("[seed-crm] complete")


if __name__ == "__main__":
    asyncio.run(main())
