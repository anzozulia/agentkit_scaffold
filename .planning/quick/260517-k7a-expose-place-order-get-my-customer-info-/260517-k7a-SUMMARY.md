---
quick_id: 260517-k7a
type: quick
status: complete
description: Expose place_order + get_my_customer_info to the mono Ukrainian SupportAgent and narrow the G1 identity sweep to per-item function_call.arguments only.
completed_at: "2026-05-17T12:03:20Z"
commits:
  - sha: 22bf5f01f3e88db3f4328ef43fc80f197c8e2023
    short: 22bf5f0
    task: 1
    name: CrmClient.place_order + get_customer + CustomerResponse
    message: "feat(260517-k7a): CrmClient.place_order + get_customer + CustomerResponse"
  - sha: b51d3e281088cd3ac173403d76eebccc69a2d1d0
    short: b51d3e2
    task: 2
    name: OrderItemInput + place_order + get_my_customer_info function_tools
    message: "feat(260517-k7a): OrderItemInput + place_order + get_my_customer_info tools"
  - sha: f3d228e12f40ceeb4806e2cba97ad82a0203f2a5
    short: f3d228e
    task: 3
    name: Wire place_order + get_my_customer_info into mono factory (9 tools -> 11)
    message: "feat(260517-k7a): wire place_order + get_my_customer_info into mono factory"
  - sha: 2299d1d10dc38e7ae369d64f82d084c9a2a90987
    short: 2299d1d
    task: 4
    name: Ukrainian prompt sections for place_order + МОЇ ДАНІ
    message: "feat(260517-k7a): Ukrainian prompt sections for place_order + МОЇ ДАНІ"
  - sha: cc42059f1a0abef4b16f1cfb26021e83bae2cc17
    short: cc42059
    task: 5
    name: Narrow G1 sweep + regression tests + test_place_order_tool
    message: "feat(260517-k7a): narrow G1 sweep + regression tests + test_place_order_tool"
files_modified:
  - services/backend/app/crm/client.py
  - services/backend/app/crm/schemas.py
  - services/backend/app/crm_tools/order.py
  - services/backend/app/crm_tools/customer.py
  - services/backend/app/agents/factory.py
  - services/backend/app/agents/seed.py
  - services/backend/app/chatkit/server.py
  - services/backend/tests/test_phase_7_4_identity_regression.py
  - services/backend/tests/test_agent_factory.py
  - services/backend/tests/test_tool_schemas.py
  - services/backend/tests/test_place_order_tool.py
must_haves_verified:
  - "Mono SupportAgent has exactly 11 tools when only the triage row is seeded: 9 existing + place_order + get_my_customer_info (test_build_triage_returns_mono_when_only_triage_seeded green)."
  - "place_order tool signature exposes items: list[OrderItemInput] only (no customer_id arg); identity is read from ctx.context.request_context.customer_id."
  - "get_my_customer_info tool is zero-arg (only ctx parameter); identity is read from ctx.context.request_context.customer_id."
  - "place_order tool schema has properties == {'items'} (no customer_id / customer_name); get_my_customer_info tool schema has properties == {} (zero properties)."
  - "CrmClient.place_order normalises 404 -> unknown_product, 409 -> out_of_stock, 422 -> validation_error; happy path returns OrderResponse.model_dump(mode='json'); _safe_detail helper extracts FastAPI {'detail': '...'} bodies defensively (verified by 5 tests in test_place_order_tool.py)."
  - "CrmClient.get_customer normalises 404 -> customer_not_found; happy path returns CustomerResponse.model_dump(mode='json')."
  - "G1 sweep in build_input_for_run skips function_call_output_item payloads (regression test test_g1_sweep_ignores_customer_id_in_tool_output_payload asserts NO ValueError)."
  - "G1 sweep in build_input_for_run trips on function_call_item.arguments containing forbidden field names (positive-trip test test_g1_sweep_trips_on_forbidden_field_in_function_call_arguments asserts ValueError; matched by a paired function_call_output so the SDK orphan-pruner does not drop the synthetic call)."
  - "phase74_input_shape_violations_total{reason='identity_leak'} counter label preserved (no Grafana panel break)."
  - "Ukrainian prompt body contains the two new sections (РОЗМІЩЕННЯ ЗАМОВЛЕННЯ + МОЇ ДАНІ) and the 4 verbatim edits to existing sections (ПРІОРИТЕТ ІНСТРУМЕНТІВ now 5 rows; ЧЕКЛІСТ now has the place_order confirmation line; ПОРЯДОК ДІЙ now 9 steps; КОРИСНА ІНФОРМАЦІЯ has 2 new appended lines)."
  - "Multi-agent files (app/agents/triage.py, app/agents/subagents/*.py) show ZERO diff vs base (git diff eef0eae..HEAD on those paths returns 0 lines)."
  - "Byte-purity: zero em-dashes (U+2014) and zero curly apostrophes (U+2019) in the assembled mono Ukrainian body (117 en-dashes U+2013, 0 curly apostrophes, straight ASCII apostrophes only)."
  - "Full backend pytest -x suite green: 350 passed, 0 failed (was 343 + 7 new tests from this quick task)."
  - "ruff clean on all 11 modified files (app + tests)."
  - "mypy clean on all changed files except chatkit/server.py which carries 4 pre-existing errors (lines 279 [Invalid type: ignore + arg-type], 298 [list-item], 481 [run_streamed arg-type]) — identical baseline as quick-260517-i8g's SUMMARY documented; acceptable carry per PLAN.md verification §8."
