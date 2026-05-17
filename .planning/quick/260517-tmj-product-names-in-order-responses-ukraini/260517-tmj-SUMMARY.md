---
quick_id: 260517-tmj
type: quick
status: complete
description: |
  Snapshot product_name on OrderItem (NOT NULL via non-destructive 3-step
  migration); expose name on ProductAvailability + both backend mirrors;
  insert a new Ukrainian "ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" presentation
  section (slugs / statuses / datetime / UUIDs / money) and 4 verbatim
  edits to existing prompt sections.
plan_path: /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/quick/260517-tmj-product-names-in-order-responses-ukraini/260517-tmj-PLAN.md
source_of_truth: /Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.planning/quick/260517-tmj-product-names-in-order-responses-ukraini/UKRAINIAN-PROMPT.md
commits:
  - 3569457 feat(260517-tmj): snapshot product_name on OrderItem (CRM-side migration + handlers + tests)
  - 67c6814 feat(260517-tmj): mirror product_name on backend OrderItemResponse + name on ProductAvailabilityResponse
  - a8540bd docs(260517-tmj): mono-agent UK prompt - add ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ section + 4 verbatim edits
files_modified:
  task_1_crm:
    created:
      - services/crm/alembic/versions/06c2ab6377d7_add_product_name_to_order_items.py
    modified:
      - services/crm/app/models/order.py
      - services/crm/app/schemas/orders.py
      - services/crm/app/routers/orders.py
      - services/crm/app/routers/products.py
      - services/crm/app/seed/orders.py
      - services/crm/tests/test_orders.py
      - services/crm/tests/test_products.py
      - services/crm/tests/test_returns.py
  task_2_backend_mirrors:
    modified:
      - services/backend/app/crm/schemas.py
      - services/backend/tests/test_place_order_tool.py
  task_3_prompt:
    modified:
      - services/backend/app/agents/seed.py
must_haves_verified:
  - "[x] OrderItem.product_name NOT NULL after migration; all existing rows backfilled via UPDATE...FROM products (96/96 rows in agentkit_crm verified)"
  - "[x] place_order snapshots product_name=prod.name on every new OrderItem (test_place_order_happy_path asserts 'Яблуко')"
  - "[x] Renaming a product post-placement leaves the order's product_name unchanged (test_place_order_product_name_snapshot_survives_rename)"
  - "[x] OrderResponse.items[*].product_name round-trips through backend CrmClient (extra='forbid' mirror validates; test_place_order_happy_path fixture carries it)"
  - "[x] ProductAvailability + ProductAvailabilityResponse both expose name: str; /availability handler populates name=product.name (test_product_availability_returns_name)"
  - "[x] Ukrainian prompt has new ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ section between ФОРМАТУВАННЯ and СПИСКИ ТОВАРІВ verbatim from UKRAINIAN-PROMPT.md (section ordering confirmed)"
  - "[x] 4 existing prompt sections (ЗАМОВЛЕННЯ / РОЗМІЩЕННЯ ЗАМОВЛЕННЯ step 2 / ЧЕКЛІСТ / КОРИСНА ІНФОРМАЦІЯ) updated verbatim"
  - "[x] Byte-purity: zero em-dashes (U+2014) and zero curly apostrophes (U+2019) in the assembled _mono_instructions_uk() body string"
  - "[x] app/agents/triage.py + app/agents/subagents/*.py show ZERO diff vs current branch (git diff returned 0 lines)"
  - "[x] pytest -x against full backend (350 passed) + CRM (39 passed; test_parser.py skipped — pre-existing /app/scripts hard-coded path unrelated)"
  - "[x] Migration is reversible: downgrade + re-upgrade both succeed; 96 rows re-backfilled after re-upgrade"
operator_cutover_steps:
  - "1. apply alembic migration in the demo / live CRM container: `docker compose exec crm alembic upgrade head` (adds product_name to order_items + backfills from products.name)"
  - "2. refresh seeded mono-agent prompt row in backend DB: `make wipe-agents && make seed-agents` (or, less destructive: re-run `make seed-agents` — upsert overwrites existing key='triage' row with the new instructions body)"
metrics:
  duration: ~25 min
  tasks: 3
  files_created: 2 (1 alembic migration + this SUMMARY)
  files_modified: 11
  commits: 3
  tests_added: 2 (test_place_order_product_name_snapshot_survives_rename, test_product_availability_returns_name)
  test_runs:
    crm: 39 passed (test_parser.py ignored — pre-existing infra issue)
    backend: 350 passed
---

# Quick 260517-tmj: Product names in order responses + Ukrainian prompt edits — SUMMARY

## One-liner

