---
phase: 05-multi-agent-ai-core-persist-observability
reviewed: 2026-05-04T15:30:00Z
depth: deep
files_reviewed: 48
files_reviewed_list:
  - .env.example
  - Makefile
  - services/backend/alembic/versions/3f40089ebf64_phase5_turn_error_column.py
  - services/backend/app/agents/__init__.py
  - services/backend/app/agents/constants.py
  - services/backend/app/agents/factory.py
  - services/backend/app/agents/hooks.py
  - services/backend/app/agents/repo.py
  - services/backend/app/agents/seed.py
  - services/backend/app/agents/subagents/__init__.py
  - services/backend/app/agents/subagents/catalog.py
  - services/backend/app/agents/subagents/order_lookup.py
  - services/backend/app/agents/subagents/returns.py
  - services/backend/app/agents/triage.py
  - services/backend/app/api/chatkit.py
  - services/backend/app/chatkit/context.py
  - services/backend/app/chatkit/server.py
  - services/backend/app/crm_tools/__init__.py
  - services/backend/app/crm_tools/catalog.py
  - services/backend/app/crm_tools/order.py
  - services/backend/app/crm_tools/returns.py
  - services/backend/app/crm/__init__.py
  - services/backend/app/crm/client.py
  - services/backend/app/crm/schemas.py
  - services/backend/app/main.py
  - services/backend/app/persistence/models/turn.py
  - services/backend/app/pubsub/__init__.py
  - services/backend/app/pubsub/bus.py
  - services/backend/app/pubsub/events.py
  - services/backend/app/seed/run.py
  - services/backend/app/settings.py
  - services/backend/pyproject.toml
  - services/backend/tests/conftest.py
  - services/backend/tests/test_agent_factory.py
  - services/backend/tests/test_attachment_validation.py
  - services/backend/tests/test_chatkit_context.py
  - services/backend/tests/test_chatkit_endpoint_smoke.py
  - services/backend/tests/test_chatkit_server.py
  - services/backend/tests/test_chatkit_store.py
  - services/backend/tests/test_conversation_bus.py
  - services/backend/tests/test_crm_client.py
  - services/backend/tests/test_models_catalog.py
  - services/backend/tests/test_persist_run_hooks.py
  - services/backend/tests/test_seed_admin.py
  - services/backend/tests/test_seed_agents.py
  - services/backend/tests/test_settings_chatkit.py
  - services/backend/tests/test_settings.py
  - services/backend/tests/test_subagent_tools.py
  - services/backend/tests/test_tool_schemas.py
findings:
  blocker: 7
  warning: 9
  info: 4
  total: 20
status: issues_found
---

# Phase 5: Code Review Report (Deep, Confirmation Pass)

**Reviewed:** 2026-05-04T15:30:00Z
**Depth:** deep
**Files Reviewed:** 48 (including the dummy CRM source-of-truth crosscheck)
**Status:** issues_found

## Summary

Phase 5 lands the multi-agent triage core, the single observability seam (`PersistRunHooks`), the in-process `ConversationBus`, and the `CrmClient` HTTP wrapper. Architecture is sound: one Store, one hook subclass, one Bus, no Pitfall #2 wrappers. Least-privilege per-agent (D-13) is enforced and tested; the typed `AgentKitContext` extension (D-19) is complete with no `# type: ignore` markers; the OBS-01 grep gate is robust against self-invalidation; AI-02 one-way handoff topology is proven; strict-mode JSON schemas pass for all 9 function tools.

This deep confirmation pass — performed against both the backend code and the CRM source-of-truth — surfaces **seven BLOCKERs** that will cause the demo to misbehave or fail outright in normal operation. Three of them (CR-01/CR-02/CR-03) are CRM-contract drift issues that the prior reviewer did not catch, because the test suite mocks CRM responses with backend-shaped payloads rather than CRM-shaped payloads. They will only surface the moment a real CRM container responds to a real backend tool call.

The remaining BLOCKERs cover: invalid-JSON tool-error formatting that silently miscategorises every quoted/multi-line exception as `success`; D-08 cap message persisted but never streamed (user sees an abrupt silence); lifespan finally-block UnboundLocalError on early startup failure; and `close_open_turn_with_error` overwriting any partial assistant content on the error path.

