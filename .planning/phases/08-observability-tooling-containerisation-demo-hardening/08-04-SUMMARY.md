---
phase: 08-observability-tooling-containerisation-demo-hardening
plan: 04
subsystem: backend
tags: [phase-8, seed, conversations, idempotent, mock-llm-consumer, faker, uk-locale, grafana-data-source]

# Dependency graph
requires:
  - phase: 08-observability-tooling-containerisation-demo-hardening (plan 01)
    provides: faker promoted to backend runtime deps; settings.mock_llm boolean + BEND-08 production-refusal guard.
  - phase: 08-observability-tooling-containerisation-demo-hardening (plan 03)
    provides: app.mock_llm package (mock_run_streamed free function + 7 MockScenario constants); chatkit/server.py MOCK_LLM swap conditional; tests/integration/ layer with auto-discovered parent fixtures (session + seed_conversation).
  - phase: 05-agents-persist-run-hooks
    provides: PersistRunHooks (4 async callbacks fired by mock_run_streamed); AgentKitContext dataclass (db_session, user_session, customer_id, bus, crm fields).
  - phase: 07-frontends
    provides: Conversation model has customer_id + is_new_customer NOT NULL (Phase 7.3 D-15/D-16) — the seeder populates both fields with the constant SEED_CUSTOMER_ID.
provides:
  - "services/backend/app/seed/conversations.py — FAKER_SEED=42, CONVERSATION_COUNT=55, DEMO_NAMESPACE, SeedRecipe dataclass, build_recipes(now), upsert_demo_conversations(session)."
  - "services/backend/app/seed/run.py — conversations subcommand dispatch arm + _run_conversations() engine-bootstrap helper."
  - "Makefile — seed-conversations target + extended seed: aggregate (chains seed-crm → seed-admin → seed-agents → seed-conversations)."
  - "services/backend/tests/integration/test_seed_conversations.py — 6 tests pinning POL-01 count, POL-02 idempotency, THREE-source seed determinism, index-4 outlier, Pitfall #3 turns-not-empty, and the WARNING 2 weekend-cluster contract."
affects: [08-06, 08-07, 08-08]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Deterministic idempotent seeder via UUID5(DEMO_NAMESPACE, ``demo-conv-{i}``) — every recipe maps to a stable conversation id, so re-runs DELETE-then-INSERT per id and per-orphan rows (from prior dev seeding before the namespace was minted) never collide. POL-02 idempotency is per-id, not per-table."
    - "Backdate-after-hook pattern: PersistRunHooks writes Turn/ToolCall rows with ``datetime.now(UTC)`` (the production hot-path invariant); the seeder post-processes each conversation's rows with a single UPDATE per table shifting started_at + completed_at by (hook_t0 − recipe.started_at). Relative durations are preserved; absolute timestamps move into the 30-day window. Grafana's Postgres-backed admin-mirror panels (Plan 02 D-01) immediately show 30 days of distribution."
    - "Plan 03's MOCK_LLM mock_run_streamed surface is consumed directly (not via the chatkit/server.py swap conditional) — the seeder builds its own AgentKitContext + PersistRunHooks and calls mock_run_streamed inline. This isolates the seed run from any ChatKit transport layer and means future fork engagements that replace ChatKit can still seed conversations through Agents-SDK-equivalent paths."

key-files:
  created:
    - "services/backend/app/seed/conversations.py (full seeder module — ~330 lines including the D-anchored docstring, deterministic recipe builder, idempotent upsert, and backdate post-processor)."
    - "services/backend/tests/integration/test_seed_conversations.py (6 integration tests; 2 pure-unit tests on build_recipes for determinism + weekend-cluster contract; 4 DB-coupled tests on count/idempotency/outlier/Pitfall #3)."
  modified:
    - "services/backend/app/seed/run.py (subcommand dispatch arm for ``conversations`` + ``_run_conversations`` helper mirroring ``_run_admin`` engine-bootstrap pattern; local import inside helper avoids any future cycle risk if app.mock_llm later imports from app.seed)."
    - "Makefile (.PHONY list extended with seed-conversations; ``seed:`` aggregate extended to chain through seed-conversations; new ``seed-conversations`` target with the canonical backend-container-prereq guard and ``docker compose exec -T -e MOCK_LLM=1`` invocation)."

