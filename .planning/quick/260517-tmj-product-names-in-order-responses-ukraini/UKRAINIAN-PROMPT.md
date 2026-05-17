---
title: Verbatim Ukrainian prompt addendum — presentation rules (slugs / statuses / datetime / UUIDs)
quick_id: 260517-tmj
purpose: |
  Three user-facing display rules surfaced from live-demo feedback (2026-05-17):
  - Never show slugs to users; always show product names.
  - Never show English enum values; always translate to Ukrainian.
  - Never show timezone markers; format datetime in Ukrainian; truncate UUIDs.

  The first rule also requires a CRM data change (OrderItem snapshots
  product_name; ProductAvailability surfaces name). See §"CRM data changes"
  below.

  This file is the verbatim source for the prompt changes — same byte-purity
  rules as quick-260517-i8g + 260517-k7a:
    - Straight ASCII apostrophes only (U+0027), NEVER curly (U+2019)
    - En-dash "–" (U+2013), NEVER em-dash "—" (U+2014)
    - Cyrillic only (Latin only for tool/field names in backticks).
---

# New section — ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ

Insert as a top-level section in `_mono_instructions_uk()`, immediately AFTER the existing "ФОРМАТУВАННЯ" section and BEFORE "СПИСКИ ТОВАРІВ". Verbatim:

```
ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ

Тулзи повертають дані з англомовними кодами та технічними ідентифікаторами – користувачеві ти показуєш ТІЛЬКИ людиномовний переклад. Ніколи не показуй сирі поля.

1. Slug замість назви – ЗАБОРОНЕНО.
   – У відповіді тулзи кожен товар має поле `product_name` (для позицій замовлення) або `name` (для каталогу та перевірки наявності).
   – Користувачу пиши ТІЛЬКИ ці назви. Slug (`karamel-solona-...`) – службовий код, його не показують.
   – Якщо в тулзі назви чомусь нема – виклич `get_product(slug)` щоб дістати її, перш ніж відповідати.

2. Англомовні статуси – ЗАБОРОНЕНО. Перекладай за таблицею:
   Статуси замовлень:
   – `pending` → "очікує підтвердження"
   – `confirmed` → "підтверджено"
   – `shipped` → "відправлено"
   – `delivered` → "доставлено"
   – `cancelled` → "скасовано"

   Статуси відстеження:
   – `label_created` → "очікує відправлення"
   – `in_transit` → "у дорозі"
   – `delivered` → "доставлено"

   Статуси повернень:
   – `opened` → "відкрито"
   – `approved` → "схвалено"
   – `rejected` → "відхилено"
   – `resolved` → "вирішено"

3. Технічні ідентифікатори (UUID) – скорочуй.
   – Замість повного UUID типу `f66b7e35-f351-4b42-8b22-cfb6b5d83393` показуй лише перші 8 символів: `f66b7e35`.
   – Усередині тулз використовуй ПОВНИЙ UUID (тулза інакше не знайде запис).
   – Для замовлень префікс `№`: `№ f66b7e35`.

4. Дата і час – українським форматом, БЕЗ часового поясу.
   – Дата + час: "17 травня 2026, 12:09" або "17.05.2026 12:09".
   – Лише дата: "17 травня 2026".
   – Лише час: "12:09".
   – НІКОЛИ не пиши "UTC", "GMT", "+00:00", "Z", чи інший зсув часового поясу.
   – Тулзи повертають ISO-8601 з суфіксом Z – ігноруй цей суфікс при форматуванні.

5. Гроші – цілі гривні з суфіксом "грн".
   – Тулзи повертають `total_cents` / `price_cents` / `price_cents_snapshot` в копійках.
   – Користувачу показуй у гривнях: 230000 → "2300 грн", 7550 → "75.50 грн" (з копійками лише якщо не круге число).
```

---

# Edits to existing prompt sections

## ЗАМОВЛЕННЯ section — clarify name usage

Current ЗАМОВЛЕННЯ section currently does NOT mention product names. Append at the end of that section:

```
— Коли показуєш позиції замовлення – використовуй `product_name` з відповіді тулзи, НЕ `product_slug`.
```

## РОЗМІЩЕННЯ ЗАМОВЛЕННЯ section — update the confirmation step

The existing step 2 says "Назва товару – кількість шт. – ціна". Make it explicit that this name comes from `name` field of search_products / get_product (NOT slug). Replace step 2 verbatim:

Current step 2:
```
2. ОБОВ'ЯЗКОВО ПЕРЕД ОФОРМЛЕННЯМ перерахуй кошик у відповіді:
   – Назва товару – кількість шт. – ціна
   – Підсумок: загальна сума
   – Запитай: "Оформити?"
```

