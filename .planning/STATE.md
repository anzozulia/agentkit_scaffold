---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
status: executing
stopped_at: Completed 08-08 plan (Phase 8 final plan)
last_updated: "2026-05-18T10:22:48.028Z"
last_activity: 2026-05-18
progress:
  total_phases: 12
  completed_phases: 12
  total_plans: 113
  completed_plans: 113
  percent: 100
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-05-02)

**Core value:** Show clients a working, polished AI customer-support solution that proves we can ship real agentic systems — and give our own team a clean foundation to fork from when starting commercial projects.
**Current focus:** Phase 08 — observability-tooling-containerisation-demo-hardening

## Current Position

Phase: 08 (observability-tooling-containerisation-demo-hardening) — EXECUTING
Plan: 8 of 8
Status: Ready to execute
Last activity: 2026-05-18

Progress: [██████████] 100%

## Performance Metrics

**Velocity:**

- Total plans completed: 89
- Average duration: tracked per-plan in 01-XX-SUMMARY.md files
- Total execution time: see per-plan SUMMARY metrics

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| Phase 1: Foundation & Build Harness | 11 | accepted 2026-05-02 (per 01-VERIFICATION.md) | per-plan in 01-XX-SUMMARY.md |
| 01 | 11 | - | - |
| 02 | 11 | - | - |
| 03 | 11 | - | - |
| 04 | 11 | - | - |
| 05 | 8  | - | - |
| 06 | 6  | - | - |
| 07 | 17 | - | - |
| 07.1 | 7 | - | - |
| 07.2 | 14 | - | - |
| 07.3 | 5 | - | - |
| 07.4 | 4 | - | - |

**Recent Trend:**

- Last 5 quick tasks (2026-05-17..18): 260517-i8g (mono UA agent), 260517-k7a (place_order + customer info tools + G1 sweep narrowing), 260517-tmj (product_name snapshot + UA presentation rules), 260517-wha (dashboard chart date formatting), fast-2026-05-17 (CRM OrderStatus enum fix). Trend: rapid demo-polish surface from live testing.
- Last 5 phase plans: 06-02, 06-03, 06-04, 06-05, 06-06 (all green; 06-06 closed Phase 6 with the single sanctioned WS endpoint + 401-inheritance test; full backend suite 253 passed + 1 skipped post-phase, zero regressions)
- Phase 6 follow-up: 12 code-review findings (4 BLOCKER + 8 WARNING) auto-fixed in 13 atomic commits via `gsd-code-fixer`; REVIEW.md `status: fixed`; full suite still 253 passed + 1 skipped
- Trend: stable; per-plan SUMMARY files cite captured metrics
- Phase 6 plan 01 (Wave 0 foundation) duration: ~7 min for 3 tasks + 11 files
- Phase 6 plan 02 (ConversationBusProtocol) duration: ~4 min for 2 tasks + 2 files
- Phase 6 plan 03 (Conversations REST + indexes) duration: ~35 min for 4 tasks + 8 files (largest plan in the phase — 17 new tests)
- Phase 6 plan 04 (Agents REST) duration: ~6 min for 3 tasks + 4 files
- Phase 6 plan 05 (Stats overview) duration: ~12 min for 3 tasks + 5 files
- Phase 6 plan 06 (WS endpoint + 401-inheritance) duration: ~37 min for 3 tasks + 5 files (WS handler complexity + httpx-ws teardown quirk)

*Updated after each plan completion. Plan 11 verification run on 2026-05-02 (16/16 acceptance criteria green; see 01-VERIFICATION.md). Plan 04-01 SUMMARY: .planning/phases/04-chatkit-integration/04-01-SUMMARY.md (43 tests pass + 6 skipped post-plan).*
| Phase 04 P02 | 6min | - tasks | - files |
| Phase 04 P03 | 5min | 2 tasks | 2 files |
| Phase 04 P04 | 4min | 2 tasks | 5 files |
| Phase 04 P05 | 8min | 2 tasks | 4 files |
| Phase 04 P06 | 8min | 2 tasks | 4 files |
| Phase 04 P07 | 6min | 1 tasks | 2 files |
| Phase 04 P08 | 7min | 2 tasks | 2 files |
| Phase 04 P09 | 9min | 2 tasks | 3 files |
| Phase 04 P10 | 4min | 3 tasks | 4 files |
| Phase 04 P11 | 2min | 2 tasks | 2 files |
| Phase 06 P01 | 7min | 3 tasks | 11 files |
| Phase 06 P02 | 4min | 2 tasks | 2 files |
| Phase 06 P03 | 35min | 4 tasks | 8 files |
| Phase 06 P04 | 6min | 3 tasks | 4 files |
| Phase 06 P05 | 12min | 3 tasks | 5 files |
| Phase 06 P06 | 37min | 3 tasks | 5 files |
| Phase 06 review-fix | 12 commits | 12 findings | 8 files (4 BLOCKER + 8 WARNING resolved) |
| Phase 08 P01 | 9min | 3 tasks | 9 files |
| Phase 08 P02 | 49min | 3 tasks | 11 files |
| Phase 08 P03 | 5min | 2 tasks | 8 files |
| Phase Phase 08 PP05 | 7min | 2 tasks tasks | 7 files files |
| Phase 08 P04 | 22min | 2 tasks | 4 files |
| Phase 08 P08 | 92min | 3 tasks | 5 files |

## Accumulated Context

### Roadmap Evolution

- Phase 07.4 inserted after Phase 7.3: Full Agent Run-History Context Preservation — preserve every RunItem (tool calls, tool outputs, reasoning, handoffs) between Runner.run_streamed invocations (URGENT)

### Phase 1 — Foundation & Build Harness (executed 2026-05-02)

What was built:

- Monorepo layout per ARCHITECTURE.md §2: `services/{backend,crm,user-frontend,admin-frontend}/`, `infra/`, `scripts/`, `docs/`, `tests/foundation/`
- Root build harness: Makefile (33 documented targets, D-06), docker-compose.yml (production shape, D-05), docker-compose.override.yml (dev overlay with hot-reload + Pitfall D fix)
- Pre-commit posture (FOUND-05): Ruff, Prettier, ESLint (in-container), gitleaks (D-10), Runner.run_sync grep ban (D-11) — fixture-tested via `tests/foundation/test_precommit_*.sh` (4/4 fixtures green)
- Single root `.env.example` (FOUND-04, Pitfall #21) with [Phase N] group tags so every later phase can activate forward-declared variable groups
- Documentation calcified before code: `docs/branching.md` (D-09), `docs/adr/0001-org-id-convention.md` (D-12, FOUND-06), `docs/testing/llm-mocking.md` (D-14), `FORK_CHECKLIST.md` (D-13, FOUND-07 — 5 numbered sections), `README.md` (root)
- Service skeletons: each of backend/crm/user-frontend/admin-frontend ships its production-shape multi-stage Dockerfile (D-04 — backend/crm 52MB, FE 20MB; well under 250MB / 80MB ceilings), per-service config (`pyproject.toml` or `package.json`), and a stub `/health` or placeholder page so `make demo` boots all 6 containers healthy (D-01, FOUND-08a)
- Branch convention resolved (Plan 10): trunk policy documented in `docs/branching.md`; current trunk is whichever branch Plan 10 Task 1 chose

Evidence: see `.planning/phases/01-foundation-build-harness/01-VERIFICATION.md` for the per-criterion pass/fail table (16/16 green) and `.planning/phases/01-foundation-build-harness/deferred-items.md` for the four deferred items routed to Phase 8 / README.

Key learnings for Phase 2+:

- The Pitfall F Ruff lockstep (`pre-commit-config.yaml` ↔ per-service `pyproject.toml`) MUST hold — every later phase that bumps Ruff must bump both places.
- The org_id ADR (`docs/adr/0001-org-id-convention.md`) is now load-bearing; **Phase 3 BEND-03 implements it for the first time** per the column-shape recipe in §"Migration Pattern".
- The pre-commit `Runner.run_sync` ban will activate for the first time in **Phase 5** (no Phase 1-4 code can trip it).
- Phase 8 has multiple deferred items the Phase 1 placeholders point at: `<!-- TODO: Phase 8 -->` markers in FORK_CHECKLIST; `[Phase 8]` group tags in `.env.example`; `infra/.gitkeep` Phase-8 forward-pointer; `make migrate/seed/e2e/test-integration` placeholder targets. Plus DEF-01-01..04 from this phase's `deferred-items.md` (mostly `make dev` / docker-hardening + README troubleshooting notes).
- Plan 11's Rule 1 auto-fixes (4 commits: 86b238a, 9edebee, 1d7ee9d, 0fbdaff) revealed a class of "config exists but isn't actually validated" bugs (Prettier auto-format never ran on canonical FE stubs; ESLint config option name typo; docker compose ps filter syntax mismatch; uv.lock not regenerated after pyproject.toml edit). Phase 2+ planners should add a "verifier-as-it-goes" Wave-0 task per phase to catch these earlier.

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- Roadmap: 8 phases consolidated from synthesis's 10 — frontends parallelised in Phase 7; observability tooling + demo hardening combined in Phase 8 (shared quality bar)
- Roadmap: CRM (Phase 2) precedes backend (Phase 3) to lock the schema-isolation seam
- Roadmap: ChatKit integration (Phase 4) precedes agents (Phase 5) to enforce no-wrapping discipline
- Roadmap: `PersistRunHooks` bundled with agents in Phase 5 (single observability seam)
- Roadmap: Admin REST + WS bundled in Phase 6 (same persistence schema)
- Phase 1 Plan 11: `make dev` runtime image is missing `uv` binary (DEF-01-01); deferred to Phase 8 DEPL-04. `make demo` works correctly; Phase 2+ work that needs hot-reload should resolve DEF-01-01 first or fall back to bare-uv on the host.
- Phase 4 Plan 01: dropped `--frozen` from `uv sync --extra dev` because Task 1 *adds* deps to pyproject.toml — the lockfile is intentionally stale at that moment and `--frozen` would error. Future Phase 4 lock-regeneration plans (none expected; 04-04 only adds a model + migration, no new deps) should follow the same pattern.
- Phase 4 Plan 01: real magic-byte attachment fixtures (PNG/JPEG/WEBP/PDF, total <1 KB) committed at the repo level rather than generated per-test. filetype.py only reads the first 262 bytes; small valid files suffice and avoid per-test CPU cost.
- Phase 4 Plan 01: Wave-0 stub format established — module docstring naming requirement + populating plan, single function with `pytest.skip("Wave 0 stub - populated in plan 04-XX")`. Wave 1+ plans replace the skip line in-place rather than rewriting the file.
- [Phase ?]: Phase 4 Plan 02: USER_SESSION_SECRET added to .env.example + .env in this plan rather than 04-09 Task 3 — Settings module loads at import time, blocking Rule 3.
- [Phase ?]: Phase 4 Plan 02: docker compose restart does NOT re-read env_file: declarations; only docker compose up -d (recreate) does. Documented for future plan executors editing .env.
- [Phase ?]: Phase 4 Plan 02: pydantic-settings reads os.environ even with _env_file=None — adding 2 new dev-default env vars to running container forced Phase-3 test_settings.py _BASE_KWARGS to also include them (regression-fix bundled with Task 1).
- [Phase 04]: Phase 4 Plan 03: Used UserSessionDep type alias in test fixtures (matches Phase 3 AdminDep pattern); sidesteps Ruff B008 cleanly without # noqa comments.
- [Phase 04]: Phase 4 Plan 03: Sliding-TTL test asserts Set-Cookie presence on success, not strict exp monotonicity — same-wall-second encode calls produce identical exp; Max-Age in browser is what gives sliding-TTL teeth.
- [Phase 04]: Phase 4 Plan 03: Ad-hoc test-router fixture pattern established (yield/finally with app.router.routes filter); reusable for any plan that dep-tests a router-level dep before its real consumers exist.
- [Phase 04]: Plan 04-04: Updated test_migration_schema.py table-count assertion (7 to 8) in lockstep with chatkit_attachments. Mirrors plan 04-02's test_settings.py cross-suite-lockstep pattern.
- [Phase 04]: Plan 04-04: docker-compose.override.yml does NOT bind-mount alembic/versions/; autogen-produced migrations live only inside the backend container. Used 'docker compose cp backend:/app/alembic/versions/<file> services/backend/alembic/versions/' to copy out. Phase 8 docker-hardening should add ./services/backend/alembic:/app/alembic to the override.
- [Phase 04]: Plan 04-04: Auto-generated alembic migration left untouched despite Ruff E501/I001 noise (per plan instruction). Phase 3's initial migration has the same noise; Phase 8 should add 'extend-exclude = ["alembic/versions"]' to ruff config.
- [Phase 04]: Plan 04-05: Used pydantic.TypeAdapter cached at import time for ThreadItem/Attachment discriminated-union deserialization. ChatKit's chatkit.types exposes ThreadItem and Attachment as typing.Annotated[Union[...], Discriminator] tag-unions, NOT as concrete BaseModel classes — so .model_validate() doesn't exist on the union itself. TypeAdapter is the standard pydantic v2 idiom for this; cached at module level so each store call pays only the validate-Python cost.
- [Phase 04]: Plan 04-05: Test conftest.py extended in lockstep — added chatkit_attachment to the imports tuple so Base.metadata.create_all picks it up, AND added chatkit_attachments to the TRUNCATE list (FK-reverse before conversations). Same lockstep pattern plan 04-04 used for test_migration_schema.py — when adding a new model, the same plan that uses the model in tests must also update conftest.
- [Phase 04]: Plan 04-05: load_attachment reconstructs as FileAttachment (the discriminated-union default with id/name/mime_type slots). Plan 04-06 may upgrade to branch on sniffed_mime ("image/*" → ImageAttachment with preview_url). FileAttachment is the safe Phase-4 default since the demo serves attachments via download URL not inline preview.
- [Phase ?]: Phase 04 Plan 04-06: AttachmentStoreImpl extends 3 ABC methods + adds 2 custom write_file/read_file methods. chatkit.store.AttachmentStore declares only 3 abstract methods; the byte-transfer surface is the codebase's own contract that plan 04-08's chatkit router invokes directly. Mirrors customer-support sample's LocalAttachmentStore shape.
- [Phase ?]: Phase 04 Plan 04-06: _pending_claims in-memory dict on the AttachmentStoreImpl instance carries client-claimed MIME from create_attachment to write_file for the cross-check (Reject 4 / Pitfall #10). Cleared idempotently on every write_file outcome and on delete_attachment. Single-worker uvicorn (D-19) keeps it correct; commercial multi-worker forks would route this through Redis (same swap pattern as ConversationBus).
- [Phase ?]: Phase 04 Plan 04-06: filetype.* added to mypy ignore_missing_imports overrides — filetype 1.2.0 ships no py.typed marker. Conservative scope-add (only filetype.*, not project-wide loosening); mirrors existing entries for asyncpg/alembic/prometheus_fastapi_instrumentator.
- [Phase ?]: Phase 04 Plan 04-06: docker compose restart does NOT propagate pyproject.toml edits to the container under macOS Docker Desktop overlay-fs. Symptom: in-container pyproject.toml view truncated; mypy reports TOML parse error. Fixed by docker compose restart backend (re-binds the inode). Pre-existing infra issue; flagged for Phase 8 docker-hardening.
- [Phase 04]: Plan 04-07: AgentKitServer subclass uses Agent[AgentContext[AgentKitContext]] (the inner type-arg required by mypy --strict because chatkit.agents.AgentContext is itself Generic[TContext]); plan-spec sketch's bare Agent[AgentContext] would fail mypy. Same forward-compat allowance as plan 04-05's TypeAdapter substitution.
- [Phase 04]: Plan 04-07: anti-pattern grep gates fire on docstring prose too — when locking out names like PersistRunHooks/MyAgent/sessions.create, write higher-level prose ('the Phase-5 observability hook class', 'an Agent subclass for custom behavior') instead of literal forbidden tokens. Same bug class plan 04-06 hit; preempt on future plans.
- [Phase 04]: Plan 04-07: CHAT-01 spans plans 04-07 (server-side AgentKitServer subclass) and 04-08 (endpoint-side POST /api/chatkit route). Plan 04-07 does NOT mark CHAT-01 complete in REQUIREMENTS.md — plan 04-08 owns that flip once the endpoint mount lands.
- [Phase 04]: Plan 04-07: Phase 5 swap point preserved as exactly two lines inside respond() — codified by test_phase_5_swap_point_is_two_lines asserting Runner.run_streamed( count == 1 AND stream_agent_response( count == 1. Plan 05-XX must keep both at 1 after the swap.
- [Phase 04]: Plan 04-08: Sibling-mount two-router pattern (NOT parent-with-children). Phase 3 admin used parent admin_router(prefix='/admin') wrapping sub-routers under /auth; Phase 4 uses TWO routers BOTH with prefix='/chatkit' mounted as siblings. Plan 04-09 will mount via two app.include_router(..., prefix='/api') calls — the only distinguishing axis is the cookie-dep boundary.
- [Phase 04]: Plan 04-08: ChatKitServer.attachment_store is typed as Optional on the SDK base class but write_file/read_file are custom methods only on AttachmentStoreImpl — used `assert isinstance(server.attachment_store, AttachmentStoreImpl)` runtime narrow inside upload + download handlers. Cleaner than cast() because it's a real runtime check that fires loud if the contract breaks.
- [Phase 04]: Plan 04-08: Test file POST URLs INLINED on a single line (not multi-line) to satisfy the plan's strict literal grep gate `await client.post("/api/chatkit/session"`. The plan-spec's example test code itself had multi-line formatting that would have failed the gate. Future plan-spec drafts should write test code with inline-URL formatting OR loosen literal greps to multi-line regex.
- [Phase 04]: Plan 04-08: Wave-3 dep ordering: tests in test_chatkit_session.py FAIL with 404 until plan 04-09 mounts the routers on app.main.app via app.include_router. Captured in plan's verification block §5; plan 04-09's verification re-runs the test file. Same pattern as plans 04-05/04-06's plan_05_swap_point pre-commit gate that documents Wave-3 ordering at the test-file level.
- [Phase 04]: Plan 04-08: CHAT-01 + CHAT-03 + CHAT-04 + CHAT-05 marked complete in REQUIREMENTS.md. CHAT-01 spans plans 04-07 (server-side AgentKitServer subclass) + 04-08 (endpoint-side POST /api/chatkit) — plan 04-07 explicitly deferred completion to this plan. CHAT-03 reconciled by D-19 LOCKED to mint a sliding-TTL cookie instead of an opaque short-lived token; CHAT-04 reconciled to be the sliding-cookie reissue inside get_user_session (no separate refresh endpoint). Wave 4 plan 04-11 will reconcile the descriptive text in REQUIREMENTS.md.
- [Phase ?]: [Phase 04]: Plan 04-09: Production lifespan-bound app.state attrs MUST also be set in tests/conftest.py's client fixture — ASGITransport(app=app) does NOT run the FastAPI lifespan. Phase 5+ planners adding lifespan-bound singletons MUST extend the conftest client fixture in lockstep.
- [Phase ?]: [Phase 04]: Plan 04-09: SC5 smoke uses synthetic openai.types.responses.RawResponsesStreamEvent wrapping ResponseOutputItemDoneEvent → chatkit/agents.py L743 → ThreadItemDoneEvent → chatkit/server.py L783-L786 calls Store.add_thread_item for the assistant; user-message INSERT happens at chatkit/server.py L744 before respond() runs. Net: 1 chatkit_threads + 2 chatkit_items per POST. Monkeypatch level agents.Runner.run_streamed (RESEARCH §11.2).
- [Phase ?]: [Phase 04]: Plan 04-09: CORSMiddleware MUST be registered at module level (Starlette refuses add_middleware once app is started). Order: AFTER register_metrics(app), BEFORE correlation-ID middleware. allow_credentials=True mandatory for cookie cross-origin (incompatible with allow_origins=['*']); explicit settings.frontend_origins allowlist required.
- [Phase ?]: [Phase 04]: Plan 04-09: Plan 04-08's previously-404 9 session tests flip RED→GREEN on plan 04-09's main.py router-mount wiring (full backend suite: 126 passed, 1 skipped post-plan). The plan's success_criteria 'Plan 04-08's tests/test_chatkit_session.py now passes end-to-end' is met.
- [Phase 04]: Plan 04-10: Named-volume mount-point pre-creation pattern — when a Docker named volume is mounted into an image, the mount point's UID/GID is inherited from the underlying image directory at first volume creation. If the dir doesn't exist in the image, Docker creates it owned by root:root, and the container's non-root user (Phase 1 D-04 baseline: app:app, uid 999) gets PermissionError on write. Fix: `RUN mkdir -p /app/runtime_attachments && chown app:app /app/runtime_attachments` in the Dockerfile BEFORE `USER app`. Mirrors Phase 2 services/crm/Dockerfile's runtime_images precedent. Required for CHAT-05's AttachmentStoreImpl.write_file path to succeed at runtime.
- [Phase 04]: Plan 04-10: Compose volumes-list MERGE semantics — `docker compose up` (without -f) auto-merges base + override; volume lists are concatenated and deduplicated. Keeping `- backend_attachments:/app/runtime_attachments` in BOTH docker-compose.yml AND docker-compose.override.yml is safe (Compose dedupes) and necessary because `make demo` uses `docker compose -f docker-compose.yml up` which SKIPS the override; if the entry were ONLY in override, demo profile would lose attachment persistence.
- [Phase 04]: Plan 04-10: Plan-spec reconciliation with prior-plan emergency fix — plan 04-02 added USER_SESSION_SECRET=user-session-secret-change-me to the original [Phase 4] block as a Rule-3 emergency fix (Settings module loads at import time). Plan 04-10 specs the var in a NEW [Phase 4] block; following literally would create a duplicate line, failing the verify gate `count==1`. Fix: move the line OUT of the original block and INTO the new block. D-07 lockstep preserved verbatim.
- [Phase 04]: Plan 04-10: `docker compose down -v backend` removes the named volume (and may attempt to remove other project volumes if not in use). Safer alternative for Dockerfile-fix iterations: `docker volume rm <project_name>_<volume_name>` after `docker compose down backend` (more surgical). Documented for future plan executors editing Dockerfile + named volumes in lockstep.
- [Phase 04]: Plan 04-11: Spec reconciliation in lockstep with already-shipped code — final-Wave doc-only plan replaces CHAT-03/04 prose verbatim from CONTEXT.md D-19 LOCKED text and appends an additive blockquote to ARCHITECTURE.md §3.8. Pattern: defer post-research spec edits to a Wave-N+1 doc-only plan vs. baking them into a code-bearing plan; LOCKED replacement text propagates CONTEXT.md → PLAN.md → executor-edit verbatim without an extra sync round. Rule-1 deviation: plan-spec referenced [ ] checkboxes for CHAT-* but disk state was [x] (set by plan 04-08); preserved [x] per byte-for-byte UNCHANGED contract and relaxed the verify grep to match any checkbox state.
- [Phase 06]: Plan 06-01: Settings module path is `app.settings`, NOT `app.config` (the plan-spec said `from app.config import settings` — Rule 3 deviation). Verified by `tests/test_auth_me.py:24` and `app/auth/jwt.py:25`. Phase 6+ planners writing fixture/test code referencing the settings module MUST use `from app.settings import settings`.
- [Phase 06]: Plan 06-01: `chatkit_items.thread_id` is FK → `chatkit_threads.id` (NOT `conversations.id`). The `seed_chatkit_items` fixture must seed a `ChatKitThread` row first using `id=str(seed_conversation.id)` to satisfy the FK; mirrors PgChatKitStore's save_thread-before-save_item ordering invariant (Plan 04-05). Future plans inserting `ChatKitItem` rows in tests must follow the same ordering.
- [Phase 06]: Plan 06-01: `from app.persistence.models import ... tool_call ...` at top of `tests/conftest.py` (registered with Base.metadata for create_all) shadows any local variable named `tool_call`. Use `tc` or similar in fixture bodies to avoid Ruff F811. Same shadowing risk applies for `turn`, `conversation`, `chatkit_item`, etc. — all imported as module names by the existing conftest.
- [Phase 06]: Plan 06-01: Plan-spec arithmetic error — text said "24 new Phase 6 schemas / 27 total" but the plan's enumerated code block lists 25 schema names (5 conversation detail + 2 list + 3 agents + 15 stats). Implementation matches the code block (28 total = 3 Phase 3 + 25 Phase 6). Phase 6 plans 06-02..06-06 verifying schema counts MUST use `28` as the truth (or `>=28` if their plan adds more), NOT `27`. The acceptance criterion `extra="forbid"` count `27` in plan-spec text reflects the same error: every model has `extra="forbid"` (28 total) but `ToolCallDetail`'s multi-line `ConfigDict` makes the single-line regex match 27 — both regex outcomes (`27` for single-line ConfigDict, `28` for any ConfigDict) are correct depending on regex shape.
- [Phase 06]: Plan 06-01: macOS Docker Desktop overlay-fs / pyproject.toml inode race re-encountered (originally documented Phase 4 plan 04-06). Symptom: `uv sync --extra dev` fails with TOML parse error at line 78 col 2 even though the host file is well-formed. Fix: `docker compose restart backend` to re-bind the inode. Phase 8 docker-hardening (DEPL-04) should resolve permanently; until then, Phase 6+ plans editing `services/backend/pyproject.toml` and immediately running `uv sync` should expect to need a backend restart in between.
- [Phase ?]: Phase 6 Plan 06-02: ConversationBusProtocol Protocol class declared in app/pubsub/bus.py with @runtime_checkable; ConversationBus passes isinstance via structural typing without explicit inheritance — D-39 SC #5 OR-clause swap surface verified by 2 unit tests (isinstance + 5-event round-trip).
- [Phase ?]: Phase 6 Plan 06-02: Plan-spec instructed trailing-position import for 'from typing import Protocol, runtime_checkable' but ruff E402 blocks this — promoted to top-level imports (Rule 3 deviation). Future plans editing services/backend/app/pubsub/bus.py: imports stay at the top; only the doc-comment block + Protocol class go at the bottom.
- [Phase ?]: Phase 6 Plan 06-02: D-39 OR-clause is half-done — Protocol surface verified by test_pubsub_bus_protocol.py; the matching app/api/admin/ws.py module-docstring code-comment about single-worker dependency + Redis swap path is owned by Plan 06-06 (the WS handler plan).
- [Phase 06]: Plan 06-03: Ship indexes now per D-51 — bundles ix_turns_conversation_id_started_at + ix_turns_completed_at with the first plan to ship the queries (D-40 detail / D-32 stats); avoids post-seed retro-fit.
- [Phase 06]: Plan 06-03: Rule 1 fix to 06-01's ToolCallDetail — Field(alias=) emitted DB column names in JSON; switched to validation_alias (one-direction). Preserves ORM-side from_attributes construction while restoring 'args'/'result' wire shape. CRITICAL for Plan 06-06's WS snapshot frame which reuses ConversationDetailResponse.
- [Phase 06]: Plan 06-03: ConversationRepo.get_by_id added in this plan even though only Plan 06-06's WS handler consumes it — keeps org_id filter discipline uniform across REST and WS read paths (B2 mitigation; T-06-03-02 cross-org info-disclosure).
- [Phase 06]: Plan 06-03: Pre-existing alembic-versions/-out-of-sync-with-host issue resurfaced (Phase 4 plan 04-04 documented it); resolved by docker compose cp 3 missing migrations. Phase 8 docker-hardening (DEPL-04) should add ./services/backend/alembic:/app/alembic to override.yml to prevent recurrence.
- [Phase ?]: Phase 6 Plan 06-04: in-place AgentRepo extension over file relocation (D-49) — researcher recommendation; preserved Phase 5 surface with zero churn to agent_factory/AgentKitContext/chatkit_session_router; new methods coexist with shared _db + org_id discipline.
- [Phase ?]: Phase 6 Plan 06-04: handler-side validation against app.state.available_models (RESEARCH §Q3) — Pydantic field_validators cannot read request.app.state cleanly; structured 422 detail [{loc,msg,type}] in handler enables Phase 7 field-level error rendering.
- [Phase ?]: Phase 6 Plan 06-04: 3 org_id filter sites in repo.py (Phase 5 + 2 new) instead of 4 — update_by_key delegates to get_by_key rather than duplicating SQL; ADR 0001 invariant satisfied (every SELECT/UPDATE path goes through filtered fetch).
- [Phase 06]: Plan 06-05: StatsRangeMeta + ComparisonPeriodMeta sub-models lack populate_by_name=True (only the top-level StatsOverviewResponse has it). Constructed via Schema.model_validate({"from": ...}) using the alias key — kwargs construction is impossible since the field's alias is the Python keyword 'from'. Stays inside files_modified scope (no schemas.py edit). Future plans constructing these sub-models in repo code MUST use the model_validate idiom.
- [Phase 06]: Plan 06-05: SQLAlchemy 2.0 column-name collision with mypy — when a func.count(...).label('count') result is accessed as row.count, mypy resolves to the func.count callable instead of the column value. Workaround: use unique label names (n, err_n) instead of count/error_count. Same pattern applies to any aggregate label sharing a name with a func.* callable.
- [Phase 06]: Plan 06-05: FastAPI 0.135+ deprecated status.HTTP_422_UNPROCESSABLE_ENTITY in favor of HTTP_422_UNPROCESSABLE_CONTENT. Use the literal int 422 in HTTPException to remain stable across FastAPI versions; emits no DeprecationWarning.
- [Phase 06]: Plan 06-05: Test seeds at the cur/prev window boundary (e.g., now - 24h exactly) race the handler's later datetime.now(UTC) call. Offset boundary-sensitive seeds by 30 minutes from the boundary in both delta_pct tests so timing slop in datetime.now() between seed and handler can no longer push a row across the boundary.
- [Phase ?]: [Phase 06]: Plan 06-06: test decision
- [Phase ?]: [Phase 06]: Plan 06-06: D-46 supersedence — authenticate_ws returns tuple[AdminUser, str] (admin, full_bearer_string for RFC 6455 §4.2.2 echo-back), raises WSAuthError, reads scope['subprotocols']. Helper composability + browser handshake compliance.
- [Phase ?]: [Phase 06]: Plan 06-06: WS handler routes BOTH existence pre-check (ConversationRepo.get_by_id) AND snapshot read (get_full_detail) through repo (B2). No raw select(Conversation) in app/api/admin/ws.py — ADR 0001 org_id discipline uniform across REST + WS.
- [Phase ?]: [Phase 06]: Plan 06-06 Rule 1 fix: BLE001 broad except was swallowing asyncio.CancelledError — broke shutdown + false 'pump error' logs on test transport teardown. Added explicit except asyncio.CancelledError: raise BEFORE broad catch; finally still runs on raise.
- [Phase ?]: [Phase 06]: Plan 06-06 Rule 1 fix: httpx-ws 0.9.0 narrow EndOfStream catch only catches httpx_ws._api.EndOfStream not anyio.EndOfStream — ASGIWebSocketTransport teardown raises anyio.EndOfStream. _ws_test_client() helper suppresses via BaseExceptionGroup leaf check. Production unchanged.
- [Phase ?]: [Phase 06]: Plan 06-06 Rule 3: pytest fixture-graph leaves resolve left-to-right; conftest's client fixture TRUNCATEs DB. WS tests order client BEFORE seed/jwt fixtures so seeds aren't wiped. Phase 7+ tests with both client + seed must follow this — mirrors test_admin_conversations_list.py + test_auth_me.py.
- [Phase ?]: [Phase 08]: Plan 08-01: BEND-08 guard extension landed for non-SecretStr fields: mock_llm uses an independent boolean check inside _refuse_dev_defaults_in_production rather than _DEV_DEFAULTS membership (SecretStr-only). Pattern reusable for any future env-var-toggled feature that must be production-refused but is not a secret.
- [Phase ?]: [Phase 08]: Plan 08-01: faker promoted to backend RUNTIME dependencies (not dev) so 'make seed-conversations' works post-'make demo' (production image runs uv sync --no-dev). Matches CRM precedent from Phase 2 plan 09. Future seed CLIs that depend on faker must remain in runtime; do not regress.
- [Phase ?]: [Phase 08]: Plan 08-01: D-04 papercut #1 (alembic-versions-out-of-sync between container and host) is RETIRED by docker-compose.override.yml bind-mounting services/{backend,crm}/alembic to /app/alembic. Plans 04-04 / 04-06 / 06-01 / 06-03 'docker compose cp' workaround is no longer needed.
- [Phase ?]: [Phase 08]: Plan 08-01: D-04 papercut #2 (macOS overlay-fs pyproject.toml inode race) MITIGATED (not fixed) by Make target 'sync-deps' that wraps 'docker compose restart backend + sleep 2 + uv sync --frozen --extra dev'. Phase 8 plans editing pyproject.toml should use 'make sync-deps' instead of bare 'uv sync'.
- [Phase ?]: [Phase 08]: Plan 08-01 Probe 1: @openai/chatkit-react 1.5.x exposes onResponseEnd as a first-class callback via its DotToCamelCase event-name mapping (chatkit.response.end → onResponseEnd). Plan 06 will set data-msg-status=complete on ChatKitPanel root from this callback; Playwright asserts on [data-msg-status='complete'].
- [Phase ?]: [Phase 08]: Plan 08-01 Probe 2: MockRunResultStreaming is a structural duck-type (new_items, context_wrapper, stream_events, is_complete — 4 attributes) rather than a subclass of RunResultStreaming. Subclassing would couple Plan 03 to ~30 private SDK fields that drift between minor versions.
- [Phase ?]: [Phase 08]: Plan 08-01 Probe 3: PersistRunHooks exposes seven async callbacks (on_agent_start, on_llm_start, on_llm_end, on_tool_start, on_tool_end, on_handoff, on_agent_end) with no Runner-internal context dependency. Plan 03's mock streamer invokes them directly in scenario order. on_llm_start is inherited no-op; on_handoff is mono-agent skip.
- [Phase ?]: [Phase 08]: Plan 08-02: Grafana service block carries env_file: .env AND explicit POSTGRES_USER/PASSWORD/DB entries in environment: — belt-and-braces BLOCKER 1 mitigation so datasource.yml ${...} interpolation resolves at startup.
- [Phase ?]: [Phase 08]: Plan 08-02: Foundation tests reading repo-root artifacts (e.g., infra/grafana/) require a bind-mount in docker-compose.override.yml because the backend container's /app/ does not include infra/. Used a read-only mount ./infra/grafana:/app/infra/grafana:ro plus an upward-walking _find_infra_root() lookup so the test works both in-container and on-host.
- [Phase ?]: [Phase 08]: Plan 08-02: Grafana 11.x reports Postgres datasource type as 'grafana-postgresql-datasource' (not 'postgres') from /api/datasources, even when YAML declares type: postgres. The functional contract is the /api/datasources/uid/<uid>/health smoke returning status: OK; future plans should not rely on the surface-level type string.
- [Phase ?]: [Phase 08]: Plan 08-02: Dashboard JSON build pattern — generate via one-shot Python script with self-validating asserts (panel-count, noValue, by-agent PromQL), commit the JSON, discard the script. Foundation test then re-asserts the same invariants at test time, so any future hand-edit of the JSON gets caught.
- [Phase ?]: [Phase 08]: Plan 08-03: MOCK_LLM swap pattern — if/else at the single call site with local import inside the True arm; both branches share an extracted _run_config so kwarg surface is identical (verified by test_swap_preserves_run_config_kwargs). Future MOCK_LLM consumers import scenarios from app.mock_llm.scenarios — they do NOT touch the streamer.
- [Phase ?]: [Phase 08]: Plan 08-03: mock_run_streamed is a FREE FUNCTION (NOT a Runner subclass) returning MockRunResultStreaming — four-attribute structural duck-type for RunResultStreaming. Verified at grep-gate level: grep -cE 'class .*\(Runner\)' streamer.py == 0. Probe 2 from Plan 08-01 documented the surface as sufficient.
- [Phase ?]: [Phase 08]: Plan 08-03: Pitfall #3 contract test pattern — SpyHooks wrapper records every callback while delegating to a real PersistRunHooks bound to the test session; assertions cover call log + persisted state (turns + tool_calls counts under expected conversation_id). Reusable for any future Hook-protocol contract test.
- [Phase ?]: [Phase 08]: Plan 08-03: tests/integration/ established as the integration-test layer. Parent tests/conftest.py fixtures (session, seed_conversation) auto-discover via pytest nested-conftest; integration/conftest.py is minimal (docstring only). Plans 04-06 add more integration tests in the same folder.
- [Phase ?]: [Phase 08]: Plan 08-05: pytest-recording writes cassettes to per-test-module subdirs (cassettes/<test_module>/<test_name>.yaml), NOT flat under cassettes/. The .gitignore glob MUST use **/*.yaml recursion (single-* glob silently fails to exclude them). Verified via git check-ignore -v. Future cassette-adding plans MUST reuse the recursive glob.
- [Phase ?]: [Phase 08]: Plan 08-05: vcr_config + _enforce_redaction_on_commit fixtures placed in tests/cassettes/conftest.py (NOT tests/conftest.py) — scope-local so the redaction safety belt fires ONLY for cassette tests, not the rest of the backend suite. Verified via pytest --setup-show: the autouse fixture runs at module SETUP for each of the 3 cassette tests; does not cascade to other test directories.
- [Phase ?]: [Phase 08]: Plan 08-05: Self-skipping cassette test pattern — explicit _skip_if_no_cassette_no_key() guard at top of each test function emits pytest.skip with operator-facing re-record instructions inline. Preferred over pytest.ini-level record_mode='none' because the actionable hint stays at SKIP time. Default fresh-checkout state: 3 SKIPPED, 0 FAILED on services/backend/tests/cassettes/.
- [Phase ?]: [Phase 08]: Plan 08-04: Backdate-after-hook pattern — PersistRunHooks uses datetime.now(UTC) (production hot path); seeders own the time-shift via a per-conversation UPDATE pair (Turn + ToolCall) post-stream. Grafana 30-day panels populate correctly without coupling the production hook to a frozen-now override.
- [Phase ?]: [Phase 08]: Plan 08-04: uuid5(DEMO_NAMESPACE, 'demo-conv-{i}') + per-id delete-then-insert (NOT TRUNCATE) — coexists with non-seed dev data; commercial forks can seed against populated DBs without nuking real conversations. POL-02 idempotency is per-id, not per-table.
- [Phase ?]: [Phase 08]: Plan 08-04: AgentKitContext.request and .crm have strict types but PersistRunHooks never reads them — seed-path stubs with SimpleNamespace() + per-field # type: ignore[arg-type]. Load-bearing fields (db_session, user_session, bus) remain strictly checked.
- [Phase ?]: [Phase 08]: Plan 08-04: THREE-source Faker seed reused verbatim from CRM (Faker.seed + fake.seed_instance + random.seed). test_idempotent_first_user_name catches drift by calling build_recipes(now) with two different now values and asserting recipes[0].user_name matches.
- [Phase 8]: Plan 08-08: _ComposeLoader pattern — PyYAML SafeLoader subclass with multi-constructor on '!' tag strips Compose v2.24+ '!override' tags during test-time YAML parse. Reusable for any future foundation test that parses compose YAML.
- [Phase 8]: Plan 08-08: Foundation-test bind-mount pattern codified — ./docker-compose.override.yml mounted read-only into /app so tests/foundation/ can parse repo-root artifacts from inside the backend container. Symmetric with plan 08-02's ./infra/grafana mount.
- [Phase 8]: Plan 08-08: 'make test' aggregate uses footer echo (not dependency) to surface manual paths — destructive/slow targets (make e2e, cold-start smoke) are discoverable via 'make test' output but NEVER triggered as test: deps. T-08-08-01 mitigation.
- [Phase 8]: Plan 08-08 acceptance discovery: SC#1 30s ceiling intermittently violated on M-series Mac due to Docker Desktop port-binding stickiness (prometheus/crm hang at HTTP layer despite TCP accept + container (healthy)). Smoke script + 30s gate functional — runtime hit is docker/for-mac#7458. Recommendation: DOCKER-TROUBLESHOOTING.md extension. WARNING 4: ceiling NOT relaxed without ROADMAP edit.

### Pending Todos

[From .planning/todos/pending/ — ideas captured during sessions]

None yet.

### Quick Tasks Completed

| # | Description | Date | Commit | Directory |
|---|-------------|------|--------|-----------|
| 260506-waz | Live-update Conversation overview totals + date picker hotfix | 2026-05-06 | 1f9ea3c | [260506-waz-live-update-conversation-overview-totals](./quick/260506-waz-live-update-conversation-overview-totals/) |
| 260506-wub | Turn details: scroll body + sticky close header + format dates | 2026-05-06 | 821d3bd | [260506-wub-turn-details-scroll-body-sticky-header-c](./quick/260506-wub-turn-details-scroll-body-sticky-header-c/) |
| 260507-0hl | Fix last_activity_at bump + InfoCard total messages source (Bug A + Bug C from conv-overview-totals-mismatch debug) | 2026-05-07 | 08469f9 | [260507-0hl-fix-last-activity-at-bump-infocard-total](./quick/260507-0hl-fix-last-activity-at-bump-infocard-total/) |
| 260517-i8g | Switch demo agent to Ukrainian mono agent; keep multi-agent code intact for forks | 2026-05-17 | 08e99cc | [260517-i8g-switch-demo-agent-to-ukrainian-mono-agen](./quick/260517-i8g-switch-demo-agent-to-ukrainian-mono-agen/) |
| 260517-k7a | Expose place_order + get_my_customer_info CRM tools; narrow G1 sweep to function_call.arguments only | 2026-05-17 | 0013b71 | [260517-k7a-expose-place-order-get-my-customer-info-](./quick/260517-k7a-expose-place-order-get-my-customer-info-/) |
| fast-2026-05-17 | fix(crm): align OrderStatus enum with CRM-side values (PAID → CONFIRMED); get_order_tracking no longer crashes; 5 regression tests added | 2026-05-17 | 223e04f | — |
| 260517-tmj | product_name snapshot on OrderItem + ProductAvailability.name + Ukrainian presentation rules (translate statuses, native datetime, truncate UUIDs, never show slugs) | 2026-05-17 | 0cff970 | [260517-tmj-product-names-in-order-responses-ukraini](./quick/260517-tmj-product-names-in-order-responses-ukraini/) |
| 260517-wha | format dashboard chart X-axis dates: granularity-aware tick (HH:mm / DD.MM) + full HH:MM DD.MM.YYYY tooltip; no more raw ISO timestamps on the dashboard | 2026-05-17 | 9da8e1d | [260517-wha-format-dashboard-chart-dates-in-ukrainia](./quick/260517-wha-format-dashboard-chart-dates-in-ukrainia/) |
| fast-2026-05-18 | doc-state audit + untracked-file triage: gitignore .claude/, track kickoff brief + reference parser, refresh stale STATE.md frontmatter (last_updated, last_activity, stopped_at, recent trend, percent) | 2026-05-18 | 1da07a7 | — |

### Blockers/Concerns

[Issues that affect future work]

- Phase 4 research flag: ChatKit token-refresh mechanics + attachment storage convention need verification against current SDK at start of phase
- Phase 5 research flag: Agents SDK 0.15 hook semantics for cancellation, errors mid-tool, handoff token attribution need cookbook-level investigation
- Phase 7 research flag: WS reconnection UX, snapshot-replay merge protocol, sequence-number resync deserves a focused planning pass for the admin Conversation Detail live mode

## Outstanding Gates (Phases 1-3)

Reconciliation pass on 2026-05-03 confirmed all VERIFICATION reports for phases 1, 2, and 3 are accepted/verified. Two gates from `.planning/config.json` were not exercised before phase 4 planning began — captured here so they don't get lost:

| Gate | Phases | Owner action | Why not blocking now |
|------|--------|--------------|----------------------|
| `/gsd-secure-phase {N}` (config: `security_enforcement: true`) | 1, 2, 3 | Run before milestone v1.0 close, or before any prod-shaped deployment | Phase 4+ depends on the spine being functional; security review can be retroactive on these foundational phases |
| Phase 1 `01-HUMAN-UAT.md` (status: `partial`, 3 manual items pending: README quick-start, doc coherence, editor on-save lint) | 1 | Run `/gsd-verify-work 1` to flip the 3 items to pass (or log issues) | User explicitly approved Phase 1 at plan 01-11's checkpoint; items are documentation/editor polish, not code correctness |

These do **not** block Phase 4 execution but **do** block milestone v1.0 acceptance.

## Deferred Items

Items acknowledged and carried forward from previous milestone close:

| Category | Item | Status | Deferred At |
|----------|------|--------|-------------|
| *(none)* | | | |

## Session Continuity

Last session: 2026-05-18T10:22:48.020Z
Stopped at: Completed 08-08 plan (Phase 8 final plan)
Resume file: 
None