key-decisions:
  - "Backdate Turn/ToolCall absolute timestamps post-hook rather than patching PersistRunHooks to accept a frozen ``now`` injection. Production must keep using ``datetime.now(UTC)`` (the entire Phase 5 OBS-01 / Phase 6 stats contract reads ``Turn.started_at`` as a monotonic real-clock value). Patching the hook to take an optional ``now_override`` would either add a code path nobody else uses or risk silent test-vs-production drift. A single per-conversation UPDATE after the hook fires is the minimal-coupling fix: PersistRunHooks stays untouched, the seeder owns the time-shift, and Grafana panels populate correctly."
  - "uuid5-derived ids + per-id delete-then-insert (not TRUNCATE) for idempotency. A TRUNCATE-and-reseed approach would wipe ALL conversations rows (including non-seed dev data from earlier sessions) and break the principle that ``make seed-conversations`` is additive to other seeded surfaces. The namespace + per-id approach also means commercial forks can run the seeder against a populated commercial DB without nuking real customer conversations — the UUID5 namespace guarantees no collision with uuid4 production ids."
  - "Constant SEED_CUSTOMER_ID across all 55 conversations (single Phase 7.3 customer_id sentinel) rather than 15-20 distinct customer_ids round-robined over the CRM customers table. The MOCK_LLM pipeline doesn't hit the CRM at all; the customer_id field is purely a NOT NULL constraint Phase 7.3 imposed. Commercial forks that want per-conversation customer_id linkage swap one line in ``_insert_conversation_row``. Single value keeps admin Conversation Detail's 'View customer' link target stable for the demo."
  - "Local import of ``upsert_demo_conversations`` inside ``_run_conversations()`` (not module-top). Mirrors ``_run_agents`` posture — pre-empts future import-cycle risk if ``app.mock_llm`` or ``app.agents.hooks`` ever pulls anything from ``app.seed``. ``_run_admin`` keeps the module-top import style because there's no cycle risk there; the conservative posture in the new helper is symmetric with ``_run_agents``."

patterns-established:
  - "THREE-source Faker seed pattern reused verbatim from services/crm/app/seed/run.py:40-43 — Faker.seed (class-level) + fake.seed_instance (instance-level) + random.seed (stdlib). The unit test ``test_idempotent_first_user_name`` calls build_recipes(now) with two different ``now`` values and asserts recipes[0].user_name matches across runs; a regression that drops any one of the three seed calls (e.g. converting to a fresh fake.seed only) fails this test immediately."
  - "Outlier-planting if/elif ladder with explicit-arm-before-fallback discipline. Indices 31..34 satisfy BOTH the weekend-cluster predicate AND the i%3==0 fallback (33 is the bug-trap); the explicit weekend-cluster arm must come first. test_weekend_cluster_indices_use_search_product enforces this contract so a future refactor that re-orders the arms gets caught at test time, not at demo time."
  - "Integration-tests-against-live-Postgres pattern reused from Plan 03 (tests/integration/ folder + nested-conftest auto-discovery). The new test file requests ``session`` + nothing else; the parent ``tests/conftest.py`` per-test TRUNCATE keeps tests isolated. Plans 06 and beyond add more integration tests in the same folder without fixture duplication."

requirements-completed: [POL-01, POL-02, TEST-02]

# Metrics
duration: 22min
completed: 2026-05-18
---

# Phase 08 Plan 04: Demo Conversation Seeder Summary

**Demo conversation seeder shipped: 55 Ukrainian-locale conversations spread across the last 30 days with planted outliers (cancel-nonexistent, slow-tool, attachment, returns, weekend cluster), driven through the Plan 03 MOCK_LLM=1 ``mock_run_streamed`` so PersistRunHooks writes normalised Turn + ToolCall rows; UUID5-derived deterministic ids + post-hook timestamp backdating give POL-02 idempotency and Grafana's 30-day Postgres-backed panels a real distribution shape on first ``make demo``.**

## Performance