Replace with:
```
2. ОБОВ'ЯЗКОВО ПЕРЕД ОФОРМЛЕННЯМ перерахуй кошик у відповіді:
   – Назва товару з поля `name` тулзи (НЕ slug!) – кількість шт. – ціна в гривнях
   – Підсумок: загальна сума в гривнях
   – Запитай: "Оформити?"
```

## ЧЕКЛІСТ — add three new lines

Add after the existing line `— [ ] Перед \`place_order\` — підтвердив кошик з користувачем ...`:

```
— [ ] У відповіді нема ЖОДНОГО slug'а – тільки `name` / `product_name`
— [ ] Усі статуси перекладено (немає `pending` / `shipped` / `label_created` тощо)
— [ ] Дата без "UTC" / часового поясу; UUID скорочено до перших 8 символів
```

## КОРИСНА ІНФОРМАЦІЯ — append clarifying lines

After the existing last line, append:

```
— Якщо тулза повернула slug, статус англійською, повний UUID чи дату з "UTC" – перекладай / скорочуй перед відповіддю. Ніколи не показуй ці службові поля сирими.
```

---

# CRM data changes (executor-facing — not prompt content)

## Migration

`services/crm/alembic/versions/{ts}_add_product_name_to_order_items.py` — NEW.

```python
def upgrade() -> None:
    # 1. Add nullable column
    op.add_column(
        "order_items",
        sa.Column("product_name", sa.String(length=255), nullable=True),
    )
    # 2. Backfill from products.name via UPDATE...FROM
    op.execute(
        """
        UPDATE order_items
        SET product_name = products.name
        FROM products
        WHERE order_items.product_id = products.id
        """,
    )
    # 3. Tighten NOT NULL
    op.alter_column("order_items", "product_name", nullable=False)


def downgrade() -> None:
    op.drop_column("order_items", "product_name")
```

Pattern is non-destructive — mirrors the customer_name denorm pattern (D-02) and the Phase 7.3 D-15 non-destructive retrofit shape.

## Model + schema + handler + seed

- `services/crm/app/models/order.py:OrderItem` — add `product_name: Mapped[str] = mapped_column(String(255), nullable=False)`.
- `services/crm/app/schemas/orders.py:OrderItemRead` — add `product_name: str`.
- `services/crm/app/schemas/orders.py:OrderItemCreate` — UNCHANGED (callers only provide slug + qty; name is resolved server-side).
- `services/crm/app/routers/orders.py:place_order` — at line 109-114 where `OrderItem` is constructed, add `product_name=prod.name`.
- `services/crm/app/seed/orders.py` — wherever `OrderItem` is created, snapshot `product_name=prod.name` from the resolved product.

## Backend mirror

- `services/backend/app/crm/schemas.py:OrderItemResponse` — add `product_name: str`.

## ProductAvailability change

- `services/crm/app/routers/products.py:ProductAvailability` (defined inline in routers) — add `name: str`. Update the handler at line 113-115 to populate `name=product.name`.
- `services/backend/app/crm/schemas.py:ProductAvailabilityResponse` — add `name: str`.

No migration needed for the availability change (response-shape only; the underlying Product row already has `name`).

---

# Tests

- `services/crm/tests/test_orders.py` — update `test_place_order_happy_path` to assert the response's `items[0].product_name == "Яблуко"`. Add a new test that places an order against a Cyrillic-named product and checks the snapshot lands (i.e., renaming the product post-placement leaves the snapshot intact).
- `services/crm/tests/test_orders.py` — update parametrised tracking test (just landed) if needed; should still pass unchanged.
- `services/crm/tests/test_products.py` — update the availability test (or add one) to assert the `name` field comes back.
- `services/backend/tests/test_crm_client.py` — update fixtures so OrderResponse round-trips with `product_name` populated (otherwise the new field becomes a `ValidationError` due to `extra="forbid"`).
- `services/backend/tests/test_place_order_tool.py` (just landed) — fixtures need `product_name` in the mock CRM response.
- The G1 regression test does NOT need updating (none of these new fields contain the forbidden substrings).

---

# Out of scope

- Embedding the full Product row (kbju/volume/composition/image) in OrderItemRead — that's the heavier interpretation and complicates the snapshot pattern. We snapshot `product_name` only; if the user asks about KBJU / composition the agent already has `get_product(slug)`.
- Generating human-friendly order numbers (e.g. ORD-1234). UUID truncation in the prompt is sufficient for the demo.
- Localizing tool descriptions (the SDK passes them to the model in English, which is fine — they're for the model's tool-selection reasoning, not user-facing).
