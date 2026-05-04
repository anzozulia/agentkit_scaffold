---
phase: 05-multi-agent-ai-core-persist-observability
plan: 07
subsystem: testing
tags: [pytest, openai-agents, function_tool, json-schema, ai-04, makefile]

# Dependency graph
requires:
  - phase: 05-multi-agent-ai-core-persist-observability
    provides: "9 @function_tool decorators across app.crm_tools.{order,catalog,returns} (plan 05-04)"
  - phase: 05-multi-agent-ai-core-persist-observability
    provides: "Wave-0 stub at services/backend/tests/test_tool_schemas.py with module docstring + naming-convention pytest.skip (plan 05-01)"
provides:
  - "AI-04 strict-mode JSON-schema contract test: 9 tools x 4 invariants = 36 parametrized assertions"
  - "Phase 5 SC5 entry point — `make test-tool-schemas` Make target"
  - "Verified runtime API surface: openai-agents 0.15 FunctionTool exposes .params_json_schema dict (closes RESEARCH Open Q#3)"
affects: [05-08, "any future plan that adds a function_tool", "milestone v1.0 acceptance"]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Module-level FunctionTool collection via dir(module) + isinstance(obj, FunctionTool) — plan-future-tools auto-discover"
    - "Sanity-assert exact tool count (len(ALL_TOOLS) == 9) at import time — fails LOUD on tool drift"
    - "Generic _walk(schema) generator yielding (path, node) tuples — reusable by any future schema-introspection test"

key-files:
  created: []
  modified:
    - services/backend/tests/test_tool_schemas.py
    - Makefile

key-decisions:
  - "Test target placed AFTER test-backend, BEFORE test-crm in Makefile — co-located with backend testing cluster but kept out of the umbrella `test:` chain to preserve focused phase-gate semantics"
  - "Container-running guard mirrors seed-admin/migrate-backend pattern verbatim (Phase 1 D-08 precedent) rather than introducing a new guard shape"
  - "Sanity-assert at import time (len(ALL_TOOLS) == 9) instead of inside a test — fails before parametrize even runs if a future plan drops or renames a tool, with a clear `Expected 9 ... got N: [tool names]` message"

patterns-established:
  - "AI-04 enforcement pattern: introspect function_tool.params_json_schema directly (no JSON-string round-trip) — matches openai-agents 0.15.x SDK contract"
  - "Phase-gate test target convention: `test-<focus>:` is a Make target separate from `test:`, with its own container-running guard"

requirements-completed: [AI-04]

# Metrics
duration: 4min
completed: 2026-05-04
---

# Phase 5 Plan 07: Tool Schema Validation (AI-04 / Pitfall #5) Summary