WARNINGs cover SSRF defense-in-depth on unencoded path components, a token-usage representation inconsistency between the DB row and bus event, dead Pydantic input-model classes, missing `org_id` filter in the seed SELECT, in-flight `ToolCall` rows dropped on D-10 crash, fragile `_open_tools` keying, and a couple of operational gaps (no metric for orphan queues, no CLI smoke test for `seed.run`).

Note: this review independently re-derives findings rather than reading the prior reviewer's notes. Where overlap occurs, this pass corrects or extends the prior framing.

---

## Blocker Issues

### BL-01: `ProductResponse` mirror does not match the CRM `ProductRead` schema — every product tool call raises `ValidationError`

**File:** `services/backend/app/crm/schemas.py:68-84`
**Issue:** Backend `ProductResponse` declares `description: str` (required) and `image_url: str | None`, with `extra="forbid"`. The CRM `ProductRead` (services/crm/app/schemas/products.py:13-25) actually emits: `id, slug, name, kbju, volume, composition, price_cents, discount_cents, in_stock, image_filename, created_at`. There is **no** `description` and **no** `image_url`; CRM uses `image_filename`. Because the mirror has `extra="forbid"`, every `ProductResponse.model_validate(resp.json())` call fails:

- on the missing-required `description`, AND
- on every CRM-only key (`kbju`, `volume`, `composition`, `discount_cents`, `image_filename`, `created_at`).

`ValidationError` is not caught by `_json_get` (which catches only `httpx.HTTPStatusError` / `httpx.HTTPError`), so it bubbles up to the `function_tool` `failure_error_function`, which wraps it as a tool error. Net effect: **every `get_product` and `search_products` (and the dead-on-arrival `check_availability` — see BL-02) call returns a tool error to the LLM**, blocking the catalog specialist entirely. Same drift on `ProductsPage` (its `items` list contains `ProductResponse` shapes).

The "drift sentinel" round-trip test in `tests/test_crm_client.py` only covers `get_order` with a backend-shaped fixture — it never exercises the product paths against CRM-shaped payloads, so the test suite is green while runtime is broken.

**Fix:** Update `ProductResponse` and `ProductsPage` to mirror the actual CRM contract:
```python
class ProductResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    slug: str
    name: str
    kbju: str | None = None
    volume: str | None = None
    composition: str | None = None
    price_cents: int
    discount_cents: int | None = None
    in_stock: bool
    image_filename: str | None = None
    created_at: datetime
```
Add a real round-trip test that mocks a CRM-shaped product JSON (mirroring services/crm/tests fixtures) and validates it through `CrmClient.get_product`.

---

### BL-02: `CrmClient.get_order_tracking` and `check_availability` call CRM routes that do not exist

**File:** `services/backend/app/crm/client.py:67-70, 115-118`
**Issue:** `CrmClient.get_order_tracking` calls `GET /api/orders/{order_id}/tracking`; `CrmClient.check_availability` calls `GET /api/products/{slug}/availability`. The CRM router files (services/crm/app/routers/orders.py, products.py) define only:

- `POST /api/orders` (create), `GET /api/orders/{order_id}` (single), `GET /api/orders` (list), `POST /api/orders/{order_id}/cancel`
- `GET /api/products` (list), `GET /api/products/{slug}` (single)

Neither `/tracking` nor `/availability` exists in the CRM. Both calls return 404 → `_error_dict(exc)` → `{"error": 404, "message": "Not Found ..."}`. The Order Lookup specialist's `get_order_tracking` and the Catalog specialist's `check_availability` will therefore **always** report failure to the LLM, breaking two of the nine advertised tools. The `TrackingResponse` schema in `app/crm/schemas.py` is dead code.

**Fix:** Either add the two endpoints to the CRM (preferred — both subagent factories advertise them in their `handoff_description` and `instructions`), or remove the broken tools from `app/agents/subagents/order_lookup.py` (`get_order_tracking`) and `app/agents/subagents/catalog.py` (`check_availability`). If you remove, also delete `TrackingResponse` and `CrmClient.get_order_tracking` / `check_availability` to avoid drift.

---

### BL-03: `list_orders_by_customer_name` mishandles the CRM `Page[OrderRead]` envelope — every list call raises `ValidationError`

