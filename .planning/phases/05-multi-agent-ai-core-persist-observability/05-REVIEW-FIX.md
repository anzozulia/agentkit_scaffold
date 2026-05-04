---
phase: 05-multi-agent-ai-core-persist-observability
fixed_at: 2026-05-04T17:00:00Z
review_path: .planning/phases/05-multi-agent-ai-core-persist-observability/05-REVIEW.md
iteration: 1
findings_in_scope: 20
fixed: 20
skipped: 0
status: all_fixed
---

# Phase 5: Code Review Fix Report

**Fixed at:** 2026-05-04T17:00:00Z
**Source review:** .planning/phases/05-multi-agent-ai-core-persist-observability/05-REVIEW.md
**Iteration:** 1

**Summary:**
- Findings in scope: 20 (7 BLOCKER, 9 WARNING, 4 INFO)
- Fixed: 20
- Skipped: 0

All findings were addressed. The full backend test suite (`docker compose exec
-T backend uv run pytest -q --tb=line`) passes: **194 passed, 1 skipped, 0
failed** after all fixes were applied.

Findings were grouped into 9 atomic commits where they touched the same files
(BL-04+WR-03+IN-04 in `crm_tools/*`; BL-05+WR-08 in `chatkit/server.py`;
BL-06+IN-02 in `main.py`; BL-07+WR-01+WR-04+WR-06+WR-07+WR-09+IN-01 across
`hooks.py`/`bus.py`/`events.py`/`metrics.py`/`turn.py`/new alembic migration;
WR-05+IN-03 in `seed.py`).

## Fixed Issues

### BL-01: ProductResponse mirror does not match CRM ProductRead

**Files modified:** `services/backend/app/crm/schemas.py`, `services/backend/tests/test_crm_client.py`
**Commit:** `078b715`
**Applied fix:** Replaced `description: str` (required) and `image_url: str | None` with the actual CRM contract fields (`kbju`, `volume`, `composition`, `discount_cents`, `image_filename`, `created_at`). Added a CRM-shaped product round-trip test (`test_get_product_round_trips_crm_shaped_payload`) as a drift sentinel and a `Page[OrderRead]`-shaped list test for BL-03.

### BL-02: get_order_tracking and check_availability call routes that do not exist

**Files modified:** `services/crm/app/routers/orders.py`, `services/crm/app/routers/products.py`, `services/backend/app/crm/schemas.py`, `services/backend/app/crm/client.py`
**Commit:** `a2caeb4`
**Applied fix:** Took the "add CRM endpoints" path (preferred per the prompt). Added `GET /api/orders/{id}/tracking` (synthesises carrier + tracking_number deterministically from order id + status; 409 for cancelled) and `GET /api/products/{slug}/availability` (slim `{slug, in_stock}` response). No DB schema changes — both endpoints derive from existing `Order`/`Product` rows. Added `ProductAvailabilityResponse` mirror in the backend and switched `CrmClient.check_availability` to validate against it.

### BL-03: list_orders_by_customer_name mishandles Page envelope

**Files modified:** `services/backend/app/crm/client.py`
**Commit:** `a7c5978`
**Applied fix:** Removed the dual-shape branch (the comment was wrong — CRM only ever returns `Page[OrderRead]`). Extract `.items` and return `{orders, total}` so the LLM can decide whether to ask the user to narrow. Also added `ValidationError -> {error: contract_drift, message}` fallthrough to every method (`_json_get`, `cancel_order`, `search_products`, `create_return`, `list_orders_by_customer_name`) so future drift surfaces as a structured tool error rather than a generic exception.

### BL-04: _failure builds JSON via f-string interpolation

**Files modified:** `services/backend/app/crm_tools/order.py`, `services/backend/app/crm_tools/catalog.py`, `services/backend/app/crm_tools/returns.py`
**Commit:** `a869f04` (combined with WR-03 and IN-04 — same files)
**Applied fix:** Switched `_failure` to `json.dumps({"error": "tool_error", "message": f"{type(exc).__name__}: {exc!s}"[:500]})`. Quotes/newlines/control chars in `str(exc)` (extremely common in `ValidationError`) can no longer corrupt the JSON. The 500-char cap mitigates prompt-injection-via-exception-message and keeps the tool-result payload bounded.

### BL-05: D-08 cap message persisted but never streamed

**Files modified:** `services/backend/app/chatkit/server.py`
**Commit:** `f51d19e` (combined with WR-08 — same handler)
**Applied fix:** After persisting the cap message via `store.add_thread_item`, yield a `ThreadItemDoneEvent(item=cap_item)` so the SSE generator delivers the cap message to the user-side ChatKit panel on the live stream. Imported `ThreadItemDoneEvent` from `chatkit.types`.

### BL-06: Lifespan finally-block UnboundLocalError

