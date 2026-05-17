---
quick_id: 260517-i8g
type: quick
status: complete
description: Switched the demo agent to a Ukrainian mono SupportAgent; preserved the multi-agent code byte-identical for forks.
completed_at: "2026-05-17T10:35:39Z"
commits:
  - sha: 9f281255bdeb694c23150cba48592a099211a949
    short: 9f28125
    task: 1
    name: Land Ukrainian constants + mono seed + softened repo
    message: "feat(260517-i8g): land Ukrainian constants + mono seed + softened repo"
  - sha: d837a6f754f1fae106f4afe2da7c7f4609eb3163
    short: d837a6f
    task: 2
    name: Factory mono-vs-multi branching + search_products docstring nudge
    message: "feat(260517-i8g): factory mono-vs-multi branching + search_products docstring nudge"
  - sha: 13f95705aa9b5527f4eade477e37acce8340e654
    short: 13f9570
    task: 3
    name: wipe-agents CLI subcommand + Makefile target
    message: "feat(260517-i8g): wipe-agents CLI subcommand + Makefile target"
files_modified:
  - services/backend/app/agents/constants.py
  - services/backend/app/agents/seed.py
  - services/backend/app/agents/factory.py
  - services/backend/app/agents/repo.py
  - services/backend/app/crm_tools/catalog.py
  - services/backend/app/seed/run.py
  - Makefile
  - services/backend/tests/test_agent_factory.py
  - services/backend/tests/test_seed_agents.py
  - services/backend/tests/test_agent_prompt_invariants.py
must_haves_verified:
  - "Ukrainian prompt text in the new seed lands BYTE-IDENTICAL with UKRAINIAN-PROMPT.md (em-dash U+2014 normalised to en-dash U+2013 per UKRAINIAN-PROMPT.md §Notes for the executor; straight apostrophes U+0027; no curly quotes U+2019)."
  - "`make seed-agents` against the live DB results in exactly 1 row in `agent_configs` (key=`triage`, display_name=`Підтримка`, model=`gpt-5.4`); verified end-to-end via `docker compose exec backend python -m app.seed.run agents` + DB inspection."
  - "`make wipe-agents` against the live DB with 4 rows (3 stale subagent rows + triage) deleted exactly 3 rows and left exactly 1 row (`triage`); second invocation deleted 0 rows (idempotent)."
  - "`AgentFactory(db).build_triage()` returns mono `Agent(name=\"SupportAgent\", tools count == 9, handoffs=[])` when only `triage` row exists (test `test_build_triage_returns_mono_when_only_triage_seeded` passes)."
  - "`AgentFactory(db).build_triage()` returns the multi-agent graph (`TriageAgent` + 3 handoffs `OrderLookupAgent`/`CatalogAgent`/`ReturnsAgent`) when all 4 rows exist (test `test_build_triage_returns_agent_with_3_handoffs` passes against the new inline 4-row seed helper)."
  - "`pytest services/backend/tests/test_agent_factory.py` is green (4 passed) for BOTH the mono and multi-agent paths."
  - "`app/agents/triage.py` and `app/agents/subagents/*.py` show ZERO diff vs the pre-task branch (`git diff 8869e86..HEAD -- services/backend/app/agents/triage.py services/backend/app/agents/subagents/` returns empty)."
  - "The three LOCKED English constants (`IDENTITY_BINDING_DIRECTIVE`, `ANTI_HALLUC_SUBAGENT`, `ANTI_HALLUC_TRIAGE`) show ZERO diff in body + their LOCKED comments stay verbatim; constants.py diff is APPEND-ONLY."
  - "`search_products` function signature stays `(ctx, in_stock=None, min_price=None, max_price=None, limit=20, offset=0)` — only the docstring grew (one paragraph added telling the model to pass `limit=1000` for broad catalog questions)."
  - "Full backend pytest -x suite green: 334 passed, 1 skipped, 0 failed (verified in-container)."
  - "ruff + mypy clean on all changed files (in-container verification via `docker compose exec backend uv run ruff check ...` / `... uv run mypy ...`)."
  - "`make help` lists `wipe-agents` with the quick-260517-i8g docstring."
  - "`python -m app.seed.run` (no args) and `... typo` both emit error messages listing `admin, agents, wipe-agents`."
verification_gaps:
  - "Live user-frontend roundtrip with a Ukrainian message + Phase 6 admin Turn Detail view showing the `search_products` ToolCall with `limit=1000` argument: NOT executed automatically — the constraint set explicitly defers human-UX-level verification."
  - "`alembic upgrade head` idempotency in fresh-DB Docker boot: NOT exercised (no schema change in this quick task)."