**File:** `services/backend/app/crm/client.py:44-65`
**Issue:** The CRM `GET /api/orders` returns `Page[OrderRead]` — i.e. `{"items": [...OrderRead], "total": int, "limit": int, "offset": int}` — see services/crm/app/routers/orders.py:123-147. The client checks `isinstance(data, list)` (always False — it's an envelope dict) and falls through to `OrderResponse.model_validate(data)`, passing the whole `Page` envelope into a model whose required fields are `id, customer_id, customer_name, ...`. Pydantic raises `ValidationError`, which is **not** caught by either except clause (`httpx.HTTPStatusError` / `httpx.HTTPError`), so it bubbles up to `function_tool`'s `failure_error_function` and is converted to a tool error. The Order Lookup specialist's `list_orders_for_customer` thus **always** fails.

The dead-branch comment "CRM Phase 2 returns either a list or a single envelope — accept both" is wrong: CRM only returns `Page[OrderRead]`. The dual-shape branch was never correct.

**Fix:**
```python
async def list_orders_by_customer_name(self, customer_name: str) -> dict[str, Any]:
    try:
        resp = await self._http.get(
            "/api/orders", params={"customer_name": customer_name},
        )
        resp.raise_for_status()
        page_raw = resp.json()                  # Page[OrderRead]
        return {
            "orders": [
                OrderResponse.model_validate(d).model_dump(mode="json")
                for d in page_raw.get("items", [])
            ],
            "total": page_raw.get("total", 0),
        }
    except httpx.HTTPStatusError as exc:
        return _error_dict(exc)
    except httpx.HTTPError as exc:
        return {"error": "transport_error", "message": str(exc)[:200]}
    except ValidationError as exc:
        return {"error": "contract_drift", "message": str(exc)[:200]}
```
Also: every other client method should additionally catch `pydantic.ValidationError` and convert to `{"error":"contract_drift","message":...}` so future drift surfaces as a structured error rather than a generic tool exception.

---

### BL-04: `_failure` builds JSON via f-string interpolation — quote/control-char in `str(exc)` produces invalid JSON, which `PersistRunHooks` then miscategorises as `success`

**Files:** `services/backend/app/crm_tools/order.py:48-51`, `services/backend/app/crm_tools/catalog.py:38-39`, `services/backend/app/crm_tools/returns.py:38-39`
**Issue:** All three `_failure(ctx, exc)` helpers do:
```python
return f'{{"error":"tool_error","message":"{type(exc).__name__}: {exc!s}"}}'
```
There is no JSON escaping. Any of the following in `str(exc)` corrupts the output:

- a double-quote `"` (extremely common in `pydantic.ValidationError` — embeds field paths and quoted values: `1 validation error for ProductResponse\ndescription\n  Field required ...`),
- a newline (every multi-line Pydantic error contains them),
- a backslash, a tab, any control char.

The corrupted string lands in `PersistRunHooks.on_tool_end` (services/backend/app/agents/hooks.py:364-376) which does:
```python
try:
    parsed: Any = json.loads(result)
    ...
except (TypeError, ValueError):
    result_json = {"raw": result}
...
error_text: str | None = None
if "error" in result_json:
    error_text = str(result_json.get("message") or result_json["error"])
status_label = "error" if error_text else "success"
```
The fallback `{"raw": result}` has NO `"error"` key, so `error_text = None`, `status_label = "success"`. **Every Pydantic ValidationError (and any exception with a quote in its message) is recorded in `tool_calls.error` as NULL, classified `success` in Prometheus, and emitted on the bus as `error=None`.** Combined with BL-01/BL-02/BL-03, this masks all the contract-drift bugs as silent successes throughout the observability stack.

There's also a secondary security concern: `exc!s` is a vector for prompt-injection-via-exception-message. A CRM that replies with an error body containing model-instruction-shaped text gets fed to the LLM. Capping length and JSON-escaping both mitigate.

**Fix:** Use `json.dumps`:
```python
import json
def _failure(ctx: Any, exc: BaseException) -> str:
    return json.dumps({
        "error": "tool_error",
        "message": f"{type(exc).__name__}: {exc!s}"[:500],
    })
```
Apply identically in all three `crm_tools/*.py` modules. Add a regression test that constructs a `ValidationError` and asserts (a) the resulting JSON parses cleanly, (b) `PersistRunHooks.on_tool_end` records `status='error'` and `tool_calls.error` is populated.

---

### BL-05: D-08 cap message is INSERTed but never streamed — after `MaxTurnsExceeded` the user sees the SSE stream terminate with no apology text

**File:** `services/backend/app/chatkit/server.py:211-215`
**Issue:** On `MaxTurnsExceeded`:
```python
except MaxTurnsExceeded as exc:
    await hooks.close_open_turn_with_error(exc)
    await self.store.add_thread_item(thread.id, _build_cap_message(), context)
    return
```
`store.add_thread_item` writes the row to Postgres but does NOT yield a `ThreadItemDoneEvent` into the SSE generator. chatkit-python's `stream_agent_response` is the only thing that yields events on the success path, and it is no longer running once we land in the except block. The user-side ChatKit panel receives the partial assistant stream up to the cap point and then nothing — the cap message exists in the DB but never reaches the browser until the page is reloaded. D-08 explicitly requires "the user sees the generic apology"; this satisfies only the persistence half of that contract.

**Fix:** Yield a matching ChatKit event after persisting:
```python
from chatkit.types import ThreadItemDoneEvent
...
except MaxTurnsExceeded as exc:
    await hooks.close_open_turn_with_error(exc)
    cap_item = _build_cap_message()
    await self.store.add_thread_item(thread.id, cap_item, context)
    yield ThreadItemDoneEvent(item=cap_item)
    return
```
(Cross-check the exact event/constructor against the chatkit-python version pinned in pyproject.toml; the smoke-test fixture in `tests/test_chatkit_endpoint_smoke.py` already shows the import path.) Add an integration test that monkeypatches `Runner.run_streamed` to raise `MaxTurnsExceeded`, then asserts the SSE response body contains the cap-message text AND that `chatkit_items` grows by ≥3 (user msg + partial assistant + cap).

---

### BL-06: Lifespan finally-block can `UnboundLocalError` if startup fails before `crm_http`/`db_pool_task` are bound

**File:** `services/backend/app/main.py:78-169`
**Issue:** `lifespan()` declares `crm_http` at line 112 and `db_pool_task` at line 142, but the `finally` block (lines 147-169) unconditionally references both:
```python
finally:
    db_pool_task.cancel()              # NameError if exception before line 142
    ...
    await crm_http.aclose()            # NameError if exception before line 112
    ...
    await engine.dispose()             # NameError if exception before line 85
```
Any failure during steps 2–5 (e.g. `create_async_engine` raises, `AgentKitServer()` raises, `httpx.AsyncClient` constructor raises, or — in the `/v1/models` block — an `asyncio.CancelledError` from container kill is NOT caught by `except Exception`) will trigger `UnboundLocalError` inside the finally. The original startup error is masked, and any partially-bound resources are leaked. Phase 5 startup failures become **un-diagnosable from logs**.

**Fix:** Pre-declare and guard each cleanup:
```python
engine: AsyncEngine | None = None
crm_http: httpx.AsyncClient | None = None
db_pool_task: asyncio.Task[None] | None = None
try:
    configure_structlog(settings)
    engine = create_async_engine(...)
    ...
    crm_http = httpx.AsyncClient(...)
    ...
    db_pool_task = asyncio.create_task(_db_pool_tick(engine))
    yield
finally:
    if db_pool_task is not None:
        db_pool_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await db_pool_task
    if crm_http is not None:
        try:
            await crm_http.aclose()
        except Exception:
            logger.warning("crm_http.aclose failed during shutdown", exc_info=True)
    if engine is not None:
        try:
            await engine.dispose()
        except Exception:
            logger.warning("engine.dispose failed during shutdown", exc_info=True)
```
Add a unit test that monkeypatches `create_async_engine` to raise and asserts the lifespan context exits with the original exception (not `UnboundLocalError`).

---

### BL-07: `close_open_turn_with_error` overwrites `Turn.content` with empty string — destroys partial assistant text on error path

**File:** `services/backend/app/agents/hooks.py:425-434`
**Issue:** On the D-08 / D-10 cleanup path:
```python
.values(
    content="",
    error=type(exc).__name__,
    completed_at=completed_at,
    duration_ms=duration_ms,
)
```
`content=""` UNCONDITIONALLY blanks whatever was set earlier. On `MaxTurnsExceeded` (D-08) and on any mid-stream crash (D-10), this means whatever assistant tokens streamed before the failure are erased from the Turn row. Operators triaging "what did the customer actually receive?" via the admin Conversations view see an empty assistant cell with `error=MaxTurnsExceeded`. Combined with BL-05 (cap message not streamed), the customer side AND the admin side both lose the actual content. This breaks the OBS-02 invariant that `Turn.content` reflects what was emitted to the user.

**Fix:** Drop `content=""` from the `values()` call so any prior content survives. The `error` tag is sufficient signal for the admin path; if no prior content was written, the column stays at its initial empty string set in `on_agent_start`'s `Turn(content="", ...)`. Patch:
```python
.values(
    error=type(exc).__name__,
    completed_at=completed_at,
    duration_ms=duration_ms,
)
```
Add a test that opens a Turn, populates `content="partial answer"` via a manual UPDATE, then calls `close_open_turn_with_error` and asserts `content == "partial answer"` and `error == "RuntimeError"`.

---

## Warnings

### WR-01: `close_open_turn_with_error` does not flush in-flight `ToolCall` rows — D-10 contract violation

**File:** `services/backend/app/agents/hooks.py:409-451`
**Issue:** `close_open_turn_with_error(exc)` updates the open Turn and publishes `TurnCompleted`, but it does NOT iterate `self._open_tools` to write `ToolCall` rows for tools that started but never reached `on_tool_end`. The CONTEXT.md D-10 invariant the prompt called out explicitly states "ToolCall rows still committed". Today: a tool call that started, then was cancelled/exception'd before completion, leaves no row in `tool_calls` — admin REST shows a Turn with `error=...` and zero tool calls, even though the LLM did invoke a tool. Prometheus `tool_calls_total{status=...}` is undercounted.

**Fix:** Drain `_open_tools` at the top of `close_open_turn_with_error`:
```python
async def close_open_turn_with_error(self, exc: BaseException) -> None:
    completed_at = datetime.now(UTC)
    for tool_call_id, ot in list(self._open_tools.items()):
        duration_ms = int((completed_at - ot.started_at).total_seconds() * 1000)
        self._ctx.db_session.add(
            ToolCall(
                id=uuid.uuid4(),
                org_id=SINGLE_TENANT_ORG_ID,
                turn_id=ot.turn_id,
                tool_name=ot.tool_name,
                arguments_json=ot.arguments_json,
                result_json={"error": "interrupted", "message": type(exc).__name__},
                started_at=ot.started_at,
                completed_at=completed_at,
                duration_ms=duration_ms,
                error=type(exc).__name__,
            )
        )
        tool_calls_total.labels(tool=ot.tool_name, status="error").inc()
    self._open_tools.clear()
    if self._open is None:
        return
    # ... existing UPDATE Turn body (with BL-07 fix applied) ...
```
This is a WARNING rather than BLOCKER because in v1 with `parallel_tool_calls=False`, the window for an "open tool with no completion" is narrow (only an outright crash or external cancellation between `on_tool_start` and `on_tool_end`). Promote to BLOCKER if Phase 7 enables parallel tool calls.

---

### WR-02: Path components `slug` and `customer_name` are unencoded f-string interpolations into the CRM URL — defense-in-depth gap against LLM-driven path traversal

**File:** `services/backend/app/crm/client.py:39, 67, 113, 117, 138, 41`
**Issue:** `f"/api/orders/{order_id}"` is safe because `order_id: uuid.UUID` is enforced by Pydantic. But `f"/api/products/{slug}"` interpolates the agent-supplied `slug: str` directly into the URL path. The agent is the LLM, which is influenceable by user prompt injection. A `slug = "../orders/<uuid>"` payload is passed verbatim to httpx (httpx does NOT URL-encode path components passed via base_url + relative path concatenation). While the CRM is on a private compose network, an LLM coerced into calling `get_product(slug="../orders/00000000-0000-0000-0000-000000000000")` would hit `/api/orders/00000000-...` instead. T-05-03-01 SSRF mitigation scopes only `crm_base_url`; this is a different vector inside the configured base.

`customer_name` is also unbounded; today it's only sent as a `?customer_name=` query string param which httpx percent-encodes for params, so that path is safe — but flag for review.

**Fix:** `urllib.parse.quote(value, safe="")` before any f-string-into-path interpolation:
```python
from urllib.parse import quote
async def get_product(self, slug: str) -> dict[str, Any]:
    return await self._json_get(f"/api/products/{quote(slug, safe='')}", ProductResponse)
```

---

### WR-03: Pydantic input-model classes in `app/crm_tools/*` are dead code — `function_tool` derives the schema from the function signature, not these classes

**Files:** `services/backend/app/crm_tools/catalog.py:18-35`, `services/backend/app/crm_tools/order.py:31-43`, `services/backend/app/crm_tools/returns.py:22-35`
**Issue:** Each module defines `class SearchProductsInput(BaseModel): model_config = ConfigDict(extra="forbid"); ...`, but no callsite ever references these classes. Verified at `agents/tool.py:1790-1799`: `@function_tool` calls `function_schema(func=the_func, ...)` which derives the JSON schema from the wrapped function's parameter annotations directly. The CLAUDE.md convention "Tool input models use concrete typed fields with `extra='forbid'`" is satisfied INCIDENTALLY because `strict_mode=True` (the SDK default) calls `ensure_strict_json_schema` which sets `additionalProperties: False`. So strictness is preserved, but the input-model classes are noise that misleads future maintainers about what enforces the constraint AND can drift silently from the real signatures. The strict-schema test (`tests/test_tool_schemas.py`) is what really protects strictness; the classes do nothing.

**Fix:** Remove the unused input-model classes. If they're meant as documentation, replace with a module-level comment that points to the strict-mode enforcement and the test file.

---

### WR-04: Token totals representation drifts between the DB row (`0 → NULL`) and bus event (`raw 0`)

**File:** `services/backend/app/agents/hooks.py:278-281, 293-298, 442-444`
**Issue:** Success path writes:
```python
.values(
    input_tokens=self._open.input_tokens or None,    # 0 → NULL in DB
    output_tokens=self._open.output_tokens or None,
    total_tokens=self._open.total_tokens or None,
    ...
)
```
But the `TurnCompleted` event publishes `input_tokens=self._open.input_tokens` (raw `int`), and `events.py` declares these as required `int` (not `int | None`). A Turn that ran 0 LLM calls (e.g. an early exception before `on_llm_end`) writes NULL to the DB but emits `0` on the bus. Phase 6 admin REST will read NULL and render "—"; the live WS fan-out will render "0 tokens". Same Turn, two contradictory readings.

**Fix:** Pick one canonical representation and align both sides. Recommended: drop the `or None` coercion on the DB side AND make the event fields `int | None`, then propagate `None` from `close_open_turn_with_error` when no LLM call ran. Whichever you pick, the DB and the bus must agree.

---

### WR-05: `seed.upsert_agents` SELECT does not filter by `org_id` — multi-tenant fork story violation

**File:** `services/backend/app/agents/seed.py:100`
**Issue:**
```python
stmt = select(AgentConfig).where(AgentConfig.key == key)
```
`AgentConfig.key` is currently globally unique (single-tenant), so this returns one row. In a multi-tenant fork that relaxes the unique constraint to `(org_id, key)`, this seed would match across tenants and update arbitrary rows. CLAUDE.md mandates `org_id` filtering on every persistence model from day one — this is a fork-story violation that's silent today but explosive on first multi-tenant migration.

**Fix:**
```python
from app.persistence.base import SINGLE_TENANT_ORG_ID
stmt = select(AgentConfig).where(
    AgentConfig.key == key,
    AgentConfig.org_id == SINGLE_TENANT_ORG_ID,
)
```

---

### WR-06: `_open_tools` keyed by `tool.name` fallback creates a collision risk for parallel tool calls

**File:** `services/backend/app/agents/hooks.py:327, 357`
**Issue:** `tool_call_id = getattr(context, "tool_call_id", None) or tool.name` falls back to `tool.name` when `tool_call_id` is missing. Two concurrent calls of the same tool would overwrite each other's `_open_tools[tool_call_id]` entry — the second `on_tool_end` finds the first call's state. Today `parallel_tool_calls=False` makes this impossible (per the docstring at line 132). The docstring claims "the per-id dict shape is forward-compatible", but with this fallback, it isn't. The SDK's `ToolContext.tool_arguments` is a required field per `agents/tool_context.py:45` (verified), so the fallback path is also untrue to today's reality.

**Fix:** Remove the silent fallback; require the SDK-provided `tool_call_id`. Use `context.tool_call_id` directly (mypy will flag if absent on a future refactor — that's the desired safety):
```python
tool_call_id = context.tool_call_id  # type: ignore[attr-defined]  # SDK 0.15.x ToolContext field
```

---

### WR-07: `bus.publish` walks the queue list outside the lock — silent drops to ghost queues + no metric for slow consumers

**File:** `services/backend/app/pubsub/bus.py:41-56`
**Issue:** `publish` snapshots `queues = list(...)` inside the lock then iterates outside the lock. If `unsubscribe` runs concurrently between snapshot and `put_nowait`, the event lands in a queue that is no longer reachable from `_subs` — held alive only by the local list reference. Memory leak until the consuming task drops the queue. The drop-on-full path emits a structured warning, but the "event published while no subscriber connected" path emits **nothing** — Phase 6 admin WS connects after a conversation has already produced events, and there is no replay buffer or signal that early events were missed.

**Fix:** Add a Prometheus counter for orphan-publish events:
```python
from app.obs.metrics import bus_events_dropped_total
async def publish(self, event):
    conv_id = event.conversation_id
    async with self._lock:
        queues = list(self._subs.get(conv_id, ()))
    if not queues:
        bus_events_dropped_total.labels(reason="no_subscriber", event_type=event.type).inc()
        return
    ...
```
And document the lossy-by-design semantic in `bus.py`'s module docstring (Phase 6 admin-WS reviewers must know not to assume at-least-once delivery).

---

### WR-08: Database write inside `BaseException` handler in `respond()` may eat the original exception

**File:** `services/backend/app/chatkit/server.py:216-219`
**Issue:**
```python
except BaseException as exc:
    await hooks.close_open_turn_with_error(exc)
    raise
```
`BaseException` includes `asyncio.CancelledError`. When a request is cancelled mid-stream:
1. The session may already be in a poisoned state (the inner exception left the connection mid-transaction)
2. `close_open_turn_with_error` itself awaits a DB roundtrip → may itself raise (re-cancellation, connection error)
3. If it raises, the original `exc` is replaced by the secondary exception → root-cause traceback lost

The cleanup also delays cancellation propagation, undermining structured concurrency.

**Fix:** Wrap cleanup in its own try/except so the original always re-raises:
```python
except BaseException as exc:
    try:
        await hooks.close_open_turn_with_error(exc)
    except Exception:
        logger.exception("Phase 5 D-10: cleanup failed; original exception preserved")
    raise
```
If you need cleanup to survive cancellation, wrap with `asyncio.shield(...)`.

---

### WR-09: `Turn.error` column has no length cap — accidental future commit storing `traceback.format_exc()` would explode admin REST

**Files:** `services/backend/app/persistence/models/turn.py:44`, `services/backend/app/agents/hooks.py:430, 445`
**Issue:** `error: Mapped[str | None] = mapped_column(Text, nullable=True)`. Today's writes pass `type(exc).__name__` which is small. There's no schema-level guard against a future commit changing it to `str(exc)` or `traceback.format_exc()`. Phase 6 admin REST will `SELECT` this column into JSON — a multi-MB row would explode the response. The Phase 5 docstring already commits to "class-name classification"; pinning the schema to that intent makes the contract self-enforcing.

**Fix:** Cap at `String(64)` (matching `agent_name`'s 64-char cap). Migration:
```python
op.alter_column("turns", "error", type_=sa.String(64))
```
And defensively truncate at the write site: `error=type(exc).__name__[:64]`.

---

## Info

### IN-01: `arguments_json` stored as `{}` always — admin REST will display every tool call with empty args (Plan 05-05 Workaround B)

**File:** `services/backend/app/agents/hooks.py:329-331`
**Issue:** Per the module docstring, `arguments_json` is intentionally left empty pending v2 enrichment via a tool wrapper. But `ToolContext` carries `tool_arguments: str` (verified at `agents/tool_context.py:45` — required field, not optional), so the workaround is unnecessary. A single `json.loads(context.tool_arguments)` populates the column today.

**Fix:**
```python
raw_args = getattr(context, "tool_arguments", "") or ""
try:
    ot.arguments_json = json.loads(raw_args) if raw_args else {}
except (TypeError, ValueError):
    ot.arguments_json = {"_raw": raw_args[:1000]}
```
Defer if the v2-wrapper plan is intentional, but this is a one-line quality lift that materially improves admin REST usefulness during Phase 6.

---

### IN-02: Lifespan filter `m.startswith("gpt-5")` is fragile across model rebrands

**File:** `services/backend/app/main.py:126`
**Issue:** Hard-coding the family prefix means any model rebrand (the OpenAI catalog has changed lettering before — `gpt-4o` predates `gpt-5`) silently empties `available` and triggers the D-04 fallback. Operators should see WHY the list became empty.

**Fix:** Log the unfiltered count when the filtered result is empty:
```python
if not available:
    logger.warning(
        "OpenAI returned %d models but none matched 'gpt-5*' prefix; falling back to D-04 seed",
        len(all_ids),
    )
    raise RuntimeError("No GPT-5 models in /v1/models response")
```

---

### IN-03: `print(...)` in `app/agents/seed.py` bypasses structlog — mixed-format output during `make seed-agents`

**File:** `services/backend/app/agents/seed.py:108, 116`
**Issue:** `print(f"[seed-agents] updated: {key}")` and `print(f"[seed-agents] inserted: {key}")` bypass the structlog JSON pipeline. `app/seed/run.py` is a CLI entry, so structlog isn't initialised — print is the convention. But mixing print with logging anywhere in the seed paths produces inconsistent output for operators piping `make seed-agents` through `jq`.

**Fix:** Either use `logging.getLogger(__name__).info(...)` consistently, or keep `print` and document it as the CLI norm in the module docstring. Pick one.

---

### IN-04: `_failure(ctx: Any, ...)` typed `Any` defeats mypy strict mode

**Files:** `services/backend/app/crm_tools/order.py:48`, `services/backend/app/crm_tools/catalog.py:38`, `services/backend/app/crm_tools/returns.py:38`
**Issue:** `ctx: Any` and `exc: BaseException` defeat mypy's strict-mode flow. The agents-SDK signature for `failure_error_function` is `(ctx: RunContextWrapper[T], error: Exception) -> str` — using `BaseException` is wider than the SDK contract and (combined with the BL-04 fix narrowing to `Exception`) means `CancelledError` correctly propagates rather than being wrapped.

**Fix:**
```python
def _failure(
    ctx: RunContextWrapper[AgentContext[AgentKitContext]],
    exc: Exception,
) -> str:
    return json.dumps({...})
```

---

## Notes on tested-but-incomplete invariants

- The strict-schema test (`tests/test_tool_schemas.py`) only validates the auto-generated schemas; it does NOT validate that the failure_error_function output is well-formed JSON (BL-04).
- `tests/test_crm_client.py` only covers `get_order` (200 + 404). It does NOT round-trip a CRM-shaped product or order-list payload, so BL-01 / BL-03 escape the gate.
- `tests/test_persist_run_hooks.py` exercises only success paths; the D-10 crash path with an in-flight tool call is missing — WR-01 escapes.
- The OBS-01 grep gate (`test_persist_run_hooks_is_only_turn_writer`) verifies only the writer-of-Turn-rows constraint; it does NOT verify that `close_open_turn_with_error` writes ToolCall rows.
- `tests/test_chatkit_server.py` source-greps for `hooks.close_open_turn_with_error(` but doesn't drive a real exception through `respond()` to verify the `BaseException` handler doesn't itself raise.
- No test exercises `MaxTurnsExceeded` end-to-end — BL-05's "cap message persisted but never streamed" gap is invisible to the test suite.

---

_Reviewed: 2026-05-04T15:30:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: deep_