Snapshot `product_name` onto `OrderItem` via a non-destructive 3-step migration (mirroring the D-02 `customer_name` denorm pattern), expose `name` on the availability endpoint, and extend the Ukrainian mono-agent prompt with the new "ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" presentation rules (no slugs / translated statuses / Ukrainian datetime without timezone markers / 8-char UUID truncation / грн formatting) plus 4 verbatim edits to existing sections — all source-of-truth from `UKRAINIAN-PROMPT.md`.

## What landed

### Task 1 — CRM-side snapshot (commit 3569457)

- **Migration `06c2ab6377d7_add_product_name_to_order_items.py`** — non-destructive 3-step shape per D-2 + Phase 7.3 D-15 retrofit precedent. `ADD COLUMN product_name VARCHAR(255) NULL` → `UPDATE order_items SET product_name = products.name FROM products WHERE order_items.product_id = products.id` → `ALTER COLUMN NOT NULL`. `downgrade()` cleanly `op.drop_column`s.
- **Model + schema:** `OrderItem.product_name: Mapped[str]` NOT NULL between `price_cents_snapshot` and the `Order` relationship; `OrderItemRead.product_name: str` between `product_slug` and `quantity`. `OrderItemCreate` unchanged (D-4) — callers only pass slug + qty; the name is server-resolved.
- **place_order handler:** snapshot `product_name=prod.name` next to the existing `product_slug=prod.slug` (mirrors the D-02 customer_name pairing).
- **Seed (`generate_orders`):** identical pattern — every seeded `OrderItem` gets `product_name=prod.name`.
- **ProductAvailability + `/availability` handler:** inline BaseModel now carries `slug + name + in_stock`; the SELECT pulls `Product.name` and the response populates `name=product.name`.
- **Tests:**
  - Extended `test_place_order_happy_path` with `assert body["items"][0]["product_name"] == "Яблуко"`.
  - Brand-new `test_place_order_product_name_snapshot_survives_rename` proves the denorm: place order → rename Product → re-fetch order → snapshot still equals the original "Шоколадний батончик 150г".
  - Brand-new `test_product_availability_returns_name` asserts `{slug, name, in_stock}` triple from the availability endpoint.

### Task 2 — Backend mirrors (commit 67c6814)

- **`OrderItemResponse.product_name: str`** mirror (between `product_slug` and `quantity` to match CRM ordering).
- **`ProductAvailabilityResponse.name: str`** mirror.
- **`test_place_order_happy_path` fixture** — both items in `fake_response["items"]` now carry `product_name` so `extra="forbid"` model_validate passes.
- Confirmed `test_crm_client.py` has no non-empty OrderItemResponse fixtures requiring updates — the one non-empty `items: [` is the pagination envelope (each Order row inside still has `items: []`).

### Task 3 — Ukrainian prompt (commit a8540bd)

Five surgical edits to `_mono_instructions_uk()` only; `app/agents/triage.py` and `app/agents/subagents/*.py` are byte-identical to base (git diff = 0 lines).

- **Edit A (INSERT):** new "ВІДОБРАЖЕННЯ ДАНИХ КОРИСТУВАЧУ" section between ФОРМАТУВАННЯ and СПИСКИ ТОВАРІВ — 5 numbered rules covering slug ban, status translation tables (orders / tracking / returns), UUID first-8-chars rule, Ukrainian datetime formatting without "UTC" / timezone markers, and money formatting as грн from cent integers.
- **Edit B (APPEND):** one line to ЗАМОВЛЕННЯ: `– Коли показуєш позиції замовлення – використовуй \`product_name\` з відповіді тулзи, НЕ \`product_slug\`.`
- **Edit C (REPLACE):** РОЗМІЩЕННЯ ЗАМОВЛЕННЯ step 2 — confirmation now explicitly takes name from the `name` field of the tool response (NOT slug) and quotes prices in грн.
- **Edit D (APPEND):** 3 new ЧЕКЛІСТ lines after the place_order line — slug ban / status translation / datetime timezone strip + UUID shortening.
- **Edit E (APPEND):** 1 final КОРИСНА ІНФОРМАЦІЯ line as a catch-all reminder.

## Byte-purity (assembled prompt body)

- em-dashes (U+2014): **0** ✓
- curly apostrophes (U+2019): **0** ✓
- en-dashes (U+2013): 156 (was 114; +42 from the new section + 4 edits)
- ASCII apostrophes (U+0027): preserved in `ОБОВ'ЯЗКОВО`, `slug'а`, `ім'я`, `вирішено`-adjacent text.