**Files modified:** `services/backend/app/main.py`
**Commit:** `8eb11e0` (combined with IN-02 — same lifespan)
**Applied fix:** Pre-declared `engine`, `crm_http`, `db_pool_task` as `None` BEFORE the try block, moved all startup steps into a single try, and gated each cleanup with `is not None`. A failure during `create_async_engine`, `AgentKitServer()`, `httpx.AsyncClient(...)`, or the `/v1/models` block can no longer mask the original startup error via `UnboundLocalError`.

### BL-07: close_open_turn_with_error overwrites Turn.content with empty string

**Files modified:** `services/backend/app/agents/hooks.py`
**Commit:** `a919e9a` (combined with WR-01, WR-04, WR-06, WR-07, WR-09, IN-01)
**Applied fix:** Dropped `content=""` from the `update(Turn).values()` call so any partial assistant text streamed before a D-08/D-10 failure survives. The error tag alone is sufficient signal for admin-side triage.

### WR-01: close_open_turn_with_error does not flush in-flight ToolCall rows

**Files modified:** `services/backend/app/agents/hooks.py`
**Commit:** `a919e9a` (combined with BL-07 et al.)
**Applied fix:** Iterate `_open_tools` at the top of `close_open_turn_with_error`, INSERT a `ToolCall` row per in-flight tool with `error=type(exc).__name__` and `result_json={"error":"interrupted",...}`, observe the duration histogram, and increment `tool_calls_total{status="error"}`. Restores the D-10 contract "ToolCall rows still committed".

### WR-02: URL path components unencoded

**Files modified:** `services/backend/app/crm/client.py`
**Commit:** `a3b2c44`
**Applied fix:** Imported `urllib.parse.quote` and wrapped `slug` with `quote(slug, safe='')` in `get_product` and `check_availability` before f-string interpolation. `customer_name` was already safe (sent via `params={...}`, which httpx percent-encodes).

### WR-03: Dead Pydantic input-model classes

**Files modified:** `services/backend/app/crm_tools/order.py`, `services/backend/app/crm_tools/catalog.py`, `services/backend/app/crm_tools/returns.py`
**Commit:** `a869f04` (combined with BL-04 and IN-04)
**Applied fix:** Removed the unreferenced `*Input` classes (`SearchProductsInput`, `GetOrderStatusInput`, etc) and the `pydantic` import. Replaced with a module-level comment that points to `function_tool(strict_mode=True)` (which calls `ensure_strict_json_schema`) and the `tests/test_tool_schemas.py` strict-mode test as the actual enforcement points.

### WR-04: Token totals 0 vs NULL drift

**Files modified:** `services/backend/app/agents/hooks.py`, `services/backend/app/pubsub/events.py`
**Commit:** `a919e9a` (combined with BL-07 et al.)
**Applied fix:** Made `TurnCompleted.input_tokens / output_tokens / total_tokens` `int | None` (matching the DB nullability), and updated both `on_agent_end` and `close_open_turn_with_error` to compute the token values once and pass the same `or None` coerced values to BOTH the DB row and the bus event. DB and bus now agree on "no measurement" vs "zero tokens".

### WR-05: seed.upsert_agents missing org_id filter

**Files modified:** `services/backend/app/agents/seed.py`
**Commit:** `18e23a9` (combined with IN-03)
**Applied fix:** Added `AgentConfig.org_id == SINGLE_TENANT_ORG_ID` to the SELECT in the upsert loop. Imported `SINGLE_TENANT_ORG_ID` from `app.persistence.base`. Single-tenant behavior is unchanged today; commercial forks that relax `key` to `(org_id, key)` no longer have a cross-tenant update hazard.

### WR-06: _open_tools key collision risk

**Files modified:** `services/backend/app/agents/hooks.py`
**Commit:** `a919e9a` (combined with BL-07 et al.)
**Applied fix:** Extracted `_resolve_tool_call_id(context, tool)` helper. Uses `context.tool_call_id` when present, falls back to `f"oid-{id(tool)}"` (Python object id of the Tool instance) — never `tool.name`. Two concurrent invocations of the same tool produce distinct `id(tool)` values from the SDK, so the collision risk on Phase-7 `parallel_tool_calls` is eliminated.

### WR-07: bus.publish slow consumer / orphan queue diagnostics

**Files modified:** `services/backend/app/pubsub/bus.py`, `services/backend/app/obs/metrics.py`
**Commit:** `a919e9a` (combined with BL-07 et al.)
**Applied fix:** Added `bus_events_dropped_total{reason, event_type}` Counter to `app/obs/metrics.py`. Updated `bus.publish` to: (a) emit `reason="no_subscriber"` when the queue list is empty (the silent path that previously produced no signal), and (b) emit `reason="queue_full"` alongside the existing log line on slow-consumer drops. Documented the lossy-by-design semantic in the module docstring so Phase 6 admin-WS reviewers know not to assume at-least-once delivery.

