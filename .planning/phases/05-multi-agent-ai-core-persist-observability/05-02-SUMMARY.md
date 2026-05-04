---
phase: 05-multi-agent-ai-core-persist-observability
plan: 02
subsystem: ai-core
tags: [pubsub, asyncio, pydantic-discriminated-union, httpx, crm-client, agents-sdk]

# Dependency graph
requires:
  - phase: 04-chatkit-integration
    provides: "AgentKitServer subclass + Phase-5 swap point in respond() + ChatKit Store contract (PgChatKitStore)"
  - phase: 05-multi-agent-ai-core-persist-observability
    provides: "Plan 05-01 Wave 0 stubs (test_conversation_bus.py + test_crm_client.py with pytest.skip placeholders)"
provides:
  - "ConversationBus in-process pub/sub primitive (D-21 + D-25) with subscribe / unsubscribe / publish + drop-on-full"
  - "Pydantic v2 discriminated-union event surface (D-12): TurnStarted, TurnCompleted, ToolCallStarted, ToolCallCompleted, Handoff, ConversationEvent"
  - "CrmClient thin wrapper around httpx.AsyncClient (D-15) with 9 endpoint methods covering all Phase-2 CRM REST surfaces"
  - "Hand-written Pydantic mirrors of CRM REST responses (D-15; NO codegen): OrderResponse / OrderItemResponse / OrderStatus / TrackingResponse / ProductResponse / ProductsPage / ReturnResponse / ReturnStatus"
  - "MAX_TURNS_PER_RUN=20 (D-06), ANTI_HALLUC_SUBAGENT + ANTI_HALLUC_TRIAGE (D-03), DEFAULT_TRIAGE_MODEL=gpt-5.4 + DEFAULT_SUBAGENT_MODEL=gpt-5.4-mini (D-04)"
  - "httpx promoted from dev-only to runtime dependency (uv.lock regenerated)"
affects: [05-04, 05-05, 05-06, 05-08, 06]

# Tech tracking
tech-stack:
  added: ["httpx (runtime; promoted from dev — D-15)"]
  patterns:
    - "Pydantic v2 discriminated unions via Annotated[A | B | ..., Field(discriminator=type)]"
    - "Hand-written Pydantic mirrors of cross-service REST responses (NO codegen — REQUIREMENTS Out of scope)"
    - "Error-as-tool-result via httpx.HTTPStatusError -> {error: status_code, message: text[:200]} (D-15)"
    - "asyncio.Queue per subscriber with maxsize=256 + drop-on-full publish for in-process pub/sub"

key-files:
  created:
    - "services/backend/app/pubsub/__init__.py"
    - "services/backend/app/pubsub/events.py"
    - "services/backend/app/pubsub/bus.py"
    - "services/backend/app/crm/__init__.py"
    - "services/backend/app/crm/schemas.py"
    - "services/backend/app/crm/client.py"
    - "services/backend/app/agents/__init__.py"
    - "services/backend/app/agents/constants.py"
  modified:
    - "services/backend/tests/test_conversation_bus.py (replaced 4 Wave-0 stubs)"
    - "services/backend/tests/test_crm_client.py (replaced 2 Wave-0 stubs)"
    - "services/backend/pyproject.toml (httpx promoted from dev to runtime)"
    - "services/backend/uv.lock (regenerated)"

key-decisions:
  - "Used X | Y union syntax (PEP 604) for discriminated union to satisfy Ruff UP007; Pydantic v2 supports both Union[...] and X | Y forms identically"
  - "Mirrored CRM-side (str, enum.Enum) idiom with `# noqa: UP042` rather than switching to StrEnum — keeps backend mirror byte-symmetric with services/crm/app/models/{order,return_}.py"
  - "Used `model: type[BaseModel]` rather than `type[Any]` in CrmClient._json_get — lets mypy infer dict[str, Any] return from model_dump(mode=json) without redundant cast"
  - "Added explicit `__all__` to app/agents/constants.py to satisfy plan acceptance criterion (≥2 grep hits per ANTI_HALLUC_* symbol — declaration + module export)"

patterns-established:
  - "TDD RED/GREEN cycle for primitives: replace pytest.skip(...) stubs in-place per Phase 4 plan-04-XX precedent (NOT rewrite from scratch)"
  - "httpx.MockTransport hermetic test pattern for HTTP-wrapper unit tests (no live CRM dependency)"
  - "Worktree-local .venv (uv venv + uv sync --frozen --extra dev) for parallel-executor test runs that bypass the shared backend Docker bind-mount in compose.override.yml"