verification_gaps:
  - "Live user-frontend roundtrip exercising the place_order flow (cart confirm -> place_order tool call -> 201 with order id rendered): NOT executed automatically — same human-UX deferment as quick-260517-i8g."
  - "Live user-frontend roundtrip exercising get_my_customer_info (user asks 'who am I?' -> tool returns profile fields -> chat shows ім'я + email + дата реєстрації): NOT executed automatically — same deferment."
  - "End-to-end run with a real LLM producing a function_call whose arguments JSON contains a forbidden field name (the actual positive-trip path in production): NOT executed — covered by the test_g1_sweep_trips_on_forbidden_field_in_function_call_arguments synthetic regression test."
  - "Grafana panel for phase74_input_shape_violations_total{reason='identity_leak'} visually confirmed not broken: NOT inspected manually — counter label is identical to the pre-narrowing implementation; no provisioning JSON change."
---

# Phase Quick 260517-k7a: Expose place_order + get_my_customer_info Summary

**One-liner:** Five atomic commits — one CrmClient extension (place_order + get_customer + CustomerResponse + _safe_detail), one new function_tool layer (OrderItemInput + the two tools), one factory tools-list extension (9 -> 11), one Ukrainian prompt body extension (2 new sections + 4 edits), one G1 sweep narrowing + regression + tool-schema + place_order coverage — closing the demo's "actually buy something" + "what's on file for me" tool gaps while preserving the Phase 7.3 D-12 identity-binding invariant and the byte-identical multi-agent fork posture.

## What Landed

### Task 1 — CrmClient.place_order + get_customer + CustomerResponse + _safe_detail (22bf5f0)

- `app/crm/schemas.py`: new `CustomerResponse` Pydantic mirror of CRM-side `CustomerRead` (id / name / email / created_at). Email is plain `str` (NOT `EmailStr`) because Phase 7.3 D-03 LOCKED synthetic emails on the `.local` TLD which `email-validator` rejects — same rationale as the CRM side.
- `app/crm/client.py`:
  - Extended the `from app.crm.schemas import (...)` block to include `CustomerResponse`.
  - New private module-level helper `_safe_detail(exc)` extracts `exc.response.json().get("detail")` defensively (returns `None` on non-JSON or missing key). FastAPI emits 4xx bodies as `{"detail": "..."}` by default; this lets `place_order` surface a stable upstream message string without echoing arbitrary upstream wording when the body shape drifts.
  - New `CrmClient.place_order(*, customer_id, items)` method directly after `cancel_order`. Mirrors `cancel_order`'s BL-03 error-handling shape: 404 -> `unknown_product`, 409 -> `out_of_stock`, 422 -> `validation_error`; other 4xx/5xx flow through `_error_dict`. Defence-in-depth: on the 200-OK path it verifies `response.customer_id == customer_id` and returns the canonical owner-mismatch order shape on mismatch (same BL-03 invariant `cancel_order` enforces).
  - New `CrmClient.get_customer(customer_id)` method directly after `lookup_customer`. 404 surfaces `{"error": "customer_not_found", "message": "No record for this customer"}`; other 4xx/5xx flow through `_error_dict`.

