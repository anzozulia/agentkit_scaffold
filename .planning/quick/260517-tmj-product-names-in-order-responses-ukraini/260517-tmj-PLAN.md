---
quick_id: 260517-tmj
type: quick
mode: quick
description: |
  Snapshot product_name on OrderItem (NOT NULL via non-destructive 3-step migration);
  expose name on ProductAvailability + both backend mirrors; insert a new Ukrainian
  "ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" presentation section (slugs / statuses / datetime /
  UUIDs / money) and 4 verbatim edits to existing prompt sections. All UI rules sourced
  verbatim from UKRAINIAN-PROMPT.md.
plan_path: /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/quick/260517-tmj-product-names-in-order-responses-ukraini/260517-tmj-PLAN.md
source_of_truth: /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/quick/260517-tmj-product-names-in-order-responses-ukraini/UKRAINIAN-PROMPT.md
locked_decisions:
  - D-1 OrderItem.product_name is a SNAPSHOT column (not live join) — mirrors customer_name D-02
  - D-2 Migration is non-destructive ADD NULL -> UPDATE...FROM products -> ALTER NOT NULL (no data wipe)
  - D-3 ProductAvailability gains `name: str` (response-shape only, no migration)
  - D-4 OrderItemRead + OrderItemResponse both get `product_name: str`; OrderItemCreate UNCHANGED
  - D-5 OUT OF SCOPE — embedding full Product row in OrderItemRead; snapshot product_name ONLY
  - D-6 NEW prompt section "ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" inserted between ФОРМАТУВАННЯ and СПИСКИ ТОВАРІВ
  - D-7 4 existing prompt section edits (ЗАМОВЛЕННЯ / РОЗМІЩЕННЯ step 2 / ЧЕКЛІСТ / КОРИСНА ІНФОРМАЦІЯ) all verbatim in UKRAINIAN-PROMPT.md
  - D-8 Status translation tables / datetime "17 травня 2026, 12:09" or "17.05.2026 12:09" / UUID first-8-chars / money грн all LOCKED verbatim
  - D-9 Byte-purity carry — straight ASCII apostrophes U+0027 only; en-dashes U+2013 only
  - D-10 Multi-agent code (app/agents/triage.py, app/agents/subagents/*.py) byte-identical
must_haves:
  - "OrderItem.product_name NOT NULL after migration; all existing rows backfilled via UPDATE...FROM products"
  - "place_order snapshots product_name=prod.name on every new OrderItem (verified via test)"
  - "Renaming a product post-placement leaves the order's product_name unchanged (verified via test)"
  - "OrderResponse.items[*].product_name round-trips through backend CrmClient (place_order / get_order / list_my_orders)"
  - "ProductAvailability + ProductAvailabilityResponse both expose `name: str`; /availability handler populates name=product.name"
  - "Ukrainian prompt has new ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ section between ФОРМАТУВАННЯ and СПИСКИ ТОВАРІВ verbatim from UKRAINIAN-PROMPT.md"
  - "4 existing prompt sections (ЗАМОВЛЕННЯ / РОЗМІЩЕННЯ ЗАМОВЛЕННЯ step 2 / ЧЕКЛІСТ / КОРИСНА ІНФОРМАЦІЯ) updated verbatim"
  - "Byte-purity: zero em-dashes (U+2014) and zero curly apostrophes (U+2019) in the assembled _mono_instructions_uk() body"
  - "app/agents/triage.py + app/agents/subagents/*.py show ZERO diff vs current branch"
  - "pytest -x against full backend + CRM suites green"
  - "Migration is reversible: downgrade() drops the column"
---

<objective>
Add a `product_name` snapshot column to `order_items` (CRM-side), surface `name` in the availability endpoint + both backend response mirrors, and extend the Ukrainian mono-agent prompt with the new "ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" presentation rules (no slugs, translated statuses, Ukrainian datetime, UUID truncation, грн formatting) plus 4 verbatim edits to existing sections.

**UKRAINIAN-PROMPT.md is the verbatim source-of-truth** for both the prompt body and the CRM data invariants. Do NOT paraphrase, abbreviate, or reorder anything inside the triple-backtick blocks. The em-dashes (U+2014) in that file MUST be normalised to en-dashes (U+2013) when copied into seed.py (33 em-dashes in source -> 0 em-dashes in destination) — same convention quick-260517-i8g and quick-260517-k7a established.

Purpose: closes the user-facing leak where orders display `karamel-solona-...` slugs / `pending` / full UUIDs / UTC timestamps / cents instead of human-readable Ukrainian. Snapshot-on-order pattern is the D-02 customer_name carry — agnostic to subsequent product renames.

Output:
1. New alembic revision adding `product_name VARCHAR(255) NOT NULL` to `order_items` with backfill from `products.name`.
2. `OrderItem` model + `OrderItemRead` schema + `place_order` handler + seed all snapshot `product_name=prod.name`.
3. `ProductAvailability` (CRM) + `ProductAvailabilityResponse` (backend mirror) both gain `name: str`; `/availability` handler populates it.
4. `OrderItemResponse` (backend mirror) gains `product_name: str`.
5. `_mono_instructions_uk()` extended with the new ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ section + 4 verbatim edits.
6. CRM tests cover snapshot survival under product rename; backend tests update fixtures so `extra="forbid"` mirrors round-trip.
</objective>

<execution_context>
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/workflows/execute-plan.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/CLAUDE.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/STATE.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/quick/260517-tmj-product-names-in-order-responses-ukraini/UKRAINIAN-PROMPT.md
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/quick/260517-k7a-expose-place-order-get-my-customer-info-/260517-k7a-SUMMARY.md

# Codebase touch-points
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/crm/app/models/order.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/crm/app/schemas/orders.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/crm/app/routers/orders.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/crm/app/routers/products.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/crm/app/seed/orders.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/crm/alembic/versions/be889354607d_initial_crm_schema.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/backend/app/crm/schemas.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/backend/app/agents/seed.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/crm/tests/test_orders.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/crm/tests/test_products.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/backend/tests/test_place_order_tool.py
@/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/backend/tests/test_crm_client.py

<interfaces>
<!-- Contracts the executor needs without re-reading the codebase. -->

services/crm/app/models/order.py:
  imports already include `from sqlalchemy import DateTime, ForeignKey, Index, Integer, String`
  OrderItem class field block ends with `price_cents_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)`
  followed by relationship + __table_args__. ADD product_name BETWEEN price_cents_snapshot and the relationship line.

services/crm/app/schemas/orders.py:
  OrderItemRead has 3 fields (product_slug / quantity / price_cents_snapshot) — ADD product_name.
  OrderItemCreate has 2 fields (product_slug / quantity) — UNCHANGED.

services/crm/app/routers/orders.py:
  place_order at lines 106-115 constructs OrderItem in a list comprehension:
      for it in payload.items:
          prod = products_map[it.product_slug]
          snap = prod.discount_cents if prod.discount_cents is not None else prod.price_cents
          items.append(OrderItem(
              product_id=prod.id,
              product_slug=prod.slug,
              quantity=it.quantity,
              price_cents_snapshot=snap,
          ))
  ADD `product_name=prod.name,` (after product_slug, mirroring slug/name pairing).

services/crm/app/routers/products.py:
  Inline `class ProductAvailability(BaseModel)` at lines 38-42 — slug + in_stock. ADD name.
  Handler at line 112 issues `select(Product.slug, Product.in_stock).where(Product.slug == slug)`.
  EXTEND to also select Product.name; populate `name=product.name` in the return.

services/crm/app/seed/orders.py:
  Lines 79-86 construct OrderItem inside generate_orders. ADD `product_name=prod.name,`.

services/backend/app/crm/schemas.py:
  OrderItemResponse has 3 fields (product_slug / quantity / price_cents_snapshot). ADD product_name.
  ProductAvailabilityResponse has 2 fields (slug / in_stock). ADD name.

services/backend/app/agents/seed.py:
  `_mono_instructions_uk()` returns a multi-section string. New section goes between
  the existing "ФОРМАТУВАННЯ" section (lines 148-156) and "СПИСКИ ТОВАРІВ" section (line 158+).
  Existing ЗАМОВЛЕННЯ section ends at line 111. Existing РОЗМІЩЕННЯ ЗАМОВЛЕННЯ step 2 is at
  lines 118-121. Existing ЧЕКЛІСТ section is at lines 181-193. Existing КОРИСНА ІНФОРМАЦІЯ
  is at lines 207-216.

services/backend/app/crm/client.py (READ-ONLY — already shipped):
  CrmClient.place_order calls `OrderResponse.model_validate(resp.json())` — adding product_name
  to OrderItemResponse means EVERY fixture with non-empty items[] in backend tests must
  include product_name on each item or extra="forbid" mismatch raises ValidationError.

Migration filename convention (services/crm/alembic/versions/):
  Existing file: be889354607d_initial_crm_schema.py (12-char hex + descriptive suffix).
  alembic.ini has file_template commented out — so revision IDs are bare 12-char hex.
  New filename: <12-char-hex>_add_product_name_to_order_items.py — executor may either
  run `cd services/crm && alembic revision -m "add product_name to order_items"` to
  auto-generate, OR hand-create with a fresh hex. Either is acceptable; the test fixture
  doesn't pin the revision id.
</interfaces>

<byte_purity_invariants>
Three byte-purity rules carry from quick-260517-i8g + quick-260517-k7a:

1. **Em-dashes**: UKRAINIAN-PROMPT.md contains 33 em-dashes (U+2014) inside the verbatim
   prompt body. ALL must be normalised to en-dashes (U+2013) when copied into seed.py.
   The post-edit `_mono_instructions_uk()` body MUST contain ZERO U+2014 bytes.

2. **Curly apostrophes**: Source has 0 U+2019. Destination must also have 0. Use ASCII
   U+0027 (`'`) for any apostrophe (e.g. `slug'а`, `slug'и`, `вирішено`).

3. **Cyrillic-only / Latin-only-for-tokens**: Prompt body is Cyrillic; Latin appears only
   inside backticks for tool / field names (e.g. `product_name`, `name`, `get_product`,
   `pending`, `confirmed`).

The verification block has explicit grep gates that fail on regression.
</byte_purity_invariants>

<tasks>

<task type="auto">
  <name>Task 1: CRM-side snapshot — migration + model + schema + handler + seed + CRM tests</name>
  <files>
    services/crm/alembic/versions/&lt;new-hex&gt;_add_product_name_to_order_items.py,
    services/crm/app/models/order.py,
    services/crm/app/schemas/orders.py,
    services/crm/app/routers/orders.py,
    services/crm/app/routers/products.py,
    services/crm/app/seed/orders.py,
    services/crm/tests/test_orders.py,
    services/crm/tests/test_products.py
  </files>
  <action>
**1.1 Migration (NEW file).** Create `services/crm/alembic/versions/<hex>_add_product_name_to_order_items.py`. Generate via `cd services/crm && alembic revision -m "add product_name to order_items"` (preferred — auto-fills revision id + down_revision = `be889354607d`) OR hand-create with a fresh 12-char hex and explicit `down_revision: str = "be889354607d"`. Either way the body MUST be exactly the 3-step non-destructive shape (per UKRAINIAN-PROMPT.md §Migration + D-2):

```python
def upgrade() -> None:
    op.add_column(
        "order_items",
        sa.Column("product_name", sa.String(length=255), nullable=True),
    )
    op.execute(
        """
        UPDATE order_items
        SET product_name = products.name
        FROM products
        WHERE order_items.product_id = products.id
        """,
    )
    op.alter_column("order_items", "product_name", nullable=False)


def downgrade() -> None:
    op.drop_column("order_items", "product_name")
```

Keep `from collections.abc import Sequence` + `import sqlalchemy as sa` + `from alembic import op` + revision metadata header to match `be889354607d_initial_crm_schema.py`'s shape.

**1.2 Model.** In `services/crm/app/models/order.py`, add the new field to `OrderItem` between `price_cents_snapshot` and the `order: Mapped[Order] = relationship(...)` line:

```python
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)  # quick-260517-tmj snapshot (mirrors D-02 customer_name)
```

No new imports needed (`String` is already imported on line 19).

**1.3 Schema.** In `services/crm/app/schemas/orders.py`, add `product_name: str` to `OrderItemRead` BETWEEN `product_slug` and `quantity` (so the field order in the JSON response is slug -> name -> qty -> price). `OrderItemCreate` is UNCHANGED (D-4).

```python
class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")
    product_slug: str
    product_name: str
    quantity: int
    price_cents_snapshot: int
```

**1.4 place_order handler.** In `services/crm/app/routers/orders.py`, at line ~109 inside the `for it in payload.items:` loop where `OrderItem(...)` is constructed, add `product_name=prod.name,` after `product_slug=prod.slug,`:

```python
        items.append(OrderItem(
            product_id=prod.id,
            product_slug=prod.slug,
            product_name=prod.name,       # quick-260517-tmj snapshot (mirrors D-02 customer_name)
            quantity=it.quantity,
            price_cents_snapshot=snap,
        ))
```

**1.5 ProductAvailability + handler.** In `services/crm/app/routers/products.py`:

(a) Extend the inline `ProductAvailability` BaseModel at lines 38-42 — add `name: str` BETWEEN slug and in_stock:

```python
class ProductAvailability(BaseModel):
    """Phase 5 BL-02 — slim availability shape (slug + name + in_stock).
    quick-260517-tmj: added ``name`` so the agent has a human-readable label
    without a second get_product() round-trip."""
    model_config = ConfigDict(extra="forbid")
    slug: str
    name: str
    in_stock: bool
```

(b) Extend the handler at line 112-128. The current SELECT pulls only `(Product.slug, Product.in_stock)`. Add `Product.name`. Update the return so all three fields are populated:

```python
    product = (await session.execute(
        select(Product.slug, Product.name, Product.in_stock).where(Product.slug == slug),
    )).one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail=f"Product '{slug}' not found")
    return ProductAvailability(slug=product.slug, name=product.name, in_stock=product.in_stock)
```

**1.6 Seed.** In `services/crm/app/seed/orders.py`, inside `generate_orders` at lines 79-86 where `OrderItem(...)` is built, add `product_name=prod.name,` after `product_slug=prod.slug,`:

```python
            items.append(OrderItem(
                product_id=prod.id,
                product_slug=prod.slug,
                product_name=prod.name,       # quick-260517-tmj snapshot
                quantity=qty,
                price_cents_snapshot=snap,
                org_id=SINGLE_TENANT_ORG_ID,
            ))
```

**1.7 CRM tests.** In `services/crm/tests/test_orders.py`:

(a) Extend `test_place_order_happy_path` (line 14-36): after the existing `body["items"][0]["price_cents_snapshot"] == 1000` assertion, add:

```python
    assert body["items"][0]["product_name"] == "Яблуко"  # quick-260517-tmj snapshot
```

(b) APPEND a brand-new test that proves the snapshot survives a product rename. Place at end of file:

```python
@pytest.mark.asyncio
async def test_place_order_product_name_snapshot_survives_rename(client, session):
    """quick-260517-tmj: renaming the Product post-placement leaves the
    OrderItem.product_name intact — the snapshot is captured at place-time,
    not joined live. Mirrors the D-02 customer_name denorm pattern."""
    session.add_all([
        Customer(name="Олена", email="olena-snap@example.com", org_id=SINGLE_TENANT_ORG_ID),
        Product(slug="bar-150g", name="Шоколадний батончик 150г",
                price_cents=8000, in_stock=True, org_id=SINGLE_TENANT_ORG_ID),
    ])
    await session.commit()

    # 1. Place an order — product_name should snapshot the original name.
    r = await client.post("/api/orders", json={
        "customer_email": "olena-snap@example.com",
        "items": [{"product_slug": "bar-150g", "quantity": 1}],
    })
    assert r.status_code == 201, r.text
    order_id = r.json()["id"]
    assert r.json()["items"][0]["product_name"] == "Шоколадний батончик 150г"

    # 2. Rename the product (a future re-brand) — Product.name changes.
    from sqlalchemy import update
    await session.execute(
        update(Product).where(Product.slug == "bar-150g").values(
            name="Шоколадний батончик 150г (rebranded)",
        ),
    )
    await session.commit()

    # 3. Re-fetch the order — the OrderItem snapshot must remain the ORIGINAL name.
    r2 = await client.get(f"/api/orders/{order_id}")
    assert r2.status_code == 200
    assert r2.json()["items"][0]["product_name"] == "Шоколадний батончик 150г"
```

(c) In `services/crm/tests/test_products.py`, extend `test_cyrillic_round_trip` (line 119-127) so it ALSO probes the availability endpoint. APPEND a fresh test instead to keep diffs small:

```python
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
```
  </action>
  <verify>
<automated>
# 1. Migration file exists with the prescribed shape (12-char hex + descriptive suffix).
ls services/crm/alembic/versions/*_add_product_name_to_order_items.py | head -1

# 2. Migration body has the 3-step shape + downgrade.
grep -E "op.add_column.*product_name|op.execute|op.alter_column.*product_name.*nullable=False|op.drop_column.*product_name" services/crm/alembic/versions/*_add_product_name_to_order_items.py | wc -l
# Expect: 4 (add_column + execute + alter_column + drop_column)

# 3. Model has the new column.
grep -E "product_name: Mapped\[str\] = mapped_column\(String\(255\), nullable=False\)" services/crm/app/models/order.py
# Expect: 1 match.

# 4. OrderItemRead has product_name; OrderItemCreate does NOT.
grep -c "product_name: str" services/crm/app/schemas/orders.py
# Expect: 1 (in OrderItemRead).

# 5. place_order constructs OrderItem with product_name.
grep -E "product_name=prod.name" services/crm/app/routers/orders.py
# Expect: 1 match.

# 6. ProductAvailability + handler updated.
grep -c "name: str" services/crm/app/routers/products.py
# Expect: >= 1 (the new field).
grep -E "name=product.name" services/crm/app/routers/products.py
# Expect: 1 match.

# 7. Seed snapshots product_name.
grep -E "product_name=prod.name" services/crm/app/seed/orders.py
# Expect: 1 match.

# 8. Apply the migration + run CRM tests.
cd services/crm && uv run alembic upgrade head
cd services/crm && uv run pytest tests/test_orders.py tests/test_products.py -x -q
# Expect: all pass, including the 2 new tests.

# 9. Migration is reversible (apply downgrade then re-apply head — must succeed).
cd services/crm && uv run alembic downgrade -1 && uv run alembic upgrade head
# Expect: both commands exit 0.
</automated>
  </verify>
  <done>
- New migration file exists in `services/crm/alembic/versions/` with the 3-step non-destructive body and a `downgrade()` that drops the column.
- `OrderItem.product_name` is `Mapped[str]` NOT NULL.
- `OrderItemRead.product_name: str` present; `OrderItemCreate` unchanged.
- `place_order` snapshots `product_name=prod.name`; CRM seed does the same.
- `ProductAvailability` + `/availability` handler both expose `name`.
- All CRM tests green (including the 2 new ones — `test_place_order_product_name_snapshot_survives_rename` + `test_product_availability_returns_name`); migration is reversible (downgrade + upgrade both succeed).
  </done>
</task>

<task type="auto">
  <name>Task 2: Backend mirrors + backend test fixture updates</name>
  <files>
    services/backend/app/crm/schemas.py,
    services/backend/tests/test_place_order_tool.py
  </files>
  <action>
**2.1 OrderItemResponse mirror.** In `services/backend/app/crm/schemas.py:OrderItemResponse` (lines 41-45), add `product_name: str` BETWEEN `product_slug` and `quantity` to match the CRM-side field ordering:

```python
class OrderItemResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_slug: str
    product_name: str         # quick-260517-tmj — mirrors CRM OrderItemRead.product_name
    quantity: int
    price_cents_snapshot: int
```

**2.2 ProductAvailabilityResponse mirror.** In the same file, `ProductAvailabilityResponse` (lines 115-119), add `name: str` BETWEEN `slug` and `in_stock`:

```python
class ProductAvailabilityResponse(BaseModel):
    """Phase 5 BL-02 — mirror of CRM's GET /api/products/{slug}/availability.
    quick-260517-tmj: added ``name`` so the agent gets a display label without
    a second get_product() round-trip."""
    model_config = ConfigDict(extra="forbid")
    slug: str
    name: str                 # quick-260517-tmj — mirrors CRM ProductAvailability.name
    in_stock: bool
```

**2.3 test_place_order_tool.py fixture update.** This is the ONLY backend test file that has non-empty `items[]` in its mock CRM responses. `OrderResponse.model_validate(resp.json())` with `OrderItemResponse(extra="forbid")` will REJECT items missing `product_name` — so the existing `test_place_order_happy_path` fixture at lines 38-42 MUST get `product_name` per item.

Edit `fake_response["items"]` in `test_place_order_happy_path` (lines 38-42):

```python
        "items": [
            {"product_slug": "tea-150g", "product_name": "Чай 150г", "quantity": 2, "price_cents_snapshot": 1500},
            {"product_slug": "cookie-pack", "product_name": "Пачка печива", "quantity": 1, "price_cents_snapshot": 1500},
        ],
```

`test_place_order_404_unknown_product`, `test_place_order_409_out_of_stock`, `test_place_order_422_validation_error`, `test_place_order_404_falls_back_to_default_message_on_non_json_body` — these 4 tests return error-body responses (not OrderResponse-shaped), so they do NOT need fixture updates.

**2.4 test_crm_client.py — NO CHANGE NEEDED.** Audit only: every order-shaped fixture in this file uses `"items": []` (empty list — validates trivially under `extra="forbid"`). The new `product_name` requirement adds nothing because there are no item entries to enrich. The verify block below confirms with a grep gate; if it finds non-empty items[] in this file, the executor MUST update those fixtures too. As of the planning snapshot, `wc -l` on the file is 228 and all `items:` lines = `[]`.

**No agent-tool wrapper edits in this task.** The CrmClient.place_order signature is unchanged — only the response shape grew a field. The crm_tools/order.py wrapper passes the dict through.
  </action>
  <verify>
<automated>
# 1. OrderItemResponse + ProductAvailabilityResponse have the new fields.
grep -c "product_name: str" services/backend/app/crm/schemas.py
# Expect: 1 (in OrderItemResponse).
grep -E "name: str\s*#.*quick-260517-tmj" services/backend/app/crm/schemas.py | wc -l
# Expect: 1 (in ProductAvailabilityResponse).

# 2. Mock fixtures in test_place_order_happy_path include product_name.
grep -c '"product_name":' services/backend/tests/test_place_order_tool.py
# Expect: 2 (one per item in fake_response["items"]).

# 3. test_crm_client.py audit — confirm no non-empty items[] fixtures lurking.
# Look for any items-array literal that's NOT [].
grep -nE '"items":\s*\[' services/backend/tests/test_crm_client.py | grep -v '"items": \[\]' | wc -l
# Expect: 0 (every items-array in this file is empty).

# 4. Run the backend tests that exercise the changed mirrors.
cd services/backend && uv run pytest tests/test_place_order_tool.py tests/test_crm_client.py -x -q
# Expect: all pass (5 in test_place_order_tool.py + 5 in test_crm_client.py).

# 5. Full backend suite — sanity-check no other test was relying on the old shape.
cd services/backend && uv run pytest -x -q
# Expect: all green; same passing count as baseline + 0 new failures.
</automated>
  </verify>
  <done>
- `OrderItemResponse.product_name: str` mirror present; `ProductAvailabilityResponse.name: str` mirror present.
- `test_place_order_happy_path` fixture carries `product_name` on both items.
- `test_crm_client.py` confirmed has no non-empty `items[]` fixtures requiring updates (audit grep returns 0).
- `pytest -x` against `services/backend/tests/` green — no regressions in the full suite.
  </done>
</task>

<task type="auto">
  <name>Task 3: Ukrainian prompt — insert ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ section + 4 verbatim edits</name>
  <files>
    services/backend/app/agents/seed.py
  </files>
  <action>
Edit ONLY `_mono_instructions_uk()` in `services/backend/app/agents/seed.py`. Five surgical edits, all sourced VERBATIM from UKRAINIAN-PROMPT.md. **Em-dashes (U+2014) in that file must be normalised to en-dashes (U+2013) during the copy — same convention quick-260517-i8g and quick-260517-k7a established.** Curly apostrophes must remain ASCII U+0027.

**Important — do NOT touch anything else.** The triage and subagent files (`app/agents/triage.py`, `app/agents/subagents/*.py`) MUST show zero diff. The two LOCKED constants (`IDENTITY_BINDING_DIRECTIVE_UK`, `ANTI_HALLUC_MONO_UK`) and the `_assemble` join logic are UNCHANGED.

**Edit A — INSERT new section ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ between ФОРМАТУВАННЯ and СПИСКИ ТОВАРІВ.**

The current body has at lines ~148-158:

```
ФОРМАТУВАННЯ

– Тире – коротке "–", НЕ довге "–".
– Без пробілу перед "." або ",".
[... 5 more lines ...]
– Не згадуй про "тулзи", "API", "базу даних" – пиши як жива людина.

СПИСКИ ТОВАРІВ
```

INSERT, between the blank line that ends ФОРМАТУВАННЯ and the line "СПИСКИ ТОВАРІВ", the entire body of UKRAINIAN-PROMPT.md §"New section — ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" between the triple backticks on lines 25-69 of UKRAINIAN-PROMPT.md. **Copy verbatim**, then normalise:
- Every U+2014 -> U+2013.
- Confirm zero U+2019 introduced (the source has 0; the copy must too).

The inserted block starts with the line `ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ` (no preceding blank — Python's `\n\n` join from the surrounding paragraph supplies the separator) and ends after the last bullet `– Користувачу показуй у гривнях: 230000 → "2300 грн", 7550 → "75.50 грн" (з копійками лише якщо не круге число).`. Follow it with a blank line, then `СПИСКИ ТОВАРІВ`.

**Edit B — APPEND one line to existing ЗАМОВЛЕННЯ section.**

The current ЗАМОВЛЕННЯ section ends at line 111 with `– Не знайдено – повідом і уточни номер.`. After that, append the verbatim line from UKRAINIAN-PROMPT.md §"ЗАМОВЛЕННЯ section — clarify name usage":

```
– Коли показуєш позиції замовлення – використовуй `product_name` з відповіді тулзи, НЕ `product_slug`.
```

(Note: the source uses an em-dash U+2014 in `– Коли`; normalise to en-dash U+2013.)

**Edit C — REPLACE РОЗМІЩЕННЯ ЗАМОВЛЕННЯ step 2 verbatim.**

In the РОЗМІЩЕННЯ ЗАМОВЛЕННЯ section, the current step 2 (lines 118-121):

```
2. ОБОВ'ЯЗКОВО ПЕРЕД ОФОРМЛЕННЯМ перерахуй кошик у відповіді:
   – Назва товару – кількість шт. – ціна
   – Підсумок: загальна сума
   – Запитай: "Оформити?"
```

REPLACE with the verbatim text from UKRAINIAN-PROMPT.md §"РОЗМІЩЕННЯ ЗАМОВЛЕННЯ section — update the confirmation step" (the "Replace with:" block):

```
2. ОБОВ'ЯЗКОВО ПЕРЕД ОФОРМЛЕННЯМ перерахуй кошик у відповіді:
   – Назва товару з поля `name` тулзи (НЕ slug!) – кількість шт. – ціна в гривнях
   – Підсумок: загальна сума в гривнях
   – Запитай: "Оформити?"
```

Apostrophe in `ОБОВ'ЯЗКОВО` is ASCII U+0027 — unchanged.

**Edit D — APPEND 3 lines to ЧЕКЛІСТ ПЕРЕД ВІДПОВІДДЮ.**

After the existing line `– [ ] Перед \`place_order\` – підтвердив кошик з користувачем (товари + кількість + сума + явне "оформити?")` (line ~184), insert the verbatim lines from UKRAINIAN-PROMPT.md §"ЧЕКЛІСТ — add three new lines":

```
– [ ] У відповіді нема ЖОДНОГО slug'а – тільки `name` / `product_name`
– [ ] Усі статуси перекладено (немає `pending` / `shipped` / `label_created` тощо)
– [ ] Дата без "UTC" / часового поясу; UUID скорочено до перших 8 символів
```

Order: directly after the place_order checklist line, before the existing `– [ ] Для каталогових запитів...` line.

**Edit E — APPEND 1 line to КОРИСНА ІНФОРМАЦІЯ.**

After the existing last line of that section (`– Доставка лише в межах України.` at line ~216 / closing line of body), append the verbatim line from UKRAINIAN-PROMPT.md §"КОРИСНА ІНФОРМАЦІЯ — append clarifying lines":

```
– Якщо тулза повернула slug, статус англійською, повний UUID чи дату з "UTC" – перекладай / скорочуй перед відповіддю. Ніколи не показуй ці службові поля сирими.
```

This becomes the final line of the body string (the `body = """..."""` literal). Make sure the triple-quote closer stays on its own line — DO NOT put `"""` on the same line as content.

**Quality gates to self-check before saving:**
- Python file still imports cleanly (no syntax error from a misplaced quote).
- Zero U+2014 anywhere in the file.
- Zero U+2019 anywhere in the file.
- `IDENTITY_BINDING_DIRECTIVE_UK` and `ANTI_HALLUC_MONO_UK` constants are NOT edited.
- The two LOCKED constants are still passed by the closing `_assemble`/`join` call unchanged.
  </action>
  <verify>
<automated>
# 1. The new section header is present, exactly between ФОРМАТУВАННЯ and СПИСКИ ТОВАРІВ.
python3 -c "
import re
body = open('services/backend/app/agents/seed.py', encoding='utf-8').read()
m_pres = re.search(r'ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ', body)
assert m_pres, 'missing ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ header'
m_format = re.search(r'ФОРМАТУВАННЯ', body)
m_lists = re.search(r'СПИСКИ ТОВАРІВ', body)
assert m_format and m_lists and m_pres
assert m_format.start() < m_pres.start() < m_lists.start(), 'ordering broken'
print('section ordering OK')
"

# 2. Five required verbatim phrases land in the new + edited prompt.
grep -F "product_name" services/backend/app/agents/seed.py | wc -l   # in prompt body (slug ban + checklist line + new section)
# Expect: >= 3 (new section's enumeration + ЗАМОВЛЕННЯ append + ЧЕКЛІСТ append).
grep -c '"pending"' services/backend/app/agents/seed.py
# Expect: >= 1 (status table).
grep -c 'label_created' services/backend/app/agents/seed.py
# Expect: >= 2 (status table + ЧЕКЛІСТ).
grep -F "17 травня 2026, 12:09" services/backend/app/agents/seed.py
# Expect: 1.
grep -F "Назва товару з поля \`name\` тулзи" services/backend/app/agents/seed.py
# Expect: 1 (РОЗМІЩЕННЯ step 2 replacement).
grep -F "Якщо тулза повернула slug" services/backend/app/agents/seed.py
# Expect: 1 (КОРИСНА ІНФОРМАЦІЯ append).

# 3. Byte purity — zero em-dashes, zero curly apostrophes anywhere in the file.
python3 -c "
text = open('services/backend/app/agents/seed.py', encoding='utf-8').read()
em = text.count(chr(0x2014))
curly = text.count(chr(0x2019))
print('em-dash count:', em, '| curly-apos count:', curly)
assert em == 0, f'em-dashes present: {em}'
assert curly == 0, f'curly apostrophes present: {curly}'
print('byte-purity OK')
"

# 4. Multi-agent files are byte-identical to the current branch.
git diff -- services/backend/app/agents/triage.py services/backend/app/agents/subagents/ | wc -l
# Expect: 0.

# 5. Backend test suite still green.
cd services/backend && uv run pytest -x -q
# Expect: all pass.

# 6. The constants block is untouched.
grep -n "IDENTITY_BINDING_DIRECTIVE_UK\|ANTI_HALLUC_MONO_UK" services/backend/app/agents/seed.py | wc -l
# Expect: 3 (imports + 2 join references) — same as before the edit.
</automated>
  </verify>
  <done>
- `_mono_instructions_uk()` now contains the new "ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" section verbatim from UKRAINIAN-PROMPT.md lines 25-69, positioned between ФОРМАТУВАННЯ and СПИСКИ ТОВАРІВ.
- 4 verbatim edits to existing sections (ЗАМОВЛЕННЯ append, РОЗМІЩЕННЯ ЗАМОВЛЕННЯ step 2 replacement, ЧЕКЛІСТ 3-line append, КОРИСНА ІНФОРМАЦІЯ 1-line append) all landed.
- Byte purity preserved: 0 em-dashes (U+2014), 0 curly apostrophes (U+2019) in the entire file.
- Multi-agent files (`app/agents/triage.py`, `app/agents/subagents/*.py`) show ZERO diff vs current branch.
- `IDENTITY_BINDING_DIRECTIVE_UK` + `ANTI_HALLUC_MONO_UK` constants UNTOUCHED.
- Full `pytest -x` against `services/backend/tests/` green.
  </done>
</task>

</tasks>

<verification>
**Overall phase check — run from repo root after all 3 tasks land:**

```bash
# CRM-side
cd services/crm && uv run alembic upgrade head && uv run pytest -x -q

# Backend-side
cd ../backend && uv run pytest -x -q

# Migration reversibility
cd ../crm && uv run alembic downgrade -1 && uv run alembic upgrade head

# Byte purity of seed.py
python3 -c "
t = open('services/backend/app/agents/seed.py', encoding='utf-8').read()
assert t.count(chr(0x2014)) == 0, 'em-dash leak'
assert t.count(chr(0x2019)) == 0, 'curly-apos leak'
print('byte purity OK')
"

# Multi-agent byte-identicality
git diff HEAD~ -- services/backend/app/agents/triage.py services/backend/app/agents/subagents/
# Expect: zero output (the 3 commits in this quick task touch none of these files).
```

All must exit 0; multi-agent diff must be empty; both pytest suites must report all-green.
</verification>

<success_criteria>
The quick task is complete when:

1. `order_items.product_name` is NOT NULL in the DB after migration; backfill populated every existing row.
2. `place_order` snapshots `product_name=prod.name` on every new OrderItem; the snapshot survives a subsequent product rename (asserted by `test_place_order_product_name_snapshot_survives_rename`).
3. `OrderResponse.items[*].product_name` round-trips through the backend `CrmClient.place_order` / `get_order` / `list_my_orders` end-to-end (`extra="forbid"` mirror validates).
4. `GET /api/products/{slug}/availability` returns `{slug, name, in_stock}`; backend `ProductAvailabilityResponse` mirrors.
5. `_mono_instructions_uk()` carries the new "ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" section verbatim + the 4 existing-section edits verbatim from UKRAINIAN-PROMPT.md.
6. Byte purity: zero U+2014, zero U+2019 in `services/backend/app/agents/seed.py`.
7. Multi-agent files (`app/agents/triage.py`, `app/agents/subagents/*.py`) byte-identical to current branch.
8. CRM `pytest -x` green; backend `pytest -x` green; migration reversible.
</success_criteria>

<output>
After completion, create `.planning/quick/260517-tmj-product-names-in-order-responses-ukraini/260517-tmj-SUMMARY.md` capturing the 3 commits + the must_haves_verified checklist.
</output>
</content>
</invoke>