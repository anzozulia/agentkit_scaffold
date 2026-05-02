# Phase 2: Dummy CRM Service + Seed - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-02
**Phase:** 02-dummy-crm-service-seed
**Areas discussed:** REST surface naming, Seed approach (plus a project-spec change: removal of `/faqs`)

---

## Initial gray-area selection (multi-select)

| Option | Description | Selected |
|--------|-------------|----------|
| REST surface naming | ROADMAP `/catalog`, `/orders/{id}`, `/returns`, `/faqs` vs ARCHITECTURE.md `/api/products`, `/api/orders`, ... | ✓ |
| Seed approach | Deterministic seed (ARCHITECTURE.md) vs polyfactory on-demand (STACK.md) | ✓ |
| Live parser scope | Ship `services/crm/scripts/parse_maslotom.py` + fixture, or fixture only | (folded into Seed) |
| FAQs endpoint shape | Flat blob vs structured entries vs Markdown | (user removed entirely) |

**User free-text:** "And a bit revamp- there should be no FAQ whatsoever- remove that from plan and project spec"

→ Captured as project-spec change: drop CRM-06 from REQUIREMENTS.md, drop `/faqs` from ROADMAP Phase 2 SC4, remove `faqs` from Phase 5 AI-03 Returns/Cancel tool subset. Phase 5 Returns/Cancel agent grounds policy via system-prompt instructions instead.

---

## REST surface naming

### Q1: Which URL shape?

| Option | Description | Selected |
|--------|-------------|----------|
| /api/{resource} plural (Recommended) | GET /api/products, /api/orders/{id}, POST /api/orders/{id}/cancel, POST /api/returns. Matches ARCHITECTURE.md §6.2 research; standard FastAPI; easy to reverse-proxy. | ✓ |
| Bare collection nouns (ROADMAP shape) | GET /catalog, /orders/{id}, POST /returns, etc. Casual, less idiomatic when a real client API replaces it. | |
| /api/v1/{resource} versioned | Forward-compatible but overkill for a deletable demo CRM. | |
| You decide | Claude picks the option most consistent with prior decisions. | |

**User's choice:** /api/{resource} plural (Recommended)
**Notes:** Locks Phase 5 tool URLs to a real-API shape; matches ARCHITECTURE.md §6.2 research.

### Q2: Customer model — explicit entity or string-only?

| Option | Description | Selected |
|--------|-------------|----------|
| Explicit Customer table (Recommended) | Customer (id, name, email, created_at) + Order.customer_id FK + denormalized customer_name. Demo conversation-info cards show 'Customer: Anna Petrenko · anna@example.com'. | ✓ |
| Name-string only on Order | ARCHITECTURE.md §6.1 minimum — no Customer entity, no email. | |
| Hybrid — Customer + denormalized | Customer table + Order.customer_id + denormalized customer_name AND customer_email. Resilient to renames. | |
| You decide | Claude picks demo-polished option without bloating schema. | |

**User's choice:** Explicit Customer table (Recommended)
**Notes:** Adds Customer entity to the data model; D-02 in CONTEXT.md captures the schema (denormalized customer_name + customer_email on Order kept for snapshot).

### Q3: How rich should /api/products filtering be?

| Option | Description | Selected |
|--------|-------------|----------|
| Minimal — q + pagination | GET /api/products?q=&limit=20&offset=0. Free-text on name+composition+kbju. | |
| Practical — q + in_stock + price + pagination (Recommended) | Adds in_stock (bool), min/max_price_cents on top of q + pagination. Catalog Q&A agent answers 'show me anything under 200 UAH that's in stock'. | ✓ |
| Rich — q + filters + sorting + categories | Practical filters + category column + sort=price_asc/desc/name. Most realism, adds category column. | |
| You decide | Claude picks per likely Phase 5 Catalog Q&A vocabulary. | |

