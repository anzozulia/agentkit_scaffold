---
phase: 05-multi-agent-ai-core-persist-observability
plan: 04
subsystem: ai
tags: [agents-sdk, function-tool, triage, handoffs, agent-config, seed, idempotent-upsert, pitfall-14, pitfall-10]

# Dependency graph
requires:
  - phase: 05 plan 01
    provides: Wave 0 stub test files (test_subagent_tools.py, test_agent_factory.py, test_seed_agents.py) — replaced in-place by this plan.
  - phase: 05 plan 02
    provides: app.crm.client.CrmClient, app.agents.constants (MAX_TURNS_PER_RUN, ANTI_HALLUC_*, DEFAULT_*_MODEL).
  - phase: 05 plan 03
    provides: Makefile seed-agents target, .env.example [Phase 5] block, settings.crm_base_url.
  - phase: 04 plan 07
    provides: Agent[AgentContext[AgentKitContext]] parameterised type-arg form (mypy-strict-required).
  - phase: 04 plan 08
    provides: AgentKitContext dataclass shape that this plan wires through ctx.context.request_context.crm.
provides:
  - app.crm_tools/ — 9 CRM-coupling function_tools (Pitfall #14 deletable seam)
  - app.agents.subagents/{order_lookup,catalog,returns} — per-specialist factories
  - app.agents.triage — triage factory with handoffs=[order, catalog, returns]
  - app.agents.repo.AgentRepo — single-SELECT-for-all-4-rows repo (filtered by org_id)
  - app.agents.factory.AgentFactory(db).build_triage() — per-request rebuild (no cache)
  - app.agents.seed.upsert_agents(session) — idempotent batch upsert
  - app/seed/run.py "agents" subcommand — exposed via `make seed-agents`
affects:
  - 05-05 (PersistRunHooks consumes the function_tool failure_error_function shape via on_tool_end's `result`)
  - 05-08 (respond() swap: `await AgentFactory(context.db_session).build_triage()` + Runner.run_streamed swap)
  - 06 (admin agent edit flow updates the same agent_configs rows; AI-05 SC3 — visible on the next factory build)
  - 07 (Phase 7 admin AGNT-03 edits the `instructions` field; handoff_description stays locked in build_*_agent factories)

# Tech tracking
tech-stack:
  added: []  # all deps already present from plans 05-02 / 05-03
  patterns:
    - "Per-request agent-graph rebuild: AgentFactory(db).build_triage() reads live agent_configs each call (no cache)."
    - "One-way handoff topology: Triage → {Order, Catalog, Returns}; specialists carry no handoffs (Pitfall #12)."
    - "Per-agent least-privilege tool subset (D-13): mutating tools live ONLY on Returns specialist (Pitfall #10)."
    - "Defensive AgentRepo: RuntimeError if any expected key is missing — fails loudly when `make seed-agents` was never run."
    - "function_tool failure_error_function: every tool surfaces structured error results so on_tool_end sees them (RESEARCH §'Hook fired on tool error / cancellation')."
    - "Seed pattern mirrored from app/seed/admin.py: caller commits; idempotent upsert keyed by `key`."

key-files:
  created:
    - services/backend/app/crm_tools/__init__.py
    - services/backend/app/crm_tools/order.py
    - services/backend/app/crm_tools/catalog.py
    - services/backend/app/crm_tools/returns.py
    - services/backend/app/agents/subagents/__init__.py
    - services/backend/app/agents/subagents/order_lookup.py
    - services/backend/app/agents/subagents/catalog.py
    - services/backend/app/agents/subagents/returns.py
    - services/backend/app/agents/triage.py
    - services/backend/app/agents/repo.py
    - services/backend/app/agents/factory.py
    - services/backend/app/agents/seed.py
  modified:
    - services/backend/app/seed/run.py (registered `agents` subcommand + _run_agents)
    - services/backend/tests/test_subagent_tools.py (replaced Wave 0 stub)
    - services/backend/tests/test_agent_factory.py (replaced Wave 0 stub)
    - services/backend/tests/test_seed_agents.py (replaced Wave 0 stub)

key-decisions:
  - "Defensive RuntimeError in AgentRepo.get_all_by_key when any of {triage, order, catalog, returns} is missing — surfaces 'run make seed-agents' as the actionable error rather than a downstream KeyError."
  - "Local import of upsert_agents inside _run_agents (not module-top) — head off any future import-cycle risk if app.agents later imports from app.seed; symmetric with _run_admin's module-top import which has no cycle risk."
  - "Defaulted to triage=gpt-5.4 / subagents=gpt-5.4-mini (D-04 / AI-10) in app/agents/constants.py — single source of truth; admin Phase 7 AGNT-03 editing trumps these defaults at runtime via AI-05 SC3."

patterns-established:
  - "Pitfall #14 deletable seam: app/crm_tools/ is the ONLY allowed CRM-coupling wrapper area; commercial forks rewrite this package alone (FORK_CHECKLIST §1)."
  - "Pitfall #10 mutator separation: cancel_order + create_return live ONLY in app/crm_tools/returns.py; verified at the agent layer by tools=[...] subsets (test_subagent_tools.py)."
  - "Anti-halluc directive (D-03 / AI-08) appended on its OWN trailing paragraph so admin edits to the body above preserve it (RESEARCH §'Anti-Hallucination Guardrail')."

requirements-completed: [AI-01, AI-02, AI-03, AI-05, AI-08, AI-10]

# Metrics
duration: 5min
completed: 2026-05-04
---

# Phase 05 Plan 04: Multi-Agent Core (AgentFactory + 9 function_tools + agent_configs seed) Summary

**4-agent native Agents-SDK graph (Triage + 3 specialists) wired via per-request AgentFactory; 9 least-privilege CRM function_tools across the deletable Pitfall #14 seam; idempotent agent_configs seed with anti-halluc directives.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-05-04T14:28:00Z (approx)
- **Completed:** 2026-05-04T14:33:03Z
- **Tasks:** 3
- **Files created:** 12 (4 crm_tools + 4 subagents + repo + factory + triage + seed)
- **Files modified:** 4 (seed/run.py + 3 Wave 0 test stubs replaced in-place)

## Accomplishments

- Multi-agent graph buildable from live DB: `await AgentFactory(db).build_triage()` returns a native `Agent[AgentContext[AgentKitContext]]` with the 3-handoff one-way topology required by AI-02.
- 9 function_tools across 3 specialist subagents per the D-13 map (Order: 3 read-only; Catalog: 3 read-only; Returns: 2 mutating + 1 read — the only mutating subagent per Pitfall #10).
- All tool input models use concrete typed fields with `extra='forbid'` (CLAUDE.md / AI-04).
- `failure_error_function` on every tool — exceptions surface to PersistRunHooks (plan 05-05) via `on_tool_end`'s `result` parameter rather than producing silent empty-string results.
- `make seed-agents` end-to-end path wired: `python -m app.seed.run agents` → `_run_agents` → `upsert_agents` (idempotent, 4 rows keyed by `key`, default models from `app/agents/constants.py`).
- Anti-halluc directives (D-03 / AI-08) appended on their own trailing paragraph in every seeded `instructions` body — admin edits to the body above preserve the directive.
- D-02 30-day return policy text embedded verbatim (en-dash range "5–10 business days" preserved per user-locked requirement).

## Task Commits

Each task was committed atomically:

1. **Task 1: app/crm_tools/{__init__,order,catalog,returns}.py + populated tests/test_subagent_tools.py** — `958a6f8` (feat)
2. **Task 2: app/agents/subagents/* + triage + repo + factory + populated tests/test_agent_factory.py** — `453b167` (feat)
3. **Task 3: app/agents/seed.py + app/seed/run.py `agents` subcommand + populated tests/test_seed_agents.py** — `7d51ba9` (feat)

_Plan was marked TDD per task. The Wave 0 stubs from plan 05-01 served as the RED gate (skipping until Wave 2); replacing them in-place is the GREEN gate, with the source files implemented in the same atomic commit per plan instruction (Task 1 + Task 2 are inseparable for green; Task 3 unblocks AI-08/AI-10 assertions). No separate refactor commit was needed._

## Files Created/Modified

### Created
- `services/backend/app/crm_tools/__init__.py` — Pitfall #14 deletable-seam package marker.
- `services/backend/app/crm_tools/order.py` — 3 read-only `function_tool`s for Order Lookup specialist (`get_order_status`, `list_orders_for_customer`, `get_order_tracking`).
- `services/backend/app/crm_tools/catalog.py` — 3 read-only `function_tool`s for Catalog specialist (`search_products`, `get_product`, `check_availability`).
- `services/backend/app/crm_tools/returns.py` — 3 `function_tool`s for Returns specialist (`cancel_order`, `create_return`, `get_return_status`); the only mutating subagent (Pitfall #10).
- `services/backend/app/agents/subagents/__init__.py` — Per-subagent factory package marker.
- `services/backend/app/agents/subagents/order_lookup.py` — `build_order_agent(model, instructions)` returning `Agent[AgentContext[AgentKitContext]]`.
- `services/backend/app/agents/subagents/catalog.py` — `build_catalog_agent(model, instructions)`.
- `services/backend/app/agents/subagents/returns.py` — `build_returns_agent(model, instructions)`.
- `services/backend/app/agents/triage.py` — `build_triage_agent(model, instructions, *, order, catalog, returns)` wires the 3 specialists via `handoffs=[...]` (one-way topology, AI-02).
- `services/backend/app/agents/repo.py` — `AgentRepo.get_all_by_key()` single SELECT filtered by `org_id == SINGLE_TENANT_ORG_ID` (ADR 0001); defensive `RuntimeError` when keys are missing.
- `services/backend/app/agents/factory.py` — `AgentFactory(db).build_triage()` per-request graph rebuild (D-17 / AI-05 SC3 — no cache).
- `services/backend/app/agents/seed.py` — `upsert_agents(session)` idempotent batch upsert; per-agent `_*_instructions()` builders embed D-02 policy + D-03 anti-halluc directive at end.

### Modified
- `services/backend/app/seed/run.py` — Registered `agents` subcommand; added `_run_agents` (mirrors `_run_admin` shape with own engine/sessionmaker/dispose); updated `Usage` line and unknown-subcommand message; expanded module docstring with D-22 paragraph.
- `services/backend/tests/test_subagent_tools.py` — Replaced Wave 0 `pytest.skip` stubs with 3 AI-03 assertions (tool subsets per agent; mutators only on Returns).
- `services/backend/tests/test_agent_factory.py` — Replaced Wave 0 stubs with 3 AI-01 / AI-02 / AI-05 SC3 assertions (3 handoffs, one-way topology, per-call DB read).
- `services/backend/tests/test_seed_agents.py` — Replaced Wave 0 stubs with 3 AI-08 / AI-10 / D-22 assertions (default models, anti-halluc presence, idempotent re-seed).

## Decisions Made

- **Defensive RuntimeError in AgentRepo:** When any of `{triage, order, catalog, returns}` is missing from the SELECT result, `AgentRepo.get_all_by_key` raises `RuntimeError("agent_configs missing keys [...]; run make seed-agents to populate.")`. This surfaces the actionable fix at the call site rather than letting the factory crash with a downstream `KeyError` from `cfgs["triage"]`.
- **Local import in `_run_agents`:** `from app.agents.seed import upsert_agents` is imported inside the function body (not module-top). `_run_admin` imports its seeder at the module top because there's no cycle risk; the local import here is conservative defence against any future imports from `app.seed` into `app.agents`. Symmetric with the existing `_run_admin` posture once you account for the cycle-risk asymmetry.
- **No mocking of CRM in subagent_tools tests:** The Task 1 tests assert builder shape only (tool names, not tool execution). Mocking `ctx.context.request_context.crm` is not needed at this layer — that path is exercised at integration time in plan 05-08 with PersistRunHooks + the respond() swap.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Initial Write tool calls used absolute paths into the parent project rather than the worktree path**
- **Found during:** Task 1 (right after writing the 4 crm_tools files + the test stub replacement)
- **Issue:** I wrote files to `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/services/backend/...` (the parent project) instead of `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.claude/worktrees/agent-ade4e979520d213a9/services/backend/...` (this worktree). The grep gates against the worktree path returned 0/0/0 because the files weren't there.
- **Fix:** Moved `crm_tools/` from the parent to the worktree via `mv`. Reverted the parent's accidentally-modified `tests/test_subagent_tools.py` via `git checkout --` and re-wrote it into the worktree. All subsequent Writes used the worktree absolute path.
- **Files affected:** None of the final committed files; this was a pre-commit cleanup.
- **Verification:** Worktree-path grep gates pass (function_tool count 9, ConfigDict count 9, request_context.crm count 9 + 1 docstring); parent project's `git status` confirms no stray files in its tree (any `M services/backend/tests/test_persist_run_hooks.py` shown there belongs to a different parallel agent's worktree, not this one).
- **Committed in:** N/A — fixed before any Task 1 commit.

**2. [Rule 3 - Blocking] `make seed-agents` end-to-end smoke deferred to phase verification**
- **Found during:** Task 3 (when planning to run the smoke per plan §"Step 4 — Run end-to-end smoke against the live container")
- **Issue:** This worktree has no `.env` and no running `docker compose` services (the parallel-execution worktree pattern skips per-worktree container setup). The `make seed-agents` target requires both.
- **Fix:** Skipped the live smoke. The unit-level idempotency assertion lives in `tests/test_seed_agents.py::test_upsert_agents_is_idempotent` and exercises the same `upsert_agents` function the smoke would. The Make target wiring itself (Plan 05-03 already shipped the target; this plan added the `agents` subcommand to the dispatcher) is verified via the grep gate `elif subcommand == "agents"` (count 1) and the manual `python -m app.seed.run` Usage-line update.
- **Verification:** Phase verifier should run `make seed-agents` after the wave merges; the unit test already pins the function-level contract.
- **Committed in:** Documented in `7d51ba9` commit message.

---

**Total deviations:** 2 auto-fixed (both Rule 3 — blocking, both pre-existing infra gaps for the parallel-execution worktree pattern, neither code-level)
**Impact on plan:** No code-level deviations from the plan-spec. Both deviations are infra-level scoping decisions that the orchestrator's post-merge verifier handles.

## Issues Encountered

- The plan's grep-gate `grep -c "ctx.context.request_context.crm" services/backend/app/crm_tools/ recursively == 9` over-counts by 1 because `__init__.py`'s docstring also references the call shape. The 9 actual tool callsites split as 3 + 3 + 3 across `order.py`/`catalog.py`/`returns.py`. The intent of the gate is satisfied; the docstring reference is benign documentation.

## User Setup Required

None — no external service configuration required for this plan. The `make seed-agents` operator workflow that ships with this plan was already configured in plan 05-03; this plan only added the dispatcher wiring it depends on.

## Next Phase Readiness

- **Plan 05-05 (PersistRunHooks):** The 9 function_tools' `failure_error_function` returns structured `{"error":"tool_error","message":"<class>: <msg>"}` strings. PersistRunHooks should read this on `on_tool_end`'s `result` parameter to populate `tool_calls.error` (admin-only) without ever logging raw exception objects.
- **Plan 05-08 (respond() swap):** `await AgentFactory(context.db_session).build_triage()` is the production replacement for `self._echo_agent` inside `AgentKitServer.respond()`. The two-line swap shape is preserved per Phase 4 plan 04-07's `test_phase_5_swap_point_is_two_lines` invariant.
- **Phase 7 (admin AGNT-03):** Editing `agent_configs.instructions` for any of the 4 keys takes effect on the very next user message via AI-05 SC3 (`AgentFactory` reads the DB each call; no cache). `handoff_description` is locked in `build_*_agent` factories — admin edits the routing-narrative `instructions` body, NOT the routing-target description.
- **Phase 8 (FORK_CHECKLIST):** `app/crm_tools/` is the deletable Pitfall #14 seam; commercial forks rewrite this package alone (FORK_CHECKLIST §1) and re-run `make seed-agents` after editing default models in `app/agents/constants.py` (§2).

## Self-Check: PASSED

All claimed files exist on disk; all 3 commits present in `git log`:

```
7d51ba9 feat(05-04): add agent_configs seed + agents subcommand (AI-08 / AI-10 / D-22)
453b167 feat(05-04): wire AgentFactory + 4 native Agents-SDK factories (AI-01 / AI-02 / AI-05)
958a6f8 feat(05-04): add 9 CRM function_tools across 3 specialist subagents (AI-03)
```

Verified with:
- `ls services/backend/app/crm_tools/{__init__,order,catalog,returns}.py` — all FOUND
- `ls services/backend/app/agents/{subagents/__init__.py,subagents/order_lookup.py,subagents/catalog.py,subagents/returns.py,triage.py,repo.py,factory.py,seed.py}` — all FOUND
- `git log --oneline | grep -E "958a6f8|453b167|7d51ba9"` — all 3 hashes present

---
*Phase: 05-multi-agent-ai-core-persist-observability*
*Completed: 2026-05-04*