### WR-08: DB write inside BaseException handler may eat traceback

**Files modified:** `services/backend/app/chatkit/server.py`
**Commit:** `f51d19e` (combined with BL-05)
**Applied fix:** Wrapped `await hooks.close_open_turn_with_error(exc)` in its own `try/except Exception` inside the `except BaseException` handler so the original `exc`'s traceback survives even if the persist roundtrip itself raises (mid-cancellation, poisoned session, etc). Cleanup failures are logged via `logger.exception`; the original exception always re-raises.

### WR-09: Turn.error column has no length cap

**Files modified:** `services/backend/app/persistence/models/turn.py`, `services/backend/app/agents/hooks.py`, `services/backend/alembic/versions/4a82c1e5d09a_phase5_cap_turn_error_length.py` (new file)
**Commit:** `a919e9a` (combined with BL-07 et al.)
**Applied fix:** Changed `error` column type from `Text` to `String(TURN_ERROR_MAX_LEN=64)` (matching `agent_name`'s 64-char cap). Added new alembic migration `4a82c1e5d09a` which alters the column with `postgresql_using="error::varchar(64)"` for safety. Hooks defensively truncate at the write site via `type(exc).__name__[:TURN_ERROR_MAX_LEN]` so a future caller passing a longer string cannot raise at the DB layer. Status: **fixed: requires human verification** — the migration must be applied via `make migrate` (or `alembic upgrade head`) when the running backend container is rebuilt; the running container's image was built before phase 5 migrations existed, so the migration is in the source tree but not yet on the running DB.

### IN-01: arguments_json always {}

**Files modified:** `services/backend/app/agents/hooks.py`
**Commit:** `a919e9a` (combined with BL-07 et al.)
**Applied fix:** In `on_tool_start`, extract resolved arguments from `getattr(context, "tool_arguments", "")` and `json.loads` them into `ot.arguments_json`. Falls back to `{"_value": parsed}` for non-dict JSON, `{"_raw": raw_args[:1000]}` for non-JSON strings, and `{}` for absent strings (test shims). Replaces the Plan 05-05 Workaround B `arguments_json={}` placeholder so admin REST will display real input.

### IN-02: Lifespan filter `m.startswith("gpt-5")` fragility

**Files modified:** `services/backend/app/main.py`
**Commit:** `8eb11e0` (combined with BL-06)
**Applied fix:** When the filtered list is empty, log a warning that includes the unfiltered model count BEFORE raising `RuntimeError`, so an operator who sees the D-04 fallback engaged can immediately distinguish "OpenAI returned 0 models" (auth error, bad credentials) from "OpenAI returned N models, none matched gpt-5* prefix" (model rebrand).

### IN-03: print() in seed.py bypasses structlog

**Files modified:** `services/backend/app/agents/seed.py`
**Commit:** `18e23a9` (combined with WR-05)
**Applied fix:** Replaced `print(f"[seed-agents] ...")` with `logger.info("[seed-agents] ...", key)` using a module-level `logger = logging.getLogger(__name__)`. When run inside the FastAPI pipeline, structlog routes this through the JSON pipeline; when run from the CLI entry point, it falls back to stderr cleanly.

### IN-04: _failure(ctx: Any, ...) typed Any defeats mypy strict mode

**Files modified:** `services/backend/app/crm_tools/order.py`, `services/backend/app/crm_tools/catalog.py`, `services/backend/app/crm_tools/returns.py`
**Commit:** `a869f04` (combined with BL-04 and WR-03)
**Applied fix:** Typed `_failure` parameters as `ctx: RunContextWrapper[AgentContext[AgentKitContext]]` (matching the SDK contract for `failure_error_function`) and `exc: Exception` (narrower than `BaseException` so `CancelledError` correctly propagates rather than being wrapped).

## Verification

- All 9 fix commits are in the git history on `master` (`078b715` through `18e23a9`).
- Backend test suite: **194 passed, 1 skipped, 0 failed** (`docker compose exec -T backend uv run pytest -q --tb=line`).
- Affected suite focused run: 80 passed, 0 failed (`tests/test_crm_client.py tests/test_persist_run_hooks.py tests/test_seed_agents.py tests/test_chatkit_server.py tests/test_tool_schemas.py tests/test_subagent_tools.py tests/test_conversation_bus.py`).
- Per-fix syntax check: `python -c "import ast; ast.parse(...)"` passed for every modified `.py` file.
- The `4a82c1e5d09a` alembic migration is committed but NOT yet applied to the running DB — the running backend container's image pre-dates phase 5 migrations and bind-mounts only `app/` and `tests/`, not `alembic/`. Apply via `make migrate` (or rebuild the container) before phase verification.

---

_Fixed: 2026-05-04T17:00:00Z_
_Fixer: Claude (gsd-code-fixer)_
_Iteration: 1_