**User's choice:** Practical — q + in_stock + price + pagination (Recommended)
**Notes:** Locks the Phase 5 Catalog Q&A tool input shape (Pitfall #5 concrete-typed Pydantic fields).

### Q4: More REST questions or move to Seed?

| Option | Description | Selected |
|--------|-------------|----------|
| Move to Seed approach | Lock REST as discussed; defer cancel-style, returns lifecycle, pagination, auth to Claude. | ✓ |
| More REST questions | Continue with cancel-endpoint style, returns lifecycle, pagination shape, auth posture. | |

**User's choice:** Move to Seed approach
**Notes:** Cancel endpoint, returns lifecycle, pagination shape, and auth posture deferred to Claude's discretion (D-08..D-11 in CONTEXT.md).

---

## Seed approach

### Q1: Where do seeded Products come from?

| Option | Description | Selected |
|--------|-------------|----------|
| Hand-curated JSON fixture (Recommended) | Commit `services/crm/seed/products.json` ~30-50 items in maslotom shape. No live parser. Offline, fork-clean. | |
| Curated fixture + ship parse_maslotom.py too | JSON fixture as default + parse_maslotom.py refresher. ARCHITECTURE.md §6.3 shape. | |
| Generated via faker (no curation) | Loses the parser-shape grounding. Pitfall #17 'fake-looking seed' risk. | |
| You decide | Claude picks min-scope while honouring CRM-02 + Pitfall #17. | |

**User's choice:** _(Other — free-text)_ "Seep should happen through parsing of maslotom website, ive provided parser in file api_products_maslotom.py here"
**Notes:** User wants the parser directly in the seed pipeline. Triggered a clarifying follow-up about flavor.

### Q1.b (clarifying): Parser flavor — live every seed, refresh-into-fixture, or first-run cache?

Presented as plain-text:
- Run live every `make seed-crm` — fresh data each run; needs network; demo dies if maslotom is down.
- One-time refresh → checked-in fixture, then offline seed — `make refresh-catalog` parses + writes fixture; `make seed-crm` reads fixture. Default for `make demo`. (Matches ARCHITECTURE.md §6.3.)
- First-run fetch + cache — cache on first run, regenerate on demand.

**User's choice:** Flavor 2 with images. "saparate commands for parsing and creating seeding (and discarding old parsed data) data and another- for loading that data in. Dont forget pictures aswell"
**Notes:** Locks D-04 (two-step Make targets), D-05 (adapted parser at services/crm/scripts/parse_maslotom.py + image download), D-13 (image runtime serving).

### Q2: Customers + Orders + Returns generation?

| Option | Description | Selected |
|--------|-------------|----------|
| Faker with fixed seed (Recommended) | faker.seed(42); ~15-20 Customers (Ukrainian names + email), 50+ Orders, distributed 30 days, plus Returns. ROADMAP SC1 satisfied. | ✓ |
| Polyfactory factories with fixed seed | polyfactory + Pydantic schemas; same determinism, more declarative. | |
| Committed JSON for everything | Hand-curate customers.json, orders.json, returns.json. Maximum determinism, tedious for 50+ orders. | |
| You decide | Claude picks the option that makes 'distributed across 30 days with varied lengths/outcomes' easiest to verify. | |

**User's choice:** Faker with fixed seed (Recommended)
**Notes:** D-06 in CONTEXT.md.

### Q3: How realistic should the order timeline + status distribution feel?

| Option | Description | Selected |
|--------|-------------|----------|
| Realistic clustering + status mix (Recommended) | Business-hours clustering, 10/25/50/5/10 status mix, 1-2 deliberate outliers (Pitfall #17 polish). | ✓ |
| Uniform + simple status mix | Random timestamps; 50/50 confirmed/shipped; no cancellations/returns. | |
| All recent + all 'confirmed' | All within 7 days, all 'confirmed'. Fragile demo. | |
| You decide | Claude picks realistic clustering. | |

**User's choice:** Realistic clustering + status mix (Recommended)
**Notes:** D-06 in CONTEXT.md captures distribution; planner picks outlier count.

### Q4: How should `make seed-crm` behave on re-run?

| Option | Description | Selected |
|--------|-------------|----------|
| Wipe-and-reseed (Recommended) | TRUNCATE returns/order_items/orders/customers/products in FK order then insert fresh. Predictable, matches refresh-catalog's discard posture. | ✓ |
| Idempotent INSERT (skip if exists) | INSERT ... ON CONFLICT DO NOTHING by natural key. Friendlier for dev iteration. | |
| Append-only (no dedup) | Each run adds a fresh batch on top of existing data. Postgres grows unboundedly. | |
| You decide | Claude picks wipe-and-reseed + adds --no-truncate flag. | |

**User's choice:** Wipe-and-reseed (Recommended)
**Notes:** D-07 in CONTEXT.md. Optional `--no-truncate` may be added later; not Phase 2-required.

### Q5: More seed questions or wrap up?

| Option | Description | Selected |
|--------|-------------|----------|
| Wrap up — ready for context | Defer parser refactor strategy, image hosting path, returns coverage to Claude. | ✓ |
| More seed questions | Continue with parser refactor strategy, image runtime path, rate-limit handling, etc. | |

**User's choice:** Wrap up — ready for context
**Notes:** Parser refactor approach (subprocess/sync vs adapt-to-async), image runtime serving (StaticFiles vs Docker volume), rate-limit handling, returns coverage all deferred to Claude (D-13, D-15, D-16 in CONTEXT.md).

---

## Claude's Discretion

The user delegated these decisions to Claude (researcher / planner picks concrete shape). Captured as D-08..D-16 in CONTEXT.md:

- **D-08:** Cancel endpoint shape (action-style POST /api/orders/{id}/cancel per ARCHITECTURE.md §6.2)
- **D-09:** Returns lifecycle depth (per-order, status enum {opened, approved, rejected, resolved})
- **D-10:** Pagination shape (offset/limit with `total` in envelope)
- **D-11:** CRM auth posture (open; docker-network only; ARCHITECTURE.md §6.2)
- **D-12:** Original parser fate (kept at repo root, read-only; adapted copy at services/crm/scripts/)
- **D-13:** Image runtime storage (StaticFiles mount; planner picks copy-from-seed vs Docker volume)
- **D-14:** infra/postgres/init.sql introduces both `agentkit` and `agentkit_crm` databases on first boot
- **D-15:** Test posture (pytest + httpx AsyncClient; testcontainer or separate `agentkit_crm_test` DB)
- **D-16:** Parser rate-limit + failure handling (sleep already in original; skip-on-error per product)

---

## Deferred Ideas

Captured in CONTEXT.md `<deferred>` section. Highlights:

- Live parser as a runtime endpoint — Make-only for Phase 2; possible polish phase later.
- Image format optimisation (WebP, thumbnails) — fork-time / Phase 8 if needed.
- Real CDN for images — fork-checklist concern.
- Returns lifecycle depth (per-item, refund tracking, automated transitions) — out of v1.
- Customer authentication on CRM endpoints — out of v1; FORK_CHECKLIST.md §1 covers fork-time hardening.
- Cross-DB joins backend ↔ CRM — forbidden by Pitfall #14.
- CRM /metrics endpoint — Phase 8 TOOL-01.

---

## Project-spec change captured

User's free-text directive during gray-area selection: remove `/faqs` entirely from Phase 2 and the project spec.

Edits required (the planner / a small precursor patch applies these — this workflow does not write to REQUIREMENTS.md or ROADMAP.md):

1. `.planning/REQUIREMENTS.md` — delete CRM-06.
2. `.planning/REQUIREMENTS.md` AI-03 — drop `faqs` from Returns/Cancel agent's tool subset.
3. `.planning/ROADMAP.md` Phase 2 SC4 — drop `/faqs` reference.
4. `.planning/ROADMAP.md` Phase 5 AI-03 description — drop `faqs` mention if present.
5. (Spot-check) `.planning/research/FEATURES.md` — drop FAQ row if present.
6. `.planning/research/ARCHITECTURE.md` §6.2 — already does NOT list /api/faqs; no edit needed.

Phase 5 Returns/Cancel agent grounds policy via system-prompt instructions (admin-editable in Phase 7 AGNT-03), not via a `faqs` tool.