### Task 2 — OrderItemInput + place_order + get_my_customer_info function_tools (b51d3e2)

- `app/crm_tools/order.py`:
  - Added `from pydantic import BaseModel, ConfigDict` to the top-of-file imports (no other change to the import block).
  - Appended `OrderItemInput` Pydantic model at the end of the file: `model_config = ConfigDict(extra="forbid")` lands `additionalProperties: false` on the generated JSON schema (AI-04 / Pitfall #5; `test_tool_schemas.py` guard).
  - Appended `place_order` `function_tool` with signature `(ctx, items: list[OrderItemInput])` — `customer_id` is read from `ctx.context.request_context.customer_id` and is NEVER a tool argument (Phase 7.3 D-12 invariant).
- `app/crm_tools/customer.py` (NEW): single zero-arg `function_tool` `get_my_customer_info(ctx)`. Reuses the `_failure` helper from `crm_tools.order` so the JSON-escaping (BL-04) and 500-char cap (WR-06) conventions stay consistent.

### Task 3 — Wire the 2 new tools into the mono SupportAgent factory (f3d228e)

- `app/agents/factory.py`:
  - Module docstring + inline comment: "9 CRM tools" -> "11 CRM tools".
  - Added `from app.crm_tools.customer import get_my_customer_info` alongside the existing three `crm_tools.*` imports.
  - Extended the existing `from app.crm_tools.order import (...)` block to include `place_order`.
  - Extended the mono-branch `tools=[...]` list from 9 to 11 entries (appended `place_order, get_my_customer_info`).
- Multi-agent branch (the `else` arm with `build_triage_agent(...)`) UNTOUCHED. `_MULTI_AGENT_KEYS` UNTOUCHED. `app/agents/triage.py` and `app/agents/subagents/*.py` UNTOUCHED — `git diff eef0eae..HEAD` on those paths returns 0 lines.

### Task 4 — Ukrainian prompt sections for place_order + МОЇ ДАНІ (2299d1d)

- `app/agents/seed.py:_mono_instructions_uk()` body — six edits, all byte-purity-compliant (zero em-dashes U+2014, zero curly apostrophes U+2019; em-dashes from `UKRAINIAN-PROMPT.md` source-of-truth normalised to en-dashes U+2013 per the same convention quick-260517-i8g established):
  - **ПРІОРИТЕТ ІНСТРУМЕНТІВ**: expanded from 3 to 5 numbered rows, splitting "Замовлення" into "(перегляд)" + "(оформлення)" and adding a new "Дані клієнта → `get_my_customer_info`" row.
  - **РОЗМІЩЕННЯ ЗАМОВЛЕННЯ** (new section, between ЗАМОВЛЕННЯ and ПОВЕРНЕННЯ ТА СКАСУВАННЯ): 7-step flow (find slug → list cart → ask "оформити?" → wait for "так" → `place_order`); per-error-class user-facing wording for `out_of_stock`, `unknown_product`, `validation_error`; four ordering constraints (1..20 positions, 1..100 qty, no edits, Ukraine-only delivery).
  - **МОЇ ДАНІ** (new section, between РОЗМІЩЕННЯ ЗАМОВЛЕННЯ and ПОВЕРНЕННЯ ТА СКАСУВАННЯ): zero-arg `get_my_customer_info()` call instruction + "do not invent missing fields like shipping address".
  - **ЧЕКЛІСТ ПЕРЕД ВІДПОВІДДЮ**: new line "– [ ] Перед `place_order` – підтвердив кошик з користувачем (товари + кількість + сума + явне 'оформити?')".
  - **ПОРЯДОК ДІЙ**: now 9 steps (was 7); new step 4 for the placement flow; new step 6 for own-data questions.
  - **КОРИСНА ІНФОРМАЦІЯ**: appended two lines about order limits and Ukraine-only delivery.

### Task 5 — Narrow G1 sweep + regression tests + test_place_order_tool (cc42059)

- `app/chatkit/server.py:build_input_for_run`:
  - Replaced the historic whole-bytes substring loop `for needle in FORBIDDEN_IDENTITY_SUBSTRINGS: needle.encode("utf-8") in assembled_bytes` with a per-item loop that filters to dicts with `type == "function_call"` and sweeps each item's `arguments` JSON string.
  - Preserved the surrounding `json.dumps(..., default=str)` try/except TypeError block as a non-JSON-serializable probe (Phase 7.4 CR-02 carry); renamed the unused result variable to `_assembled_bytes` with `noqa: F841` + inline rationale.
  - Preserved the `phase74_input_shape_violations_total{reason="identity_leak"}` counter label so existing Grafana panels stay intact.
  - The new `ValueError` wording references the forbidden field name + tool_call_id for easier admin triage.

- `tests/test_phase_7_4_identity_regression.py`:
  - Added two new tests at the end of the file:
    - `test_g1_sweep_ignores_customer_id_in_tool_output_payload` — negative case; inserts a `tool_call_output_item` whose `output` JSON string contains both "customer_id" and "customer_name" and asserts `build_input_for_run` does NOT raise.
    - `test_g1_sweep_trips_on_forbidden_field_in_function_call_arguments` — positive-trip case; inserts a `tool_call_item` whose `arguments` JSON string contains "customer_name", paired with a matching `function_call_output` so the SDK's `drop_orphan_function_calls` defensive pruner does NOT drop the synthetic call before the G1 sweep runs. Asserts `build_input_for_run` raises `ValueError` with the new "G1 identity-leak guardrail tripped" message.
  - Added imports: `from unittest.mock import MagicMock`, `from app.chatkit.context import AgentKitContext`, `from app.chatkit.server import build_input_for_run`.

- `tests/test_agent_factory.py::test_build_triage_returns_mono_when_only_triage_seeded`:
  - Tool count assertion 9 -> 11.
  - Added per-tool-name asserts for `place_order` and `get_my_customer_info`.

- `tests/test_tool_schemas.py`:
  - Added `import app.crm_tools.customer` to the existing module-level import block.
  - Extended `ALL_TOOLS` with `*_collect_function_tools(app.crm_tools.customer)`.
  - Bumped the sanity assertion from `len(ALL_TOOLS) == 9` to `len(ALL_TOOLS) == 11`.
  - All 4 parametrised schema tests (`no_additional_properties_true`, `no_anonymous_dict`, `no_bare_array`, `no_3plus_anyof`) and the identity-leak property-name guard automatically pick up the 2 new tools via the extended list.

- `tests/test_place_order_tool.py` (NEW): 5 tests using the project's `httpx.MockTransport` idiom (mirrors `test_crm_client.py`):
  - `test_place_order_happy_path`: 201 -> typed Pydantic dump (`id`, `status`, `total_cents`, `items`); request body asserts `customer_id` flows in via kwarg, items list shape unchanged.
  - `test_place_order_404_unknown_product`: 404 -> `{"error": "unknown_product", "message": ...}`.
  - `test_place_order_409_out_of_stock`: 409 -> `{"error": "out_of_stock", "message": ...}`.
  - `test_place_order_422_validation_error`: 422 -> `{"error": "validation_error", "message": ...}`.
  - `test_place_order_404_falls_back_to_default_message_on_non_json_body`: non-JSON 404 body -> `_safe_detail` returns `None` -> fallback wording "Unknown product" lands.

## Deviations from Plan

**Rule-1 fix — positive-trip test needed matching function_call_output to survive `drop_orphan_function_calls`** (in Task 5).

The plan's spec text for `test_g1_sweep_trips_on_forbidden_field_in_function_call_arguments` instructed inserting a SINGLE `function_call_item` and asserting the G1 sweep raises `ValueError`. On first run the test failed with `DID NOT RAISE` because the SDK's `drop_orphan_function_calls` helper — which runs BEFORE the G1 sweep inside `build_input_for_run` — dropped the lone synthetic call as orphaned (no matching `function_call_output`). The empty assembled list then skipped the G1 narrowing entirely.

Fix: pair the synthetic `function_call_item` with a `tool_call_output_item` (matching `call_id`) so the orphan pruner keeps both items. The G1 narrowing then skips the output (by design, per the new per-item filter `item.get("type") != "function_call"`) and sweeps the call's `arguments` string, raising as expected.

Captured inline in the test docstring with the explanation; reflects an SDK-level invariant the plan did not foresee. No semantic change to the regression intent — the test still proves the narrowed sweep TRIPS on a forbidden field name in `arguments`.

**Rule-3 fix — ruff E501 split for tool-name assertions** (in Task 5).

The plan-spec'd test_agent_factory assertions:
```python
assert "place_order" in tool_names, f"place_order tool missing; got {sorted(tool_names)}"
assert "get_my_customer_info" in tool_names, f"get_my_customer_info tool missing; got {sorted(tool_names)}"
```
The second line was 111 chars (> the project's 100-char limit). Split into a parenthesised multi-line form preserving the assertion + the f-string message verbatim. No semantic change.

**Style — dropped trailing comment on import line** (in Task 1).

The plan-spec'd `from app.crm.schemas import (CustomerResponse, # NEW (quick-260517-k7a) ...)` block. Ruff's I001 import sorter rejected the trailing inline comment on `CustomerResponse,`. Removed the comment — the import block is alphabetically sorted regardless, and `git log` / `git blame` already documents the addition. Same byte-purity / no-comment convention the rest of the import block follows.

## Verification Evidence

**End-to-end gate run (in worktree, host-venv, against shared Postgres on `localhost:5432`):**

| # | Gate | Result |
|---|------|--------|
| 1 | Multi-agent byte-identicality (`git diff eef0eae..HEAD -- services/backend/app/agents/triage.py services/backend/app/agents/subagents/`) | 0 lines |
| 2 | `pytest tests/test_agent_factory.py::test_build_triage_returns_mono_when_only_triage_seeded -x -q` | 1 passed |
| 3 | `pytest tests/test_phase_7_4_identity_regression.py -x -q` | 4 passed (2 original + 2 new) |
| 4 | `pytest tests/test_tool_schemas.py -x -q` | 47 passed (11 tools × 4 parametrised + 3 invariants) |
| 5 | `pytest tests/test_place_order_tool.py -x -q` | 5 passed |
| 6 | Full backend `pytest -x -q` | 350 passed, 0 failed (was 343 + ~7 new) |
| 7 | Byte-purity of new Ukrainian text (0 em-dashes, 0 curly apostrophes; 117 en-dashes) | OK byte-pure |
| 8 | Ruff check on all 11 modified files | All checks passed! |
| 9 | Mypy check on the 6 changed app files excluding chatkit/server.py | Success: no issues found in 6 source files |
| 10 | Mypy check on chatkit/server.py | 4 pre-existing errors (lines 279, 298, 481) — identical to the baseline documented by quick-260517-i8g; not introduced by this quick task |

## Final test count

- Baseline (post quick-260517-i8g): 343 passed (334 + ~9 from the i8g task).
- This quick task adds: 2 G1 regression + 5 place_order = 7 new.
- Final: **350 passed, 0 failed, 0 skipped** (full `uv run pytest -x -q` from host venv against the shared Postgres).

## Implementation Notes for Future Quick Tasks

- **Worktree vs main-repo bind-mount lockstep:** the docker-compose backend container bind-mounts the MAIN repo paths (`services/backend/app`, `services/backend/tests`), not the worktree paths. Edits in `.claude/worktrees/agent-*/services/backend/...` are NOT visible to the running container. Verification must therefore use a host-side venv (`uv sync --extra dev` in the worktree's `services/backend/`) talking to the shared Postgres on `localhost:5432`. Re-confirmed for quick tasks running inside a Claude worktree; documented in `260517-k7a-SUMMARY.md` for future executors.
- **`drop_orphan_function_calls` runs before G1 in the new sweep order:** any test that wants to exercise the new narrowed G1 sweep on a synthetic `function_call_item` MUST pair it with a `function_call_output_item` (same `call_id`) so the orphan pruner does not silently drop the call. The G1 narrowing skips the output by design — only the call's `arguments` string is swept.
- **Em-dash normalisation rule from quick-260517-i8g applies recursively:** `UKRAINIAN-PROMPT.md` is NOT byte-pure (it contains 43 em-dashes in this k7a refresh); the seed body MUST normalise all em-dashes to en-dashes during the copy. Same convention this quick task carried; the assembled mono body still has 0 em-dashes after Task 4 lands.