**Strict-mode JSON-schema contract test for 9 function_tools — 36 parametrized assertions plus `make test-tool-schemas` Make target — locks the OpenAI-strict-compatible posture for every present and future @function_tool**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-05-04T11:38:56Z
- **Completed:** 2026-05-04T11:41:45Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Replaced Wave-0 `pytest.skip` stub at `services/backend/tests/test_tool_schemas.py` with the full 4-invariant parametrized test (36 cases: 9 tools × 4 banned-construct rules per CLAUDE.md "Tool input models use concrete typed fields with `extra='forbid'`")
- Confirmed runtime API surface (RESEARCH Open Q#3 / assumption A2): `openai-agents 0.15.12` exposes `FunctionTool` with `.params_json_schema` dict and `.name` str — exactly what the test relies on
- Added `make test-tool-schemas` target with container-running guard (mirrors `seed-admin:` shape per Phase 1 D-08); visible in `make help`; runs end-to-end as 36 passed
- All 9 plan-05-04 function_tools (`get_order_status`, `list_orders_for_customer`, `get_order_tracking`, `search_products`, `get_product`, `check_availability`, `cancel_order`, `create_return`, `get_return_status`) comply with the 4 invariants out of the box — no fixes to input models needed
- Phase 4 invariant `pytest tests/test_chatkit_server.py::test_phase_5_swap_point_is_two_lines -x` remained GREEN throughout (1 passed)

## Task Commits

Each task was committed atomically (worktree branch `worktree-agent-a7dd60eebbcc80680`):

1. **Task 1: Replace test_tool_schemas.py Wave 0 stub with the 4-invariant parametrized test (AI-04)** — `5a03c1b` (test)
2. **Task 2: Add `make test-tool-schemas` Make target (Phase 5 SC5)** — `91b5896` (feat)

_Note: Task 1 is `tdd="true"` but the Wave-0 stub already provided the RED-equivalent (a placeholder skip in the same file with the same purpose); Task 1's commit is the GREEN-equivalent against current production code. No separate REFACTOR commit was needed._

## Files Created/Modified

- `services/backend/tests/test_tool_schemas.py` (MODIFIED, 105 insertions / 8 deletions) — replaces the Wave-0 stub with the verbatim drop-in from RESEARCH §"Tool Schema Validation Test". Adds:
  - `_walk(schema)` generator yielding `(path, node)` tuples
  - `_collect_function_tools(module)` helper using `dir(module)` + `isinstance(obj, FunctionTool)`
  - `ALL_TOOLS` module-level list (9 entries) + sanity `assert len(ALL_TOOLS) == 9`
  - 4 parametrized tests (`test_tool_schema_no_additional_properties_true`, `test_tool_schema_no_anonymous_dict`, `test_tool_schema_no_bare_array`, `test_tool_schema_no_3plus_anyof`)
- `Makefile` (MODIFIED, 7 insertions / 1 deletion) — extends the lint/fmt/test `.PHONY` cluster with `test-tool-schemas` and adds the target body with `## ` docstring (visible in `make help`).

## Decisions Made

- **Test placement adjacent to `test-backend`, not bundled into `test:` umbrella.** The plan calls this "a focused phase-gate target". Phase 8 may roll it into a polished `test:` chain when the broader test posture is finalised; for v1 it stays focused so test failures explicitly surface AI-04 violations.
- **Sanity assertion at module-import time, not inside a parametrized test case.** `assert len(ALL_TOOLS) == 9` runs before pytest collection finishes, so a tool drop/rename fails with a clear error message (`Expected 9 ... got N: [tool names]`) rather than a confusing parametrize-collection-zero outcome.

## Deviations from Plan

None — plan executed exactly as written. Both tasks landed verbatim per the plan-spec (RESEARCH §"Tool Schema Validation Test" lines 1034-1141 for the test body; PATTERNS §"Make-target-driven seed" lines 1942-1953 for the Make target shape).

All 4 grep-verifiable acceptance criteria for Task 1 met:
- `grep -c "params_json_schema" services/backend/tests/test_tool_schemas.py` = 4 (≥4)
- `grep -c "@pytest.mark.parametrize" services/backend/tests/test_tool_schemas.py` = 4 (==4)
- `grep -c "ALL_TOOLS" services/backend/tests/test_tool_schemas.py` = 8 (≥5)
- `grep -c "extra='forbid'\|extra=\"forbid\"" services/backend/tests/test_tool_schemas.py` = 1 (≥1)
- `! grep -q "pytest.skip" services/backend/tests/test_tool_schemas.py` (PASS)
- `pytest --collect-only | grep test_tool_schema_ | wc -l` = 36 (==36)

All 3 grep-verifiable acceptance criteria for Task 2 met:
- `grep -c "^test-tool-schemas:" Makefile` = 1 (==1)
- `grep -c "test-tool-schemas" Makefile` = 2 (≥2)
- `make help | grep -c test-tool-schemas` = 1 (==1)

## Issues Encountered

- **Pre-existing toolchain artifact: `mypy` returns `INTERNAL ERROR` with `PermissionError: [Errno 13] Permission denied: '.mypy_cache'` inside the running backend container.** Reproduces against ANY file (not just our new test file). The `app:app` non-root user (Phase 1 D-04 baseline) lacks write permission on `/app/.mypy_cache`. Same root cause as the `pytest-cache-files-…` warning logged by every test run. Out of scope for this plan; logged below for Phase 8 docker-hardening (DEPL-04 family).
- **`ruff` similarly fails to initialise its cache (`Permission denied (os error 13)`) inside the container.** Workaround: `ruff check --no-cache tests/test_tool_schemas.py` runs cleanly (`All checks passed!`). Test file is Ruff-clean; the cache failure is the same pre-existing infra issue.
- Worktree directory has no `.env` file (only the parent project does). Resolved by running `make` and `docker compose exec` commands from the parent project working directory while still committing to the worktree branch — the parent's bind-mount of `services/backend` to `/app` carries our worktree changes once `docker cp` is used to push the test file in. The test file written by `Write` to the worktree path was copied into the container with `docker cp` to verify pytest behaviour against the running stack.

## Deferred Issues

- **Container `.mypy_cache` and `.ruff_cache` are not writable by the `app:app` user.** Not introduced by this plan (pre-existing Phase 4 toolchain artifact). Defer to Phase 8 docker-hardening (DEPL-04 family) — likely fix is a `RUN mkdir -p /app/.mypy_cache /app/.ruff_cache && chown app:app /app/.mypy_cache /app/.ruff_cache` in the backend Dockerfile before `USER app`. Same pattern as Phase 4 plan 04-10's `runtime_attachments` precedent.

## User Setup Required

None — no external service configuration required. Only the existing `make demo` / `make dev` containers need to be running, which is the same precondition as `make test-backend` and `make seed-admin`.

## Threat Surface Scan

No new trust boundaries, network endpoints, auth paths, file-access patterns, or schema changes introduced. The test runs offline against in-process `FunctionTool` objects (no network, no DB, no LLM calls). Threat register entries `T-05-07-01` (mitigate) and `T-05-07-02` (mitigate) are SATISFIED by this plan's deliverables; `T-05-07-03` (accept) remains accepted with no change.

## Next Phase Readiness

- AI-04 / Phase 5 SC5 closed; `make test-tool-schemas` is the canonical entry point.
- Plan 05-08 (final Wave 3 plan) can proceed with this AI-04 invariant in place; any plan-05-08 changes that touch `app.crm_tools.*` will be auto-validated by the new test if 05-08's verification runs `make test-tool-schemas`.
- Future agents adding a 10th tool: the `assert len(ALL_TOOLS) == 9` line MUST be bumped in lockstep with the new tool's commit. Same lockstep style as Phase 4's `test_chatkit_server.py::test_phase_5_swap_point_is_two_lines` count assertions.

## Self-Check: PASSED

- File `services/backend/tests/test_tool_schemas.py` exists and contains the full 4-invariant parametrized test (no `pytest.skip`).
- File `Makefile` contains `test-tool-schemas:` target (line ~112) and lists `test-tool-schemas` in the `.PHONY:` line for the lint/fmt/test cluster.
- Commit `5a03c1b` exists in `git log --oneline` (test commit).
- Commit `91b5896` exists in `git log --oneline` (feat commit).
- `pytest tests/test_tool_schemas.py -v` returns 36 passed.
- `pytest tests/test_chatkit_server.py::test_phase_5_swap_point_is_two_lines -x` returns 1 passed (Phase 4 invariant green).

---
*Phase: 05-multi-agent-ai-core-persist-observability*
*Plan: 07*
*Completed: 2026-05-04*
