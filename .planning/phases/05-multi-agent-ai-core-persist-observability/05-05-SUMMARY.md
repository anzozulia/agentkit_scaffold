---
phase: 05-multi-agent-ai-core-persist-observability
plan: 05
subsystem: observability
tags: [agents-sdk, run-hooks, persistence, prometheus, conversation-bus, sqlalchemy]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: Turn / ToolCall ORM models, obs/metrics.py collectors (registered with zero values per Pitfall #18), turn_id_var ContextVar, SINGLE_TENANT_ORG_ID sentinel
  - phase: 04-chatkit-integration
    provides: AgentKitContext dataclass (3 fields — Plan 05-08 extends), AgentKitServer subclass, the two-line Phase 5 swap point in respond()
  - phase: 05-multi-agent-ai-core-persist-observability/01-wave-0-harness
    provides: Turn.error column (Alembic migration applied), tests/test_persist_run_hooks.py Wave 0 stubs
  - phase: 05-multi-agent-ai-core-persist-observability/02-conversation-bus
    provides: ConversationBus, TurnStarted/TurnCompleted/ToolCallStarted/ToolCallCompleted/Handoff Pydantic event models
provides:
  - PersistRunHooks (RunHooks subclass) — single observability seam (OBS-01)
  - All 7 SDK hook methods + close_open_turn_with_error helper for the D-08/D-10 finally path
  - 3 hook-method tests (OBS-01 grep gate, OBS-02 turn write, OBS-03 tool-call write)
  - Per-LLM-call token attribution onto open Turn (RESEARCH strategy B, no handoff cross-attribution)
  - Prometheus observations: ai_turn_duration_seconds, ai_tool_call_duration_seconds, turns_total, tool_calls_total all fire from the right hook methods
  - ConversationBus fan-out: TurnStarted, TurnCompleted, ToolCallStarted, ToolCallCompleted, Handoff
affects: [05-08-respond-runner-swap, 06-admin-rest-ws]

# Tech tracking
tech-stack:
  added: []  # all dependencies were already pulled in by Phase 3 / Phase 5 Plan 02
  patterns:
    - "RunHooks[T] subclassing as the official Agents SDK extension point — NOT a wrapper (allowed by CLAUDE.md 'Don't wrap...' since this IS the API contract)"
    - "Per-instance _OpenTurn / _OpenTool __slots__ carriers held on the hook instance for hook-method handoff between on_*_start and on_*_end"
    - "ContextVar.set/.reset Token discipline (D-20) for turn_id_var threading into structlog"
    - "types.SimpleNamespace duck-typed shim in tests for AgentKitContext-like objects (lets Wave 2 land before Plan 05-08 extends the dataclass)"

key-files:
  created:
    - services/backend/app/agents/hooks.py
  modified:
    - services/backend/tests/test_persist_run_hooks.py

key-decisions:
  - "Token attribution uses on_llm_end's per-LLM-call response.usage (RESEARCH strategy B), NOT context.usage at on_agent_end. context.usage is run-cumulative across handoffs and would mis-attribute the first agent's tokens to the second agent's Turn row."
  - "Turn.error left NULL on success path (omitted from on_agent_end UPDATE values) per RESEARCH Open Q#1 RECOMMENDATION (A); only close_open_turn_with_error fills it via type(exc).__name__ on the D-08/D-10 crash path. NULL means no-error semantically."
  - "_model_to_str helper introduced (NOT in the RESEARCH skeleton verbatim) because Agent.model is typed str | Model | None in SDK 0.15.x; we record str unchanged, type(model).__name__ for the protocol branch (defensive — admin always seeds string IDs in v1), None unchanged."
  - "Plan 05-05 Workaround B for arguments capture: arguments_json = {} unconditionally even though ToolContext.tool_arguments exists at runtime. Admin REST will see empty arg JSON until v2 enriches via tool wrapper. Documented per checker INFO 10 in this SUMMARY."
  - "Test fixtures use types.SimpleNamespace shim for the AgentKitContext-like object — preempting Plan 05-08 ownership of the bus/crm dataclass extension would violate the cross-plan contract called out in the plan's <objective>."

patterns-established:
  - "OBS-01 single-write-site invariant enforced by a grep gate in the test file (strip-comments-first to avoid self-invalidation per Phase 5 PROMPT critical_rules)"
  - "Hook instance is per-Runner.run_streamed-call, NOT per-process — naturally scoped to a single conversation turn"
  - "# type: ignore[attr-defined] markers around self._ctx.bus / self._ctx.crm with comment referencing Plan 05-08 — removable in a follow-up cleanup commit once the dataclass extension lands"

requirements-completed: [OBS-01, OBS-02, OBS-03]

# Metrics
duration: 18min
completed: 2026-05-04
---

# Phase 5 Plan 05: PersistRunHooks Summary

**Single observability seam (`RunHooks[AgentContext[AgentKitContext]]` subclass) — only writer of `Turn` / `ToolCall` rows, only emitter of Prometheus AI histograms/counters, only publisher of conversation-bus events.**

## Performance

- **Duration:** ~18 min
- **Started:** 2026-05-04T11:13:55Z
- **Completed:** 2026-05-04T11:31:56Z
- **Tasks:** 1 (TDD-flagged; populated tests + production code in lockstep)
- **Files modified:** 2 (1 NEW production, 1 EXTEND test stub)

## Accomplishments

- Authored `services/backend/app/agents/hooks.py` (~458 lines including module docstring + helper) implementing the full 7-method `RunHooks` API surface plus `close_open_turn_with_error` for the D-08/D-10 crash-cleanup path.
- Replaced Wave 0 stubs in `tests/test_persist_run_hooks.py` with 3 real tests:
  - `test_persist_run_hooks_is_only_turn_writer` — OBS-01 grep gate (strip-comments-first)
  - `test_on_agent_end_writes_turn_with_tokens` — OBS-02 turn-row write with token totals
  - `test_on_tool_end_writes_tool_call` — OBS-03 tool-call-row write with `result_json`
- All 3 tests GREEN; full backend suite (139 passed, 16 pre-existing skips) GREEN; mypy strict on hooks file clean; ruff clean; OBS-01 grep gate live-verified empty (no other writers under `services/backend/app/`).
- Prometheus observations + bus events fire from the right hook methods per RESEARCH §"Order across a triage → handoff → specialist run".
- Phase 4 invariants preserved: `test_phase_5_swap_point_is_two_lines` GREEN, `tests/test_chatkit_context.py` GREEN (this plan does NOT touch `app/chatkit/server.py` or `app/chatkit/context.py`).

## Task Commits

1. **Task 1: PersistRunHooks (OBS-01/02/03) + populated test_persist_run_hooks.py** — `4c355c6` (feat)

The plan was a single TDD-flagged task; the production hook + the populated test suite landed together in one commit because the OBS-01 grep gate test cannot meaningfully fail without the production file (the gate would pass with no `hooks.py` present, since there's nothing to enforce). The other two tests would `ImportError` on `app.agents.hooks` without the production file. Splitting into RED/GREEN commits would have produced a misleading red commit.

**Plan metadata:** Final SUMMARY commit pending.

## Files Created/Modified

- `services/backend/app/agents/hooks.py` — NEW. PersistRunHooks subclass with all 7 hook methods + `close_open_turn_with_error`. Module docstring captures every plan-locked behavior decision (D-08 / D-10 / D-15 / D-19 / D-20 / OBS-01 / OBS-02 / OBS-03 / RESEARCH Open Q#1 / Open Q#3 / Workaround B). Helper `_model_to_str` introduced for the `str | Model | None` Agent.model field.
- `services/backend/tests/test_persist_run_hooks.py` — REPLACED Wave 0 stubs. Test fixtures use `types.SimpleNamespace` shim for the AgentKitContext-like object (because Plan 05-08 owns the bus/crm dataclass extension); 3 tests cover OBS-01/02/03.

## Decisions Made

- **`_model_to_str` helper** (not in RESEARCH skeleton verbatim): Agent.model is typed `str | Model | None`. The plan-locked storage shape (Turn.model, TurnStarted.model) is `str | None`. Helper normalises: `None`→`None`, `str`→unchanged, `Model`-protocol→`type(model).__name__`. Defensive — v1 admin always seeds string IDs.
- **arguments_json = {} despite SDK exposing tool_arguments at runtime**: ToolContext (which `RunHooks.on_tool_start`'s `context` parameter resolves to at runtime for function tools) is a dataclass with `tool_arguments: str` and `tool_call_id: str` fields. We could capture arguments NOW. The plan explicitly chose Workaround B (`arguments_json = {}`); the explanation embedded in the production module docstring + this SUMMARY documents the discovery so a future v2 plan can flip the empty dict to a real parsed-args dict in a one-line change.
- **Targeted `# type: ignore[attr-defined]` markers** on `self._ctx.bus.publish(...)` (6 occurrences). Plan 05-08 owns the AgentKitContext dataclass extension that adds the `bus` and `crm` fields. Removing the markers in this plan would either preempt 05-08's ownership or fail mypy strict against the current 3-field dataclass. Hand-off note: a Plan 05-08 follow-up cleanup commit removes all 6 markers (and the comments referencing them) once the dataclass extension lands.

## Verified runtime shapes (from Step 0 introspection)

Documented for Plan 05-08 to consume:

- `RunHooks` exposes 7 public async methods: `on_agent_start`, `on_agent_end`, `on_handoff`, `on_llm_start`, `on_llm_end`, `on_tool_start`, `on_tool_end`. (Matches RESEARCH §"SDK Hook Lifecycle".)
- `on_tool_start` signature: `(self, context: RunContextWrapper[TContext], agent: TAgent, tool: <Tool union>) -> None`. NO `arguments` parameter — confirmed RESEARCH Open Q#3 resolution.
- `on_tool_end` signature: `(self, context: RunContextWrapper[TContext], agent: TAgent, tool: <Tool union>, result: str) -> None`. `result` IS already serialised to `str` by the SDK.
- `agents.tool_context.ToolContext` is a `@dataclass` extending `RunContextWrapper[TContext]`. Public dataclass fields: `tool_name: str`, `tool_call_id: str`, `tool_arguments: str`, `tool_call: ResponseFunctionToolCall | None`, `tool_namespace: str | None`, `agent: AgentBase[Any] | None`, `run_config: RunConfig | None`. The hook accesses via `getattr(context, "tool_call_id", None) or tool.name` — works whether the SDK passes a `RunContextWrapper` or a `ToolContext`.
- `agents.RunConfig` exposes `nest_handoff_history` (D-07 LOCKED), `handoff_input_filter`, `handoff_history_mapper`, `model_settings`, `tool_error_formatter` — all field names verified for Plan 05-08's RunConfig wiring. Plan 05-08 may set `nest_handoff_history=True` and `handoff_input_filter=handoff_filters.remove_all_tools` per RESEARCH §"Canonical patterns".
- `agents.Agent` is a dataclass; `Agent.model: str | Model | None` (NOT `str | None`). Phase 5 admin REST that surfaces `Turn.model` will display either the literal model ID (string path) or the Model class name (protocol path).
- `agents.AgentHookContext` exposes only the run-context wrapper surface (`tool_input`, approval helpers); no extra fields the hook needs to access. The hook treats it as a typed shim for `RunContextWrapper`.
- `tool_context.ToolContext` IS a subclass of `agents.RunContextWrapper` (verified via `issubclass`). Per the SDK lifecycle docs, the `context` parameter of `on_tool_start` / `on_tool_end` is upcast to `RunContextWrapper` in the type signature but the runtime instance is the more-specific `ToolContext` for function tools.

## RESEARCH Open Q#3 resolution

**Status: RESOLVED — Workaround B implemented; SDK enrichment deferred to v2.**

Per checker INFO 10: SDK 0.15.x's `on_tool_start` does NOT accept `arguments` as a parameter. However, the runtime `context` object IS a `ToolContext` with `tool_arguments: str` (the raw JSON-encoded args string) and `tool_call_id: str` fields. Plan 05-05 explicitly chose Workaround B: write `arguments_json = {}` unconditionally to keep this plan's scope tight on the persistence + observability seam. Admin REST (Phase 6) will surface empty arg JSON until v2.

**Future fix (one-line change):** in `on_tool_start`, replace
```python
ot.arguments_json = {}
```
with
```python
raw = getattr(context, "tool_arguments", None)
if raw:
    try:
        parsed = json.loads(raw)
        ot.arguments_json = parsed if isinstance(parsed, dict) else {"value": parsed}
    except (TypeError, ValueError):
        ot.arguments_json = {"raw": raw}
```
This was deliberately NOT done in Plan 05-05 to preserve the plan's two-file scope contract.

## # type: ignore[attr-defined] markers added

Six occurrences in `services/backend/app/agents/hooks.py`, all on `await self._ctx.bus.publish(...)` lines:

- `on_agent_start` — TurnStarted publish
- `on_handoff` — Handoff publish
- `on_agent_end` — TurnCompleted publish
- `on_tool_start` — ToolCallStarted publish
- `on_tool_end` — ToolCallCompleted publish
- `close_open_turn_with_error` — TurnCompleted publish

Each marker carries the inline comment `# bus lands in Plan 05-08`. Plan 05-08's follow-up cleanup commit removes all six markers (and the inline comments) once the AgentKitContext dataclass gains its `bus: ConversationBus` and `crm: CrmClient` fields.

## AgentKitContext NOT modified

This plan touches ONLY `services/backend/app/agents/hooks.py` and `services/backend/tests/test_persist_run_hooks.py`. The `services/backend/app/chatkit/context.py` dataclass remains at 3 fields (request, db_session, user_session) — Plan 05-08 (Wave 3) is the SOLE owner of the D-19 extension that adds `bus` and `crm`. Test fixtures use a `types.SimpleNamespace` shim with all 5 attribute names (request, db_session, user_session, bus, crm); PersistRunHooks accesses fields by attribute name (duck-typed), so the shim satisfies the hook's runtime contract without preempting Plan 05-08's ownership.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Test database missing the `turns.error` column**
- **Found during:** Task 1 (verification step — first pytest run)
- **Issue:** `Base.metadata.create_all` in `tests/conftest.py` runs with `checkfirst=True` (the SQLAlchemy default). The `turns` table was created in earlier test runs BEFORE Plan 05-01's Alembic migration added the `error` column to the ORM model. Subsequent test runs hit the existing-table branch and never re-applied the new column. First two hook tests failed with `UndefinedColumnError: column "error" of relation "turns" does not exist`.
- **Fix:** `docker compose exec postgres psql -U agentkit -d agentkit_test -c "DROP TABLE IF EXISTS chatkit_attachments, chatkit_items, chatkit_threads, tool_calls, turns, conversations, agent_configs, admin_users CASCADE"`. Next pytest run re-ran `Base.metadata.create_all` against an empty database and recreated the tables with all current columns including `Turn.error`.
- **Files modified:** None (operational DB fix only — no source-code change).
- **Verification:** All 3 hook tests + the full backend suite (139 passed) GREEN after the drop.
- **Committed in:** N/A — operational, not committed.
- **Hand-off note:** Plans 05-01 & 05-08 verifiers may hit the same issue if they run on a fresh test DB that was previously seeded by a pre-Plan-05-01 image. Standard remediation is the DROP TABLE + create_all rerun above; or `make migrate-backend-test` if the migrate target is wired for the test DB (it isn't in v1 — the test conftest uses create_all by design per its docstring).

**2. [Rule 1 - Bug] Mypy strict failure on `agent.model` storage**
- **Found during:** Task 1 (verification step — mypy run)
- **Issue:** Agent.model in SDK 0.15.x is typed `str | Model | None`, but `Turn.model` and `TurnStarted.model` both expect `str | None`. The verbatim RESEARCH skeleton's `model=agent.model` direct passthrough generated 2 mypy errors.
- **Fix:** Introduced `_model_to_str(model: Any) -> str | None` helper at module top: `None`→`None`, `str`→passthrough, `Model`-protocol→`type(model).__name__`. Used in `on_agent_start` where `model_str` is computed once and reused for both the `_OpenTurn` slot and the Turn ORM row + TurnStarted event.
- **Files modified:** `services/backend/app/agents/hooks.py` (added helper + 1 usage site)
- **Verification:** `uv run mypy --strict --no-incremental --cache-dir=/tmp/mypy-cache app/agents/hooks.py` returns "Success: no issues found in 1 source file"; all 3 hook tests still GREEN; full suite still 139 passed.
- **Committed in:** `4c355c6` (Task 1 commit).

---

**Total deviations:** 2 auto-fixed (1 operational DB fix, 1 source bug)
**Impact on plan:** Both Rule-1 fixes were necessary for verification to pass; neither expanded plan scope (the helper is a 6-line normalisation utility scoped to hooks.py). The operational DB fix is a known-issue cycle in the test conftest design (`checkfirst=True` create_all); flagged for future plan executors.

## Issues Encountered

- **Mypy / ruff caches in the docker container:** the dev container mounts `/app` read-only to the running user, so `.mypy_cache/` and `.ruff_cache/` writes hit `PermissionError`. Worked around with `--no-incremental --cache-dir=/tmp/mypy-cache` (mypy) and `--no-cache` (ruff). No source-level impact; flag for Phase 8 docker hardening.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- **Plan 05-08 (Wave 3) ready to consume:** PersistRunHooks is importable as `from app.agents.hooks import PersistRunHooks`. Plan 05-08's `respond()` instantiates `PersistRunHooks(context)` (passing the OUTER AgentKitContext) and passes the instance to `Runner.run_streamed(..., hooks=...)`.
- **Plan 05-08 follow-up cleanup:** remove all 6 `# type: ignore[attr-defined]` markers from `app/agents/hooks.py` after extending AgentKitContext with `bus: ConversationBus` and `crm: CrmClient` fields.
- **Plan 06 (Admin REST/WS) ready to consume:** `Turn` and `ToolCall` rows are now written to the same shape Phase 6 admin endpoints will read. Bus events (TurnStarted/TurnCompleted/ToolCallStarted/ToolCallCompleted/Handoff) are published with all required fields including `conversation_id` for the bus's keyed dispatch.
- **Threat surface (T-05-05-04):** `respond()`'s `finally` block in Plan 05-08 MUST call `await hooks.close_open_turn_with_error(exc)` on every exception path (including CancelledError) so no Turn row is left without `completed_at`. The helper is idempotent — safe to call even if `on_agent_end` already fired.

## Self-Check: PASSED

Verified after writing SUMMARY:
- `services/backend/app/agents/hooks.py` exists (FOUND)
- `services/backend/tests/test_persist_run_hooks.py` exists (FOUND)
- Commit `4c355c6` exists in `git log` (FOUND)

---
*Phase: 05-multi-agent-ai-core-persist-observability*
*Plan: 05*
*Completed: 2026-05-04*