- **Duration:** 22 min wall-clock (RED commit 07:53:37 → final commit 08:16:16)
- **Started:** 2026-05-18T07:53:37Z
- **Completed:** 2026-05-18T08:16:16Z
- **Tasks:** 2 (Task 1 RED + GREEN; Task 2)
- **Files modified:** 4 (2 created + 2 modified)

## Accomplishments

- **POL-01 (≥50 conversations across 30 days):** ``services/backend/app/seed/conversations.py::upsert_demo_conversations`` produces 55 conversations distributed across the last 30 days. Hour-of-day is weighted toward business hours (9-17 weekdays) with a deliberate weekend cluster at indices 31..34. Recipe-level distribution is deterministic (THREE-source Faker seed); the live DB shows the dates spanning 2026-04-23 → 2026-05-17 with the expected business-hour-cluster shape.
- **POL-02 (idempotent + deterministic):** Re-running ``make seed-conversations`` keeps the conversation count stable (A=66 B=66 in the live DB across two consecutive runs). Conversation IDs are deterministic UUID5(DEMO_NAMESPACE, ``demo-conv-{i}``); the seeder does a FK-reverse DELETE (tool_calls → run_items → turns → chatkit_items → chatkit_threads → conversation) per id then re-INSERTs. Orphans from pre-namespace dev seeding (the 11 leftover rows) coexist without conflict.
- **Outliers planted at fixed indices (Pitfall #17 mitigation):** i=4 → SCENARIO_CANCEL_NONEXISTENT (graceful CRM 404), i=7 → SCENARIO_LONG_MULTI_TURN (4 tool calls), i=12 → SCENARIO_ATTACHMENT (zero tool calls), i=17 → SCENARIO_SLOW_TOOL (2s jitter for latency-histogram tail), i=23 → SCENARIO_RETURN_INITIATE, i=31..34 → SCENARIO_SEARCH_PRODUCT (weekend cluster). Every other index rotates between SCENARIO_SEARCH_PRODUCT (i%3==0) and SCENARIO_ORDER_STATUS.
- **Pitfall #3 contract enforced (PersistRunHooks fires):** Every seeded Conversation has ≥1 Turn row + (where the scenario has tool calls) ≥1 ToolCall row. Live DB after the run shows 113 turns + 88 tool_calls under the seeded conversations. The integration test ``test_turns_table_not_empty`` asserts ``turn_count >= conv_count`` so a future regression that silently dropped the hook invocations (the Plan 03 Pitfall #3 failure mode) gets caught at test time.
- **THREE-source Faker seed (CRM Additive Pitfall A mitigation):** ``Faker.seed(FAKER_SEED)`` + ``fake.seed_instance(FAKER_SEED)`` + ``random.seed(FAKER_SEED)``. The pure-unit test ``test_idempotent_first_user_name`` calls ``build_recipes(now)`` with two different ``now`` values and asserts ``recipes[0].user_name`` matches — a dropped seed call (e.g. losing the ``random.seed`` line) fails this immediately.
- **WARNING 2 (weekend-cluster arm) closed:** The if/elif ladder in ``build_recipes()`` has an explicit ``elif i in (31, 32, 33, 34):`` arm BEFORE the ``elif i % 3 == 0:`` fallback. The unit test ``test_weekend_cluster_indices_use_search_product`` enforces the D-02 docstring contract.
- **Make target wiring (TEST-02 partial — operator-facing entry point):** ``make seed-conversations`` standalone target works behind the canonical backend-container-prereq guard, invoking ``docker compose exec -T -e MOCK_LLM=1 backend uv run python -m app.seed.run conversations``. The ``seed:`` aggregate target chains seed-crm → seed-admin → seed-agents → seed-conversations so ``make seed`` from a clean stack populates the entire demo surface.
- **Zero regressions:** Full backend suite 369 passed + 1 skipped (was 363 + 1 pre-plan; +6 new tests = exact). Ruff clean (``--no-cache`` workaround for the pre-existing ``.ruff_cache`` permission issue). Mypy clean (with two ``# type: ignore[arg-type]`` markers documented inline on the AgentKitContext stub fields PersistRunHooks doesn't read).

## Task Commits

Each task was committed atomically; Task 1 followed the TDD RED/GREEN cycle:

1. **Task 1 RED:** ``16a1eeb`` — ``test(08-04): add failing tests for demo conversation seeder (POL-01 + POL-02)`` (6 integration tests in tests/integration/test_seed_conversations.py; fail with ``ModuleNotFoundError: No module named 'app.seed.conversations'``).
2. **Task 1 GREEN:** ``bea88bb`` — ``feat(08-04): add demo conversation seeder + seed/run.py dispatch arm (POL-01 + POL-02)`` (conversations.py module + seed/run.py dispatcher arm + test-file UTC import cleanup; 6 integration tests pass; 363 → 369 backend tests).
3. **Task 2:** ``23b813d`` — ``feat(08-04): wire make seed-conversations + extend make seed aggregate`` (Makefile new target + .PHONY list + extended ``seed:`` aggregate; ``make help`` lists the new target; twice-in-a-row idempotency verified at the Make-target level).

## Files Created/Modified

**Created (2):**

- ``services/backend/app/seed/conversations.py`` — Full seeder module (~330 lines including the D-01..D-05-anchored docstring). Exports ``FAKER_SEED``, ``CONVERSATION_COUNT``, ``DEMO_NAMESPACE``, ``SEED_CUSTOMER_ID``, ``SEED_AGENT_NAME``, ``SeedRecipe``, ``build_recipes``, ``upsert_demo_conversations``. Internal helpers ``_delete_if_exists``, ``_insert_conversation_row``, ``_drive_mock_scenario``, ``_backdate_rows`` keep the upsert path linear and reviewable.
- ``services/backend/tests/integration/test_seed_conversations.py`` — 6 tests (4 DB-coupled + 2 pure-unit). DB-coupled tests use the parent ``session`` fixture (auto-discovered from tests/conftest.py via nested-conftest). Pure-unit tests call ``build_recipes(now)`` directly with no DB.

**Modified (2):**

- ``services/backend/app/seed/run.py`` — Added ``elif subcommand == "conversations": await _run_conversations()`` to the dispatcher and the new ``_run_conversations`` helper at the bottom of the file. The helper mirrors ``_run_admin``'s engine + sessionmaker bootstrap with the same best-effort ``engine.dispose()`` in a finally block. Local import of ``upsert_demo_conversations`` inside the helper (Phase 4 import-cycle-defence posture).
- ``Makefile`` — Added ``seed-conversations`` to the .PHONY list; extended ``seed:`` aggregate to chain through ``seed-conversations``; new ``seed-conversations`` target with the standard backend-prereq guard and ``docker compose exec -T -e MOCK_LLM=1`` invocation. Slotted into the ``##@ Data`` section alongside the other ``seed-*`` targets.

## Decisions Made

See ``key-decisions`` frontmatter. Four plan-level decisions affect later phases:

1. **Backdate-after-hook pattern** for absolute timestamps — PersistRunHooks stays unchanged; the seeder owns the time-shift via a single per-conversation UPDATE pair (Turn + ToolCall). Grafana panels populate correctly; production hot-path remains untouched.
2. **UUID5 + per-id delete-then-insert** for idempotency — not TRUNCATE. Coexists with non-seed dev data; commercial forks can run the seeder against populated DBs without nuking real conversations.
3. **Constant SEED_CUSTOMER_ID** — single sentinel customer_id across all 55 conversations satisfies the Phase 7.3 NOT NULL constraint without consulting the CRM (which the MOCK_LLM pipeline never hits). Forks swap a single line for round-robin behaviour.
4. **Local import of upsert_demo_conversations inside _run_conversations()** — symmetric with ``_run_agents``; pre-empts future import-cycle risk.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Bug] Docstring literal collision with WARNING 2 acceptance gate**

- **Found during:** Task 1 GREEN verification (running the Task 2 grep gates).
- **Issue:** The plan's acceptance gate ``grep -c 'elif i in (31, 32, 33, 34):' services/backend/app/seed/conversations.py returns exactly 1`` failed initially because the original docstring (D-02) quoted the exact code arm ``elif i in (31, 32, 33, 34):`` inline as documentation. The grep matched both the docstring mention and the code, returning 2 instead of 1.
- **Fix:** Rewrote the docstring mention to "explicit weekend-cluster arm matching indices {31, 32, 33, 34}" (semantic prose, not the literal token). Code arm unchanged. Gate now returns exactly 1.
- **Files modified:** services/backend/app/seed/conversations.py (docstring only — no behaviour change).
- **Verification:** ``grep -c 'elif i in (31, 32, 33, 34):' services/backend/app/seed/conversations.py`` returns 1; ``test_weekend_cluster_indices_use_search_product`` still passes.
- **Committed in:** bea88bb (Task 1 GREEN commit — fixed before commit).

**2. [Rule 2 — Missing Critical] Backdate Turn + ToolCall + Conversation.last_activity_at post-hook**

- **Found during:** Task 1 GREEN design — plan-spec ``_drive_mock_scenario`` didn't mention timestamp backdating.
- **Issue:** ``PersistRunHooks`` uses ``datetime.now(UTC)`` for every Turn.started_at / Turn.completed_at / ToolCall.started_at / ToolCall.completed_at and also bumps ``Conversation.last_activity_at`` in on_agent_end. Without backdating, all 55 conversations would have their Turn rows timestamped NOW. The 30-day Grafana Postgres-backed panels (Plan 02 D-01 "Volume — conversations / day") would show a single spike at NOW instead of a distribution — defeating the entire purpose of the 30-day-distribution Conversation.started_at field.
- **Fix:** New ``_backdate_rows`` helper called per-recipe AFTER ``_drive_mock_scenario``. Reads the earliest Turn.started_at (hook_t0), computes ``delta = hook_t0 - recipe.started_at``, then UPDATEs Turn (started_at, completed_at) + ToolCall (started_at, completed_at) by ``- delta``, plus sets Conversation.last_activity_at to the latest post-shift Turn.completed_at.
- **Files modified:** services/backend/app/seed/conversations.py (new private helper).
- **Verification:** DB-side ``SELECT DATE(started_at), count(*) FROM turns GROUP BY ...`` shows dates spanning 2026-04-23 → 2026-05-17 with the expected business-hour distribution (not flat-at-NOW). Plan 02's foundation tests would catch a future regression that drops the backdate step at integration-test time (turn timestamps falling outside the 30-day window).
- **Committed in:** bea88bb (Task 1 GREEN commit — added as a deliberate-from-design addition, not a post-hoc patch).

**3. [Rule 3 — Blocking] mypy: SimpleNamespace stubs incompatible with AgentKitContext field types**

- **Found during:** Task 1 GREEN verification (``uv run mypy /app/app/seed/conversations.py``).
- **Issue:** ``AgentKitContext.request: Request`` and ``AgentKitContext.crm: CrmClient`` are strictly typed; ``SimpleNamespace()`` stubs fail with ``error: Argument "request" to "AgentKitContext" has incompatible type "SimpleNamespace"; expected "Request[State]"`` and the equivalent for ``crm``. The runtime contract is correct (PersistRunHooks never reads either field), but mypy under ``--strict`` flags the constructor call.
- **Fix:** Added per-field ``# type: ignore[arg-type]`` markers with an inline comment explaining the unused-field contract and pointing at ``tests/integration/test_mock_llm_streamer.py::_build_agent_kit_context`` (the same pattern already in use). Load-bearing typed fields (db_session, user_session, bus) remain strictly checked.
- **Files modified:** services/backend/app/seed/conversations.py.
- **Verification:** ``uv run mypy /app/app/seed/conversations.py /app/app/seed/run.py`` returns ``Success: no issues found in 2 source files``.
- **Committed in:** bea88bb (Task 1 GREEN commit).

**4. [Rule 1 — Bug] Test file ruff UP017 (use datetime.UTC alias)**

- **Found during:** Task 1 GREEN verification (full-suite ``ruff check``).
- **Issue:** Three calls in the RED-committed test file used ``timezone.utc`` instead of the ``datetime.UTC`` alias preferred by ruff UP017 (Python 3.13 convention). The rest of the backend codebase uses ``UTC`` uniformly.
- **Fix:** ``from datetime import timezone`` → ``from datetime import UTC``; replaced 3 ``tzinfo=timezone.utc`` call-sites with ``tzinfo=UTC``.
- **Files modified:** services/backend/tests/integration/test_seed_conversations.py.
- **Verification:** ``ruff check --no-cache app/seed/conversations.py app/seed/run.py tests/integration/test_seed_conversations.py`` returns ``All checks passed!``.
- **Committed in:** bea88bb (Task 1 GREEN commit — bundled with the implementation per the principle "commit fixes for files modified in this commit").

---

**Total deviations:** 4 auto-fixed (1 bug × docstring grep collision, 1 missing critical × backdate-after-hook, 1 blocking × mypy stub types, 1 bug × ruff UP017). All fixes essential for the plan's stated success criteria (idempotency contract, 30-day distribution panels populating correctly, type/lint cleanliness). Zero scope creep.

**Impact on plan:** No scope expansion. Backdate-after-hook (#2) is a behaviour-load-bearing addition that lets POL-01's 30-day distribution actually populate; the other three are either grep-gate-text fixes (#1, #4) or strict-typecheck contract fixes (#3). The plan-spec's ``_drive_mock_scenario`` placeholder block did not anticipate the time-shift requirement — documented here so future plans seeding through PersistRunHooks (POL-01 forks, Plan 06 cassette tests) factor in the time-shift step from the start.

## Issues Encountered

- **``.ruff_cache`` permission issue inside the backend container** — pre-existing env issue (not introduced by this plan). Workaround: use ``ruff check --no-cache``. Documented for future plans hitting the same wall; the underlying cause is the cache dir being owned by root after a previous container restart. Phase 8 docker-hardening (Plan 07 ``DOCKER-TROUBLESHOOTING.md``) is the natural owner of the long-term fix.
- **``mypy`` internal error on the standalone ``mypy <files>`` invocation from inside ``/app``** — pre-existing env issue (mypy 1.20.2 fails to traverse ``/app`` as root when invoked without a CWD that the cache can write to). Workaround: ``cd /tmp && uv run mypy /app/...``. Documented for future plans; mypy works fine via the project's standard ``make typecheck-backend`` (not exercised in this plan because the change is contained to two files).

## User Setup Required

None — no external service configuration required. The seeder runs entirely inside the backend container; ``settings.mock_llm`` already defaults to ``False`` (Plan 08-01 default), so the seeder's MOCK_LLM=1 environment variable is scoped to the single ``docker compose exec`` invocation per the new Make target. Production behaviour is unchanged.

## Next Phase Readiness

- **Plans 08-06 through 08-08 (this phase) are unblocked:**
  - Plan 06 (Playwright + MOCK_LLM TEST-04): the seeded conversations make admin Conversation Detail show realistic turn/tool-call shapes during the E2E demo flow; Playwright snapshots assert against the consistent uk_UA persona data.
  - Plan 07 (FORK_CHECKLIST + DEMO.md): the seed walkthrough is now concrete — ``make demo && make seed`` reliably reaches the populated-admin state; FORK_CHECKLIST §3's "truncate ``conversations`` / ``turns`` / ``tool_calls``" callout points at a real, populated table.
  - Plan 08 (deviation tests): the planted outlier at index 4 (cancel_order against non-existent order) is the canonical "deviation #1" referenced in CONTEXT.md's deviation-test design. The demo walkthrough already has a real example.

- **Grafana populated immediately on ``make demo``:**
  - Postgres-backed admin-mirror panels (Plan 02 D-01: Volume / Tool-usage / Duration distribution) show 30 days of data on first refresh.
  - Prometheus-backed ops panels still fill within ~60s of activity (independent of seed).
  - The deliberate weekend cluster at indices 31..34 (Sat/Sun afternoons) is visible as a non-flat shape on the by-day volume chart — Pitfall #17 "fake-looking flat seed" is mitigated.

- **No blockers.** All 6 integration tests green; full backend suite 369 passed + 1 skipped; idempotency verified end-to-end at the Make-target level (twice-in-a-row run keeps the count stable).

## Self-Check: PASSED

All 4 files present on disk (2 created + 2 modified). All 3 commit hashes (``16a1eeb``, ``bea88bb``, ``23b813d``) present in ``git log --oneline``. No missing items.

---
*Phase: 08-observability-tooling-containerisation-demo-hardening*
*Completed: 2026-05-18*