---

# Phase Quick 260517-i8g: Switch Demo Agent to Ukrainian Mono Summary

**One-liner:** Three atomic commits — one Ukrainian constants + mono seed + softened repo, one factory mono-vs-multi branching + search_products docstring + test lockstep, one `wipe-agents` operator surface (CLI subcommand + Makefile target) — switching the live demo to a single Ukrainian `SupportAgent` (key=`triage`, display_name=`Підтримка`, all 9 CRM tools, `handoffs=[]`) while preserving the Phase 5 multi-agent triage code byte-identical for commercial forks.

## What Landed

### Task 1 — Ukrainian constants + mono seed + softened repo (9f28125)

- `services/backend/app/agents/constants.py`: APPEND-only. Two new LOCKED Ukrainian constants (`IDENTITY_BINDING_DIRECTIVE_UK`, `ANTI_HALLUC_MONO_UK`) added below the three pre-existing LOCKED English constants. Bodies verbatim from `UKRAINIAN-PROMPT.md` with em-dashes normalised to en-dashes per the executor note at L172 of the source. Straight apostrophes (U+0027) — no curly quotes. The three LOCKED English constants and their LOCKED comments show zero diff.
- `services/backend/app/agents/seed.py`: rewritten around a single seed entry. `_mono_instructions_uk()` joins `IDENTITY_BINDING_DIRECTIVE_UK` + verbatim body + `ANTI_HALLUC_MONO_UK` (5305 chars total) into the seeded `instructions`. The four Phase-5 helpers (`_triage_instructions`, `_order_instructions`, `_catalog_instructions`, `_returns_instructions`) are deleted outright (git history is the archive). The `seeds` list has exactly 1 entry: `("triage", "Підтримка", DEFAULT_TRIAGE_MODEL, _mono_instructions_uk())`. `DEFAULT_SUBAGENT_MODEL` is no longer imported here.
- `services/backend/app/agents/repo.py`: `get_all_by_key()` softened — only `'triage'` is required now; the `{'order', 'catalog', 'returns'}` keys may be absent (factory branches accordingly). Docstring updated to reflect the relaxed contract. The other three repo methods (`list_all`, `get_by_key`, `update_by_key`) are untouched.

### Task 2 — Factory mono-vs-multi branching + docstring nudge + test lockstep (d837a6f)

- `services/backend/app/agents/factory.py`: `build_triage()` branches on which keys are present:
  - `{triage}` → mono `Agent(name="SupportAgent", model=triage.model, instructions=triage.instructions, handoffs=[], tools=[<all 9 CRM tools>])`
  - `{triage, order, catalog, returns}` → original Phase-5 `TriageAgent` graph (byte-identical to before)
  - Any partial multi-agent state (e.g. `{triage, order}` only) → `RuntimeError` with an operator hint pointing at `make wipe-agents` / `make seed-agents`
  Module-top imports of the 9 CRM tool functions (3 each from `crm_tools/order`, `crm_tools/catalog`, `crm_tools/returns`) coexist with the existing imports of `build_*_agent` factories.
- `services/backend/app/crm_tools/catalog.py`: appended ONE paragraph to `search_products`'s docstring telling the model to pass `limit=1000` for broad catalog questions. **Function signature, default `limit=20`, body, and decorator argument all unchanged.**
- `services/backend/tests/test_agent_factory.py`: the three pre-existing topology tests now seed 4 rows via an inline `_seed_multi_agent_rows()` helper (because `upsert_agents` now seeds 1, not 4). New `test_build_triage_returns_mono_when_only_triage_seeded` exercises the mono path and asserts `name == "SupportAgent"`, `len(tools) == 9`, `handoffs == []`.

### Task 3 — `wipe-agents` CLI subcommand + Makefile target (13f9570)

- `services/backend/app/seed/run.py`: new `wipe-agents` subcommand alongside `admin` / `agents`. `_run_wipe_agents()` mirrors `_run_admin` / `_run_agents` engine + sessionmaker + best-effort `engine.dispose()` lifecycle; deletes rows where `key in {'order', 'catalog', 'returns'}` under `SINGLE_TENANT_ORG_ID` and prints `[wipe-agents] deleted {N} stale subagent rows`. Module docstring + the two error messages (missing-arg + unknown-subcommand) updated to list `admin, agents, wipe-agents`. A `CursorResult` isinstance narrow guards the `.rowcount` access (mypy + future-proofing).
- `Makefile`: `wipe-agents: migrate-backend` target inserted immediately after `seed-agents`, mirroring the docker-compose-exec recipe shape verbatim. `.PHONY` list extended with `wipe-agents`. Docstring tells operators to chain `make wipe-agents && make seed-agents` manually so each step's output is visible. `make help` now lists the target with its quick-260517-i8g description.