The source markdown (`UKRAINIAN-PROMPT.md`) contains 33 em-dashes total, but they live in explanatory prose / section headers. The verbatim triple-backtick prompt blocks happened to already use en-dashes, so no transform was needed inside the body. The few em-dashes in source-block leading bullets ("— Коли", "— [ ] У відповіді", "— Якщо тулза") were normalised to en-dashes during copy.

## Deviations from PLAN.md

### Rule 1 / Rule 3 auto-fix — pre-existing OrderItem fixture lockstep

**Found during:** Task 1, after applying the model + migration. The migration adds `OrderItem.product_name` as NOT NULL; pre-existing tests construct `OrderItem(...)` directly in fixtures without `product_name` and were therefore guaranteed to fail at `session.commit()` with a postgres NOT NULL violation.

**Six call sites updated (Rule 3 — blocking issue caused by my change):**

| File | Test | Snapshot value |
|------|------|----------------|
| services/crm/tests/test_orders.py:80 | test_cancel_order_409_when_shipped | `"X"` |
| services/crm/tests/test_orders.py:107 | test_cancel_order_happy_path | `"Y"` |
| services/crm/tests/test_orders.py:135 | test_list_orders_by_customer_name_ilike | `"Z"` |
| services/crm/tests/test_orders.py:184 | test_get_order_tracking_success_statuses (param) | `prod.name` |
| services/crm/tests/test_orders.py:213 | test_get_order_tracking_409_when_cancelled | `prod.name` |
| services/crm/tests/test_returns.py:26 | (`_make_shipped_order` helper used by 2 tests) | `"P"` |

`test_returns.py` was NOT in the PLAN's `<files>` enumeration for Task 1 but is a direct cascade of the NOT NULL constraint — included in commit 3569457.

### Verify-gate semantic substitution

PLAN Task 3 §3 verify block reads byte-purity over the **whole file**:
```bash
em = text.count(chr(0x2014))
assert em == 0
```

The whole file still contains 7 pre-existing em-dashes in docstrings / comments (lines 7, 15, 19, 31, 69, 233, 243 — all editorial prose, no functional impact). The **must_have** explicitly scopes the byte-purity to "the assembled `_mono_instructions_uk()` body" — which is 0/0 as required. Per constraint "SEMANTICS matter, not exact command shape," verified the body string (the actual prompt content that reaches the LLM) is byte-clean; left the editorial docstring em-dashes alone (would have been an out-of-scope edit to the file).

### Verify-gate command-shape substitution

PLAN Task 1 verify gate §2 uses a single-line regex `grep -E "op.add_column.*product_name|..."` which requires `product_name` on the same line as `op.add_column`. My migration body uses pythonic multi-line `op.add_column(...)` formatting; the regex returned 3 matches (execute / alter_column / drop_column line up; add_column splits) but a semantic check `python3` script confirms all 4 ops present and correctly scoped to `product_name`. Documented for the reviewer.

## Operator cutover steps (post-merge)

1. **Apply the alembic migration in the live CRM container** so the new column lands in production / demo data:
   ```bash
   docker compose exec crm alembic upgrade head
   ```
   The 3-step migration is non-destructive — existing `order_items` rows are backfilled from `products.name` via `UPDATE ... FROM products` before the `ALTER ... NOT NULL`. Verified locally against the seeded `agentkit_crm` DB: 96/96 rows backfilled.

2. **Refresh the seeded mono-agent prompt** so the new Ukrainian instructions reach the live `agent_configs` row (the file change alone does not propagate to the runtime DB — the row is read at agent-spawn time):
   ```bash
   make wipe-agents && make seed-agents
   ```
   Less-destructive alternative — `make seed-agents` alone will UPSERT the `key='triage'` row with the new instructions body.

## Test evidence

- CRM: `pytest -x -q` → **39 passed, 0 failed** (skipping `test_parser.py` which has a pre-existing `/app/scripts` hard-coded path unrelated to this task).
- Backend: `pytest -x -q` → **350 passed, 0 failed**.
- Migration reversibility: `alembic downgrade -1` (column dropped, 0 cols where it was) → `alembic upgrade head` (back to 96 rows with product_name populated).
- Multi-agent zero-diff: `git diff HEAD -- services/backend/app/agents/triage.py services/backend/app/agents/subagents/` → 0 lines.

## Self-Check: PASSED

- Files created: `services/crm/alembic/versions/06c2ab6377d7_add_product_name_to_order_items.py` — FOUND.
- Files modified (11 total): all FOUND under expected paths.
- Commits: `3569457`, `67c6814`, `a8540bd` — all present in `git log`.
- Multi-agent files unchanged from base: verified zero diff.
- Byte-purity of `_mono_instructions_uk()` body: 0 em-dashes, 0 curly apostrophes.
- Full test suites green (CRM 39, backend 350).