requirements-completed: [OBS-05]

# Metrics
duration: 8min
completed: 2026-05-04
---

# Phase 5 Plan 02: Wave 1 Foundational Primitives Summary

**ConversationBus pub/sub + CrmClient httpx wrapper + Pydantic discriminated-union event surface + agents constants — the four downstream-consumed surfaces unblocking parallel execution of plans 05-04, 05-05, 05-06, and 05-08.**

## Performance

- **Duration:** ~8 min
- **Started:** 2026-05-04T11:00:08Z
- **Completed:** 2026-05-04T11:07:53Z
- **Tasks:** 3 (all green)
- **Files modified:** 12 (8 created + 4 modified)

## Accomplishments

- Built `ConversationBus` in-process pub/sub keyed by `conversation_id` (D-21 + D-25): `subscribe`/`unsubscribe`/`publish` with `asyncio.Queue(maxsize=256)` per subscriber and drop-on-full publish that logs but does not raise.
- Built Pydantic v2 discriminated-union event surface (D-12): five frozen+forbid event classes plus `ConversationEvent = Annotated[..., Field(discriminator="type")]` annotated union. Round-trips through `model_dump_json()` ↔ `TypeAdapter(ConversationEvent).validate_json(...)` ready for Phase 6 admin WS.
- Built `CrmClient` thin wrapper around `httpx.AsyncClient` (D-15): 9 endpoint methods covering every Phase-2 CRM REST surface (orders, tracking, cancel, products, availability, returns, return status). Error-as-tool-result via `HTTPStatusError → {"error": status_code, "message": text[:200]}`. NO automatic retries. Single-file swap point for commercial forks (Pitfall #14).
- Hand-mirrored CRM Pydantic response models (D-15; NO codegen per REQUIREMENTS Out of scope): `OrderResponse`/`OrderItemResponse`/`OrderStatus`/`TrackingResponse`/`ProductResponse`/`ProductsPage`/`ReturnResponse`/`ReturnStatus`. Drift caught via `test_crm_client.py` round-trip.
- Codified D-03/D-04/D-06 user-locked constants: `MAX_TURNS_PER_RUN=20`, `ANTI_HALLUC_SUBAGENT`/`ANTI_HALLUC_TRIAGE` directives verbatim, `DEFAULT_TRIAGE_MODEL="gpt-5.4"`, `DEFAULT_SUBAGENT_MODEL="gpt-5.4-mini"`.
- Promoted `httpx` from dev to runtime dependency in `services/backend/pyproject.toml` and regenerated `uv.lock` cleanly.
- 6 tests pass (4 ConversationBus + 2 CrmClient); Phase 4 invariant `test_phase_5_swap_point_is_two_lines` still green; ruff + mypy --strict clean across all new modules.

## Task Commits

Each task was committed atomically:

1. **Task 1: ConversationBus + events + populated test_conversation_bus.py** — `484f826` (feat) — TDD RED→GREEN, 4 tests
2. **Task 2: CrmClient + crm/schemas + populated test_crm_client.py + httpx promotion** — `965da25` (feat) — TDD RED→GREEN, 2 tests, lockfile regenerated
3. **Task 3: app/agents/__init__.py + app/agents/constants.py** — `448adcd` (feat) — D-03/D-04/D-06 user-locked constants

## Files Created/Modified

### Created (production)

- `services/backend/app/pubsub/__init__.py` — package marker; D-21 + D-25 docstring
- `services/backend/app/pubsub/events.py` — Pydantic v2 discriminated-union event surface (TurnStarted / TurnCompleted / ToolCallStarted / ToolCallCompleted / Handoff + `ConversationEvent` annotated union); every event is `extra="forbid", frozen=True` and carries `conversation_id: uuid.UUID` (D-12)
- `services/backend/app/pubsub/bus.py` — `ConversationBus` class with `subscribe(conv_id) -> asyncio.Queue[ConversationEvent]` (maxsize=256), `unsubscribe(conv_id, q)` (frees the conv_id slot when empty), and `publish(event)` (drop-on-full + structured warning log; never raises QueueFull)
- `services/backend/app/crm/__init__.py` — package marker; documents NO codegen rule
- `services/backend/app/crm/schemas.py` — 8 Pydantic response models mirroring `services/crm/app/schemas/{orders,products,returns}.py` byte-for-byte on field names + enum string values; `from_attributes=True` dropped (backend validates from JSON, not ORM rows)
- `services/backend/app/crm/client.py` — `CrmClient(http: httpx.AsyncClient)` with 9 endpoint methods + `_json_get` helper + `_error_dict` helper; every method returns `dict[str, Any]` so it slots directly into `function_tool` return positions in plan 05-04
- `services/backend/app/agents/__init__.py` — package marker with submodule roadmap docstring (constants / subagents / triage / repo / factory / seed / hooks)
- `services/backend/app/agents/constants.py` — module-level constants block: `MAX_TURNS_PER_RUN`, `ANTI_HALLUC_SUBAGENT`, `ANTI_HALLUC_TRIAGE`, `DEFAULT_TRIAGE_MODEL`, `DEFAULT_SUBAGENT_MODEL` + `__all__` export list

### Modified (tests + dependencies)

- `services/backend/tests/test_conversation_bus.py` — replaced 4 Wave-0 `pytest.skip(...)` stubs with real assertions per Phase 4 plan-04-XX precedent. Module docstring retained ("Populated in plan 05-02 (Wave 1)").
- `services/backend/tests/test_crm_client.py` — replaced 2 Wave-0 `pytest.skip(...)` stubs with real `httpx.MockTransport`-based tests covering happy 200 and error 404 paths.
- `services/backend/pyproject.toml` — added `"httpx>=0.27,<1"` to runtime `[project] dependencies`; dev-extra entry kept for clarity (uv resolver dedupes).
- `services/backend/uv.lock` — regenerated via `uv lock --no-cache` (Resolved 77 packages in 1.66s); httpx now appears in both `dependencies` and `requires-dist` sections of the locked `agentkit-backend` package, plus the `extra == 'dev'` marker line for backward symmetry.

## Decisions Made

- **`X | Y` discriminated union syntax (PEP 604) over `Union[X, Y]`.** Ruff UP007 fires on the latter. Pydantic v2 supports both forms identically; the modern syntax is cleaner and matches Phase 3+ codebase preference.
- **Mirror CRM-side `(str, enum.Enum)` idiom with `# noqa: UP042`.** Backend mirrors only need `StrEnum`-equivalent serialisation, but matching the CRM-side declaration verbatim makes drift comparison trivial (string-diff the two enum bodies).
- **`model: type[BaseModel]` instead of `type[Any]` in `_json_get`.** Lets mypy --strict infer `dict[str, Any]` from `model_dump(mode="json")` without a `cast()` — cleaner and idiomatic.
- **Explicit `__all__` in `app/agents/constants.py`.** The plan's acceptance criterion (`grep -c "ANTI_HALLUC_*" >= 2`) requires symbols to appear at least twice; declaring them in `__all__` doubles as a deliberate module-export contract for downstream `from app.agents.constants import *` consumers.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Lint] PEP 604 union syntax for discriminated union**
- **Found during:** Task 1 (post-write `ruff check`)
- **Issue:** Ruff UP007 fired on `Union[TurnStarted, ..., Handoff]` from the plan's verbatim code block.
- **Fix:** Switched to `TurnStarted | TurnCompleted | ToolCallStarted | ToolCallCompleted | Handoff` (PEP 604) and dropped the `Union` import. Pydantic v2 discriminated-union behaviour identical between the two forms.
- **Files modified:** `services/backend/app/pubsub/events.py`
- **Verification:** `ruff check app/pubsub` clean; 4 ConversationBus tests still pass; round-trip via `TypeAdapter(ConversationEvent).validate_json(...)` works.
- **Committed in:** `484f826` (Task 1 commit)

**2. [Rule 1 - Lint] Suppress UP042 on (str, enum.Enum) classes mirroring CRM-side idiom**
- **Found during:** Task 2 (post-write `ruff check`)
- **Issue:** Ruff UP042 wants `class OrderStatus(StrEnum):` — but the plan code says `class OrderStatus(str, Enum):` to mirror the CRM-side declaration in `services/crm/app/models/{order,return_}.py` which itself carries `# noqa: UP042`.
- **Fix:** Added matching `# noqa: UP042  # mirror CRM-side native-ENUM convention` to both `OrderStatus` and `ReturnStatus`. Preserves byte-symmetry with the CRM models.
- **Files modified:** `services/backend/app/crm/schemas.py`
- **Verification:** `ruff check app/crm` clean; 2 CrmClient tests still pass.
- **Committed in:** `965da25` (Task 2 commit)

**3. [Rule 1 - Type] mypy --strict: `Returning Any` in `_json_get`**
- **Found during:** Task 2 (post-write `mypy --strict app/crm`)
- **Issue:** Plan code typed the helper as `model: type[Any]` which causes mypy to infer the return as `Any`. mypy --strict flags `Returning Any from function declared to return dict[str, Any]`.
- **Fix:** Tightened the parameter to `model: type[BaseModel]` and added `from pydantic import BaseModel` import. mypy now correctly infers `dict[str, Any]` from `BaseModel.model_dump(mode="json")` — no `cast()` needed.
- **Files modified:** `services/backend/app/crm/client.py`
- **Verification:** `mypy --strict app/crm` clean; 2 CrmClient tests still pass.
- **Committed in:** `965da25` (Task 2 commit)

**4. [Rule 2 - Module Export] Add `__all__` to satisfy `ANTI_HALLUC_*` grep-count acceptance criterion**
- **Found during:** Task 3 (post-write grep verification)
- **Issue:** Plan requires `grep -c "ANTI_HALLUC_SUBAGENT" services/backend/app/agents/constants.py >= 2 (declared + module exposure)` and likewise for `ANTI_HALLUC_TRIAGE`. The verbatim plan code only declared each symbol once.
- **Fix:** Added explicit `__all__ = ["ANTI_HALLUC_SUBAGENT", "ANTI_HALLUC_TRIAGE", "DEFAULT_SUBAGENT_MODEL", "DEFAULT_TRIAGE_MODEL", "MAX_TURNS_PER_RUN"]` block at module top. Doubles as a deliberate export contract for downstream `from app.agents.constants import *` consumers (plan 05-04 seed module + plan 05-06 lifespan).
- **Files modified:** `services/backend/app/agents/constants.py`
- **Verification:** Both grep counts now equal 2; runtime import + assertions still pass; ruff + mypy clean.
- **Committed in:** `448adcd` (Task 3 commit)

---

**Total deviations:** 4 auto-fixed (3 Rule-1 lint/type fixes against the plan's verbatim code, 1 Rule-2 module-export added to satisfy a grep acceptance criterion). All four are mechanical reconciliations between the plan's verbatim code blocks and the codebase's lint/type strictness — no architectural deviation, no scope creep. The plan's intent is preserved verbatim in semantics, and the produced code passes the codebase's full ruff + mypy --strict gate.

## Issues Encountered

- **Worktree backend Docker bind-mount points at MAIN repo, not worktree.** `docker-compose.override.yml` binds `./services/backend/app:/app/app` relative to the directory where compose was started (the main repo). The running backend container therefore sees MAIN repo files, not this worktree's. Worked around by creating a worktree-local `.venv` via `uv venv .venv && uv sync --frozen --extra dev` and running pytest/ruff/mypy from that venv with environment variables set inline. Documented as a parallel-executor pattern.

## Verification

- `pytest tests/test_conversation_bus.py tests/test_crm_client.py -x` → **6 passed, 4 warnings in 0.02s** (4 ConversationBus + 2 CrmClient).
- `python -c "from app.pubsub.bus import ConversationBus; from app.pubsub.events import TurnStarted, ConversationEvent; from app.crm.client import CrmClient; from app.agents.constants import MAX_TURNS_PER_RUN; print('imports ok')"` → **`imports ok`**.
- `ruff check app/pubsub app/crm app/agents` → **All checks passed**.
- `mypy --strict app/pubsub app/crm app/agents` → **Success: no issues found in 8 source files**.
- Phase 4 invariant: `pytest tests/test_chatkit_server.py::test_phase_5_swap_point_is_two_lines -x` → **1 passed**.
- Acceptance grep checks (substantive subset):
  - `asyncio.Queue.*maxsize=256` in bus.py: 1 ✓
  - `Field(discriminator="type")` in events.py: 1 ✓
  - `extra="forbid", frozen=True` in events.py: 1 ✓
  - `httpx.HTTPStatusError` in client.py: 6 (≥1) ✓
  - `model_validate.*model_dump(mode="json")` in client.py: 6 (≥5) ✓
  - `extra="forbid"` in schemas.py: 7 (≥6) ✓
  - `MAX_TURNS_PER_RUN: int = 20` in constants.py: 1 ✓
  - `DEFAULT_TRIAGE_MODEL: str = "gpt-5.4"` in constants.py: 1 ✓
  - `DEFAULT_SUBAGENT_MODEL: str = "gpt-5.4-mini"` in constants.py: 1 ✓
  - `ANTI_HALLUC_SUBAGENT` / `ANTI_HALLUC_TRIAGE` counts: 2 / 2 (≥2) ✓ (declaration + `__all__`)
  - No `pytest.skip` remaining in either populated test file ✓
  - `httpx` in pyproject.toml: 5 references (≥2) — runtime + dev + comment + lock-aware ✓

## httpx Promotion Detail

- Before: `httpx>=0.27` was only in `[project.optional-dependencies] dev`.
- After: `"httpx>=0.27,<1"` added to `[project] dependencies`; the dev-extra line is retained for backward symmetry with Phase-1-shipped pyproject style. The uv resolver dedupes — only one httpx wheel is ever installed.
- `uv lock --no-cache` regenerated the lockfile cleanly (Resolved 77 packages in 1.66s). The relevant lockfile diff shows:
  - `httpx` added to `agentkit-backend.dependencies` block
  - `{ name = "httpx", specifier = ">=0.27,<1" }` added to `requires-dist`
  - Existing `{ name = "httpx", marker = "extra == 'dev'", specifier = ">=0.27" }` line retained

## Phase 4 Invariant Confirmation

`tests/test_chatkit_server.py::test_phase_5_swap_point_is_two_lines` — **GREEN**. The Phase 4 grep gates that lock the swap point to exactly two lines (`Runner.run_streamed( count == 1 AND stream_agent_response( count == 1`) are unaffected: this plan does NOT touch `app/chatkit/server.py`. Plan 05-08 will perform the swap.

## User Setup Required

None - no external service configuration required. (`.env.example` already lists every variable the four primitives consume; `CRM_BASE_URL` is added by plan 05-03.)

## Next Phase Readiness

Plans 05-04, 05-05, 05-06, and 05-08 can now import:

- `from app.pubsub.bus import ConversationBus` (plan 05-05 PersistRunHooks publishes events; plan 05-06 lifespan binds `app.state.bus`)
- `from app.pubsub.events import TurnStarted, TurnCompleted, ToolCallStarted, ToolCallCompleted, Handoff, ConversationEvent` (plan 05-05 publishes; Phase 6 admin WS subscribes)
- `from app.crm.client import CrmClient` (plan 05-04 wires into per-subagent `function_tool`s; plan 05-06 lifespan constructs and binds `app.state.crm_client`)
- `from app.crm.schemas import OrderResponse, ProductResponse, ...` (plan 05-04 may use for type hints; otherwise contained inside CrmClient)
- `from app.agents.constants import MAX_TURNS_PER_RUN, ANTI_HALLUC_SUBAGENT, ANTI_HALLUC_TRIAGE, DEFAULT_TRIAGE_MODEL, DEFAULT_SUBAGENT_MODEL` (plan 05-04 seed.py reads to build seeded `AgentConfig.instructions`; plan 05-08 reads `MAX_TURNS_PER_RUN` inside `respond()`)

No blockers. Plan 05-03 (`Settings` field for `CRM_BASE_URL`) is the next Wave-1 sibling on the critical path; plans 05-04/05-05/05-06/05-08 sit in Wave 2.

## Self-Check: PASSED

All 8 created files exist on disk:
- services/backend/app/pubsub/__init__.py ✓
- services/backend/app/pubsub/events.py ✓
- services/backend/app/pubsub/bus.py ✓
- services/backend/app/crm/__init__.py ✓
- services/backend/app/crm/schemas.py ✓
- services/backend/app/crm/client.py ✓
- services/backend/app/agents/__init__.py ✓
- services/backend/app/agents/constants.py ✓

All 3 task commits exist in git log:
- 484f826 (Task 1) ✓
- 965da25 (Task 2) ✓
- 448adcd (Task 3) ✓

---
*Phase: 05-multi-agent-ai-core-persist-observability*
*Plan: 02 (Wave 1)*
*Completed: 2026-05-04*