## Deviations from Plan

### Auto-fixed (Rule 1 / Rule 3 — directly caused by Task 1's seed-rewrite)

**1. [Rule 1 — Test lockstep] Updated `tests/test_seed_agents.py` to assert mono-seed invariants**

- **Found during:** Task 2 verification (`pytest -x` failed on this file after Task 1 reshaped the seed)
- **Issue:** Five tests asserted Phase-5 expectations against `upsert_agents` (4 rows, English `IDENTITY_BINDING_DIRECTIVE` anchor, D-13 catalog wording, etc.). All five broke when `upsert_agents` started seeding 1 Ukrainian row.
- **Fix:** Rewrote each test:
  - `test_default_models` → `test_default_model` (asserts only `triage` row + `Підтримка` display_name)
  - `test_subagent_instructions_have_anti_halluc` → `test_mono_instructions_have_anti_halluc` (asserts `ANTI_HALLUC_MONO_UK` anchors the end)
  - `test_every_agent_starts_with_identity_binding_directive` → `test_triage_starts_with_identity_binding_directive_uk` (asserts the UK directive anchors the start)
  - `test_catalog_instructions_use_structured_filter_wording` → `test_mono_instructions_include_catalog_limit_guidance` (asserts the prompt's `limit=1000` directive + `search_products` reference)
  - `test_upsert_agents_is_idempotent` updated to `len == 1` instead of `len == 4`
- **Files modified:** `services/backend/tests/test_seed_agents.py`
- **Commit:** d837a6f (bundled with Task 2)

**2. [Rule 1 — Test lockstep] Updated `tests/test_agent_prompt_invariants.py` to accept EITHER anchor**

- **Found during:** Task 2 verification (full `pytest -x` failed at the WR-05 anchor assertion in `_strip_locked_directive`)
- **Issue:** `_strip_locked_directive` asserts the LOCKED English `IDENTITY_BINDING_DIRECTIVE` anchors the prompt; the mono-Ukrainian seed uses `IDENTITY_BINDING_DIRECTIVE_UK` instead. The forbidden-substring scan does not contain matches against either Ukrainian or English text in the new body, so the substantive invariant still holds — just the strip-prefix logic needed an OR-clause.
- **Fix:** `_strip_locked_directive` now tries `IDENTITY_BINDING_DIRECTIVE_UK` first, falls back to `IDENTITY_BINDING_DIRECTIVE`, and asserts at least one matches. Forks that re-seed the multi-agent graph still honour the English anchor; the mono demo honours the Ukrainian anchor.
- **Files modified:** `services/backend/tests/test_agent_prompt_invariants.py`
- **Commit:** d837a6f (bundled with Task 2)

**3. [Rule 3 — Blocking lint] Suppressed E501 file-wide on `app/agents/seed.py`**

- **Found during:** Task 1 verification (`uv run ruff check` failed with 9× E501 inside the Ukrainian body)
- **Issue:** The verbatim Ukrainian body has Cyrillic sentences running past 100 columns by design. Reformatting would break the byte-for-byte source-of-truth contract; moving the body to a data file is out of scope.
- **Fix:** `# ruff: noqa: E501` at the top of `services/backend/app/agents/seed.py` with an explanatory comment.
- **Files modified:** `services/backend/app/agents/seed.py`
- **Commit:** 9f28125 (Task 1)

**4. [Rule 3 — Blocking mypy] `CursorResult` isinstance narrow on `_run_wipe_agents`**

- **Found during:** Task 3 verification (`uv run mypy app/seed/run.py` reported `"Result[Any]" has no attribute "rowcount"`)
- **Issue:** SQLAlchemy 2.0's `AsyncSession.execute(delete(...))` returns `CursorResult` at runtime but is typed as `Result[Any]` in stubs.
- **Fix:** `assert isinstance(result, CursorResult)` runtime narrow before reading `.rowcount`. The assert is a real guard, not type-only — if SQLAlchemy ever changes its DML return type the operator print line stays correct rather than silently regressing.
- **Files modified:** `services/backend/app/seed/run.py`
- **Commit:** 13f9570 (Task 3)

### None from architectural rules

No Rule-4 events. No Rule-2 events (no missing critical functionality discovered; the threat model in the plan-spec did not assign mitigate dispositions to these files).

## Verification Performed

### In-worktree static checks (host `uv run`)

- `ruff check` clean on all 10 changed files
- `mypy app/agents/constants.py app/agents/seed.py app/agents/repo.py app/agents/factory.py app/crm_tools/catalog.py app/seed/run.py` clean
- `mypy app/` reports 8 errors in 5 unrelated files (`app/api/admin/ws.py`, `app/auth/ws.py`, `app/chatkit/server.py`, `app/persistence/repos/run_items.py`, `app/pubsub/events.py`) — pre-existing, NOT introduced by this quick task

### In-container test sweep (`docker compose exec backend uv run pytest ...`)

- `tests/test_agent_factory.py`: 4 passed
- `tests/test_seed_agents.py`: 5 passed
- `tests/test_agent_prompt_invariants.py`: 2 passed
- Full backend suite: **334 passed, 1 skipped, 0 failed**

### In-container operator-surface smoke

- `docker compose exec backend uv run python -m app.seed.run wipe-agents` against a live 4-row DB → `deleted 3 stale subagent rows`
- Re-running → `deleted 0 stale subagent rows` (idempotent)
- `docker compose exec backend uv run python -m app.seed.run agents` after the wipe → DB has exactly 1 row (`triage` / `Підтримка` / `gpt-5.4`, instructions start with `Ти спілкуєшся`)
- `python -m app.seed.run` (missing arg) → error listing `admin, agents, wipe-agents`
- `python -m app.seed.run typo` → error listing `admin, agents, wipe-agents`
- `make help` shows `wipe-agents` with the quick-260517-i8g docstring

### Byte-identicality cross-checks (git diff against the pre-task base `8869e86`)

- `git diff 8869e86..HEAD -- services/backend/app/agents/triage.py` → empty
- `git diff 8869e86..HEAD -- services/backend/app/agents/subagents/` → empty
- `git diff 8869e86..HEAD -- services/backend/app/agents/constants.py` → APPEND-ONLY (`__all__` extended, two new constants + their LOCKED comments at EOF; the three LOCKED English constants and their LOCKED comments unchanged)
- `git diff 8869e86..HEAD -- services/backend/app/crm_tools/catalog.py` → only the `search_products` docstring grew by one paragraph; signature + body untouched

## Verification Gaps (Deferred)

Per the constraint note "VERIFICATION-COMMAND CAVEATS — The plan's `<verify>` blocks include some commands that pipe through `python -c '...'` with apostrophes inside the Ukrainian text. Several of those will break the shell quoting if pasted verbatim", the listed verification commands were substituted with equivalent in-process Python smoke tests (above). Two end-to-end items are explicitly deferred:

- **Live user-frontend roundtrip:** sending a Ukrainian message like `"що у вас є з шоколаду?"` through the user FE and observing the Phase 6 admin Turn Detail view shows a `search_products` ToolCall with `limit=1000` was NOT exercised. Plan §verification item #3 calls this out as a human-UX-level check.
- **Multi-agent fork sanity (manual insert + restart):** plan §verification item #4 — manually adding 3 placeholder rows to flip back to the multi-agent graph — was NOT exercised. The factory's multi-agent branch is exercised by the 3 pre-existing tests in `test_agent_factory.py` (which now seed 4 rows via the inline helper), so the runtime path is covered by unit tests; the end-to-end manual flow is the deferred human check.

## Self-Check: PASSED

- [x] FOUND: 3 commit SHAs on the worktree branch (9f28125, d837a6f, 13f9570)
- [x] FOUND: `services/backend/app/agents/constants.py` modified (APPEND-only)
- [x] FOUND: `services/backend/app/agents/seed.py` modified (rewrite to single mono row)
- [x] FOUND: `services/backend/app/agents/repo.py` modified (softened get_all_by_key)
- [x] FOUND: `services/backend/app/agents/factory.py` modified (mono-vs-multi branch)
- [x] FOUND: `services/backend/app/crm_tools/catalog.py` modified (docstring nudge)
- [x] FOUND: `services/backend/app/seed/run.py` modified (wipe-agents subcommand)
- [x] FOUND: `Makefile` modified (wipe-agents target)
- [x] FOUND: `services/backend/tests/test_agent_factory.py` modified (4 tests, mono + 3 multi)
- [x] FOUND: `services/backend/tests/test_seed_agents.py` modified (Rule-1 auto-fix; 5 tests rewritten)
- [x] FOUND: `services/backend/tests/test_agent_prompt_invariants.py` modified (Rule-1 auto-fix; OR-anchor)
- [x] EMPTY: `git diff 8869e86..HEAD -- services/backend/app/agents/triage.py services/backend/app/agents/subagents/`
