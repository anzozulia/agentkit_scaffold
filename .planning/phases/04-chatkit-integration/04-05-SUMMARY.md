---
phase: 04-chatkit-integration
plan: 05
subsystem: chatkit-store

tags: [chatkit, store, pgchatkitstore, agentkit-context, dataclass, slots, upsert, on-conflict, discriminated-union, type-adapter, pitfall-1, pitfall-2, wave-2, d-06, d-19]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: Conversation model + chatkit_threads + chatkit_items models with the JSONB `data` column shape; SessionDep async-generator at app/db.py committing on success / rollback on exception; Base + SINGLE_TENANT_ORG_ID + ADR 0001 column shape; container-as-canonical-execution gate
  - phase: 04-chatkit-integration
    provides: plan 04-03 UserSession dataclass at app/auth/user_session.py (sub-as-conversation_id-UUID); plan 04-04 ChatKitAttachment model + chatkit_attachments table + alembic migration fe8a89f34ed5 (FK to conversations.id); plan 04-01 Wave-0 stubs (no Wave-0 stub for this plan — plans 04-05/04-06/04-07 each lay down their own subsystem files)
provides:
  - app/chatkit/__init__.py — package marker documenting the four allowed Pitfall #2 wrappers
  - app/chatkit/context.py — AgentKitContext slots-dataclass (3 fields: request, db_session, user_session); the Pitfall #2 RequestContext role
  - app/chatkit/store.py — PgChatKitStore subclass of chatkit.store.Store[AgentKitContext]; the ONLY thread-state write path (Pitfall #1 + CHAT-02 + SC5)
  - 13 Store ABC method implementations (4 thread + 5 item + 3 attachment + 1 ID-gen override)
  - generate_thread_id returning str(context.user_session.conversation_id) — ARCHITECTURE §3.5 single-ID two-views landing point
  - 11 unit + 19 behavioral tests (30 new tests; 85/4 full-suite vs 55/4 pre-plan)
  - tests/conftest.py extended: chatkit_attachment in imports + chatkit_attachments in TRUNCATE list (lockstep with plan 04-04's table addition for tests that need round-trip behaviour)
affects: [04-06, 04-07, 04-08]

# Tech tracking
tech-stack:
  added: []  # No new libraries — chatkit-python + sqlalchemy + pydantic already pinned
  patterns:
    - "Discriminated-union deserialization via pydantic.TypeAdapter cached at module import time. ChatKit's `ThreadItem` and `Attachment` types are `typing.Annotated[Union[...], Discriminator]` tag-unions (not concrete BaseModel classes), so `.model_validate(...)` does not exist on the union itself; TypeAdapter is the standard pydantic v2 idiom and we cache it once to amortize construction cost across all load_item / load_thread_items calls"
    - "UPSERT via sqlalchemy.dialects.postgresql.insert(...).on_conflict_do_update(index_elements=['id'], set_={...}) for save_thread + save_item — first ChatKit-side use of Postgres native UPSERT (Phase 3 admin code uses bulk_save_objects + Session.merge for similar shapes); the dialect-specific import is unavoidable because the Core insert() doesn't expose ON CONFLICT"
    - "Store layer is stateless — no __init__ taking sessionmaker, no instance state. One global PgChatKitStore() lives on app.state.chatkit_server.store (plan 04-07 wires this). Session arrives per-call via context.db_session. This pattern is the load-bearing decision that makes the Store thread-safe across concurrent FastAPI requests under single-worker uvicorn (single-worker is fine; the design is also valid under multi-worker)"
    - "Cross-suite conftest lockstep: when a plan adds a model that tests need to round-trip via the real Postgres test DB, the same plan must update tests/conftest.py's import block + TRUNCATE list. Plan 04-04 established this pattern for test_migration_schema.py; plan 04-05 extends it to conftest.py for chatkit_attachments"

key-files:
  created:
    - services/backend/app/chatkit/__init__.py (20 lines: package marker docstring + `from __future__ import annotations`)
    - services/backend/app/chatkit/context.py (54 lines: AgentKitContext slots-dataclass + 3 fields; module docstring documents the Phase 5 extension path with bus + crm)
    - services/backend/app/chatkit/store.py (~280 lines: PgChatKitStore + 13 method bodies + 1 module-level TypeAdapter constant)
    - services/backend/tests/test_chatkit_context.py (171 lines: 11 tests pinning dataclass shape, slots/no-frozen, type annotations, no-business-logic-methods, anti-pattern grep, importability)
    - services/backend/tests/test_chatkit_store.py (~445 lines: 9 static contract tests + 10 behavioral tests via real Postgres `session` fixture)
    - .planning/phases/04-chatkit-integration/deferred-items.md (created; logs DEF-04-01 — pre-existing E501 in test_attachment_validation.py Wave-0 stub, routed to plan 04-06)
  modified:
    - services/backend/tests/conftest.py (+2 net lines: chatkit_attachment added to imports tuple alphabetically; chatkit_attachments added to TRUNCATE list as the leading entry per FK-reverse rule; docstring + comment updated from "7 tables" to "8 tables")

key-decisions:
  - "Used pydantic.TypeAdapter cached at module import time (`_THREAD_ITEM_ADAPTER = TypeAdapter(ThreadItem)`) instead of constructing it inside each load_item / load_thread_items call. Rationale: TypeAdapter construction is non-trivial (it walks the discriminator schema and builds a validator); doing it once amortizes the cost. The variable lives at module level, not as a class attribute, so PgChatKitStore stays stateless. Same pattern is used for the Attachment union in load_attachment, but inlined as `FileAttachment(...)` constructor since we always reconstruct from typed columns rather than from a JSONB blob."
  - "load_attachment reconstructs as `FileAttachment` (not the abstract `Attachment` union and not `ImageAttachment`) for the Phase 4 demo. Rationale: the chatkit_attachments table carries typed columns (filename, sniffed_mime, claimed_mime, size_bytes), NOT a JSONB blob — there's no serialized type discriminator to round-trip. FileAttachment is the safe default because the Phase 4 demo serves attachments via download URL (no inline preview); ImageAttachment requires `preview_url` which the Phase 4 endpoint does not yet emit. Plan 04-06 (AttachmentStoreImpl) MAY upgrade to branch on sniffed_mime when the per-conversation auth check + preview-URL minting lands."
  - "Updated services/backend/tests/conftest.py in this plan rather than deferring. Rule 3 blocking: tests/test_chatkit_store.py needs to round-trip rows through the real Postgres test DB via the `session` fixture, but the conftest's `from app.persistence.models import (...)` block (which Base.metadata.create_all walks) didn't include chatkit_attachment, so the chatkit_attachments table wouldn't exist in the test DB. AND the TRUNCATE list (which keeps tests isolated) didn't include the table either, so post-truncate row counts would lag. Both fixes are surgical (add chatkit_attachment to imports tuple alphabetically; prepend chatkit_attachments to the TRUNCATE list per FK-reverse rule); same lockstep pattern plan 04-04 established for test_migration_schema.py."
  - "Generate_thread_id returns `str(context.user_session.conversation_id)` directly — single-ID two-views per ARCHITECTURE §3.5. ChatKit's default `generate_thread_id` would mint a random `thread_<uuid>` string and break the JOIN with the conversations table (and therefore break per-conversation auth in plan 04-08's chatkit_protected_router). The override is the load-bearing line that makes Conversation.id == ChatKit thread_id (str-form). The chatkit_threads.id column is `String(255)` per Phase 3 (deliberately, because ChatKit IDs are externally-issued strings); UUID-stringification fits comfortably in 36 chars."
  - "save_attachment is UPDATE-only (`name` rename), with NotFoundError on missing row, instead of being an UPSERT. Rationale: AttachmentStoreImpl in plan 04-06 owns the initial INSERT inside write_file (with all 8 typed columns including sniffed_mime / claimed_mime / size_bytes that come from the upload pipeline). PgChatKitStore.save_attachment is invoked by ChatKit-internal code paths that may rename the file but cannot re-validate the MIME or size. The `raise NotFoundError if instance is None` branch surfaces the contract violation if save_attachment is somehow called before write_file; both methods funnel through the same chatkit_attachments table so this is the right defensive posture. The plan's must_haves explicitly call out this division of responsibility."

patterns-established:
  - "Discriminated-union round-trip via TypeAdapter cached at module import time — reusable for any future Store/persistence layer that round-trips ChatKit's union types (Phase 6 admin observability may need a similar pattern for serialized turn/tool-call payloads)"
  - "Test-side conftest extension as a Rule 3 lockstep when adding a model that tests need to round-trip — established in plan 04-05 for chatkit_attachments; the next plan that adds a model used in behavioral tests should follow the same shape (add to imports tuple, prepend to TRUNCATE list per FK-reverse, update '8 tables' / 'N tables' docstring + comments)"
  - "PgChatKitStore stateless design — instance lives on app.state.chatkit_server.store; session via context.db_session per call. Phase 5 keeps this design; the AgentKitContext dataclass extension only adds bus + crm fields (no Store-side changes needed)"

requirements-completed: [CHAT-02]

# Metrics
duration: 8min
completed: 2026-05-03
---

# Phase 4 Plan 05: PgChatKitStore + AgentKitContext Foundation (CHAT-02 / D-06 / Pitfall #1) Summary

**Built the two foundational ChatKit subsystem files: `app/chatkit/context.py` (AgentKitContext slots-dataclass — Pitfall #2 RequestContext role) and `app/chatkit/store.py` (PgChatKitStore subclass with all 13 Store ABC methods + 1 ID-gen override). `generate_thread_id` returns `str(context.user_session.conversation_id)` — the load-bearing line that makes Conversation.id == ChatKit thread_id (ARCHITECTURE §3.5 single-ID two-views). 30 new tests pinning the contract; 85/4 full-suite vs 55/4 pre-plan. CHAT-02 marked complete in REQUIREMENTS.md.**

## Performance

- **Duration:** ~8 min
- **Started:** 2026-05-03T20:08:43Z
- **Completed:** 2026-05-03T20:16:22Z
- **Tasks:** 2 of 2
- **Files modified:** 6 (5 created in services/backend/, 1 modified — conftest.py; plus deferred-items.md created)

## Accomplishments

- New `services/backend/app/chatkit/__init__.py` (20 lines) — package marker. Module docstring lists the four allowed Pitfall #2 wrappers (server, store, attachments, context) and reaffirms "NOTHING ELSE in this package" so future plans can't drift the discipline.
- New `services/backend/app/chatkit/context.py` (54 lines) — `AgentKitContext` slots-dataclass with 3 fields: `request: Request`, `db_session: AsyncSession`, `user_session: UserSession`. Per RESEARCH §4.2 + PATTERNS L397-422. Module docstring documents the Phase 5 extension path (will gain `bus: ConversationBus` + `crm: CrmClient` fields). Critically: `slots=True` (memory efficiency) but NOT `frozen=True` (Phase 5 needs to extend the schema).
- New `services/backend/app/chatkit/store.py` (~280 lines) — `PgChatKitStore(Store[AgentKitContext])` with all 13 abstract methods + 1 ID-gen override:
  - **4 thread methods**: `load_thread`, `save_thread` (UPSERT), `delete_thread` (cascade-removes items in same txn), `load_threads` (paginated SELECT with cursor)
  - **5 item methods**: `load_thread_items` (paginated, `limit=20 order=desc` matches sample), `add_thread_item` (SC5-LOAD-BEARING insert), `save_item` (UPSERT), `load_item`, `delete_thread_item`
  - **3 attachment methods**: `save_attachment` (UPDATE-only — INSERT lives in plan 04-06's write_file), `load_attachment` (reconstructs as FileAttachment from typed columns), `delete_attachment`
  - **1 ID-gen override**: `generate_thread_id` returns `str(context.user_session.conversation_id)` (ARCHITECTURE §3.5)
- 4 `raise NotFoundError(...)` (load_thread + load_item + load_attachment + save_attachment-when-missing); 2 `on_conflict_do_update(...)` (save_thread + save_item); 0 `.commit()` / `.rollback()` calls (SessionDep async-generator owns the txn lifecycle).
- `_THREAD_ITEM_ADAPTER: TypeAdapter[ThreadItem]` cached at module import time — load_item + load_thread_items both use it for discriminated-union deserialization. ThreadMetadata (concrete BaseModel) uses `.model_validate` directly.
- New `services/backend/tests/test_chatkit_context.py` (171 lines, 11 tests) — pin dataclass shape: 3 fields, slots-not-frozen, exact type annotations, no business-logic methods, anti-pattern grep over `app/chatkit/`, module importability, docstring mentions Phase 5.
- New `services/backend/tests/test_chatkit_store.py` (~445 lines, 19 tests) — 9 static contract tests (subclass-of-Store, 13-method presence, stateless instantiable, generate_thread_id formula, no commit/rollback, no anti-patterns, UPSERT pattern present, NotFoundError import, async-method count >=12) + 10 behavioral tests via real Postgres `session` fixture (round-trips, UPSERT semantics, NotFoundError on missing, delete_thread cascade).
- `services/backend/tests/conftest.py` extended in lockstep: `chatkit_attachment` added to the imports tuple alphabetically (so Base.metadata.create_all picks up the table); `chatkit_attachments` prepended to the TRUNCATE list per FK-reverse rule. Docstring + comment updated from "7 tables" to "8 tables".
- Full backend test suite: **85 passed, 4 skipped** (was 55/4 pre-plan; +30 tests, no regressions).
- `make lint-backend` (subset on plan 04-05 files): all checks passed. `mypy --strict app/` clean across 34 source files. `ruff check app/chatkit/ tests/test_chatkit_*.py tests/conftest.py` clean.

## Task Commits

Each task was committed atomically (TDD RED + GREEN per task):

1. **Task 1 (RED): pin AgentKitContext shape** — `3b6443a` (test)
2. **Task 1 (GREEN): add AgentKitContext dataclass + chatkit package marker** — `667a919` (feat)
3. **Task 2 (RED): pin PgChatKitStore contract + behavior; extend conftest TRUNCATE** — `e52e800` (test)
4. **Task 2 (GREEN): add PgChatKitStore with all 13 Store ABC methods** — `3b7d5a8` (feat)

(Plan-metadata commit will be added in the final-commit step covering this SUMMARY.md, STATE.md, ROADMAP.md, REQUIREMENTS.md, deferred-items.md.)

## Files Created/Modified

- `services/backend/app/chatkit/__init__.py` — NEW. 20 lines. Package marker. Module docstring lists the four allowed Pitfall #2 wrappers and forbids the rest.
- `services/backend/app/chatkit/context.py` — NEW. 54 lines. `AgentKitContext` slots-dataclass with 3 fields. Module docstring documents the Phase 5 extension path (bus + crm) and the Pitfall #2 anti-patterns to avoid.
- `services/backend/app/chatkit/store.py` — NEW. ~280 lines. `PgChatKitStore(Store[AgentKitContext])` with all 13 method bodies. `_THREAD_ITEM_ADAPTER` constant cached at module import time for discriminated-union deserialization. UPSERT pattern (postgresql.insert + on_conflict_do_update) on save_thread + save_item. NotFoundError raised in 4 places (3 missing-row paths + save_attachment defensive branch). 0 commit/rollback calls.
- `services/backend/tests/test_chatkit_context.py` — NEW. 171 lines. 11 tests covering dataclass shape, slots/no-frozen, type annotations (with `eval_str=True` to resolve PEP-563 string-form annotations), no business-logic methods, anti-pattern grep over the chatkit/ package, module importability, docstring Phase-5 mention.
- `services/backend/tests/test_chatkit_store.py` — NEW. ~445 lines. 9 static contract tests + 10 behavioral tests via real Postgres `session` fixture. Helpers: `_build_thread_metadata` (constructs `ThreadMetadata`), `_build_user_message_item` (constructs `UserMessageItem` with `InferenceOptions()` since the field is required), `_seed_conversation` (inserts a conversations row to satisfy chatkit_attachments FK), `_seed_attachment_row` (mimics what plan 04-06's write_file does), `_build_context` (builds an AgentKitContext for store calls).
- `services/backend/tests/conftest.py` — MODIFIED. +2 net lines. `chatkit_attachment` added to the model imports tuple alphabetically (between `agent_config` and `chatkit_item`); `chatkit_attachments` prepended to the TRUNCATE list (FK-reverse: child rows must be wiped before parent `conversations` rows). Docstring updated from "7 tables" to "8 tables"; comment about FK reverse rule extended to call out chatkit_attachments → conversations specifically.
- `.planning/phases/04-chatkit-integration/deferred-items.md` — NEW. Logs DEF-04-01: pre-existing Ruff E501 violations on lines 10 + 12 of `tests/test_attachment_validation.py` (a Wave-0 stub from plan 04-01). Out of scope per SCOPE BOUNDARY rule; routed to plan 04-06 which rewrites the stub.

## Decisions Made

- **Used pydantic `TypeAdapter` cached at module import time for `ThreadItem` deserialization.** ChatKit's `chatkit.types.ThreadItem` and `chatkit.types.Attachment` are `typing.Annotated[Union[...], Discriminator]` tag-unions, NOT concrete BaseModel classes. The plan's RESEARCH §4.2 sketch used `ThreadItem.model_validate(instance.data)` — but `.model_validate` doesn't exist on the union itself (it's not a class). The pydantic v2 idiom for tag-unions is `TypeAdapter(ThreadItem).validate_python(instance.data)`. Caching the TypeAdapter at module level (one-time construction cost) means each Store call pays only the validate-Python cost. This is documented as a Plan Adjustment Note in the store.py module docstring so the next maintainer knows why the import-time constant exists.

- **load_attachment reconstructs as `FileAttachment` (the union's default subtype), not as a discriminated round-trip.** Unlike threads/items where the JSONB `data` blob carries the type discriminator and TypeAdapter can dispatch, the chatkit_attachments table carries typed columns (filename / sniffed_mime / claimed_mime / size_bytes) and no `data` JSONB blob — there's nothing to dispatch on. FileAttachment is the safe Phase-4 default because the demo serves attachments via download URL, not inline preview (which would require ImageAttachment.preview_url). Plan 04-06 may upgrade this to branch on `instance.sniffed_mime.startswith("image/")` once the preview-URL emission path lands; left as a Phase-5 / 04-06 concern.

- **Updated services/backend/tests/conftest.py in this plan, not deferred.** Same Rule 3 lockstep pattern plan 04-04 used for test_migration_schema.py: when adding a new model that tests need to round-trip via the real Postgres test DB, the same plan must update conftest's imports tuple (so Base.metadata.create_all sees the table) AND the TRUNCATE list (so post-test isolation holds). Plan 04-04 added the `chatkit_attachments` table + migration but didn't need conftest updates because no plan-04-04 tests touched the table directly. Plan 04-05's behavioral tests round-trip rows via `_seed_attachment_row` + `store.load_attachment` — both paths need the conftest extension to land in this same plan.

- **save_attachment is UPDATE-only with NotFoundError on missing row, not an UPSERT.** PgChatKitStore.save_attachment is invoked by ChatKit-internal code paths that may rename a file but cannot re-validate MIME or size. AttachmentStoreImpl (plan 04-06) owns the initial INSERT inside write_file with all 8 typed columns including sniffed_mime / claimed_mime / size_bytes from the upload pipeline. The `raise NotFoundError if row missing` branch surfaces the contract violation if save_attachment is somehow called before write_file. Plan must_haves explicitly endorses this division of responsibility ("UPDATE-only — AttachmentStoreImpl does the initial INSERT").

- **Test-side annotations use `inspect.get_annotations(cls, eval_str=True)`.** The implementation file uses `from __future__ import annotations` (PEP 563), so `AgentKitContext.__annotations__` is a dict of string forms, not evaluated types. `eval_str=True` resolves the strings against the module's globals, returning the actual `Request` / `AsyncSession` / `UserSession` types. Without this flag, the test would compare `'Request'` (string) `is Request` (class) and always fail. Caught + fixed during the GREEN-validation pass; documented in the Task 1 GREEN commit message.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Bug] Author bug in test_chatkit_context.py: missing `eval_str=True` on `inspect.get_annotations`**
- **Found during:** Task 1 GREEN validation (running `pytest tests/test_chatkit_context.py` after writing context.py)
- **Issue:** The test `test_agentkit_context_field_types_match_research` asserted `annotations["request"] is Request` etc., but the dataclass file uses `from __future__ import annotations` (PEP 563), so `__annotations__` is a dict of string forms. The assertion compared `'Request'` (string) to `<class 'starlette.requests.Request'>` and failed.
- **Fix:** Pass `eval_str=True` to `inspect.get_annotations` so it resolves the string-form annotations against the module's globals before returning. Added a comment explaining the PEP-563 dependency.
- **Files modified:** `services/backend/tests/test_chatkit_context.py`
- **Verification:** 11/11 tests pass after fix.
- **Committed in:** `667a919` (Task 1 GREEN commit; bundled because it was the same TDD GREEN cycle and the test was authored as part of this plan).

**2. [Rule 1 — Bug] Plan-spec sketch used `ThreadItem.model_validate(...)` which doesn't exist on the discriminated union**
- **Found during:** Pre-implementation Step 0 introspection (verifying chatkit-python types via `docker compose exec backend uv run python -c '...'`)
- **Issue:** The plan's RESEARCH §4.2 sketch (and the `<action>` block draft) showed `ThreadItem.model_validate(instance.data)`. But `chatkit.types.ThreadItem` resolves to `typing.Annotated[UserMessageItem | AssistantMessageItem | ... , Discriminator('type')]` — a tag-union, not a concrete BaseModel class. `.model_validate` doesn't exist on the union itself.
- **Fix:** Used pydantic v2's standard idiom for tag-unions: `TypeAdapter(ThreadItem).validate_python(instance.data)`. Cached the `TypeAdapter` at module import time (`_THREAD_ITEM_ADAPTER` constant) so each Store call pays only the validate-Python cost rather than the TypeAdapter construction cost.
- **Files modified:** `services/backend/app/chatkit/store.py`
- **Verification:** All 19 store tests pass; the round-trip test `test_add_thread_item_then_load_item_round_trip` confirms `_THREAD_ITEM_ADAPTER.validate_python(stored_blob)` returns a `UserMessageItem` instance with the right id/thread_id.
- **Note:** The plan's `<action>` block already anticipated this: *"Note: the `Attachment` constructor is sketched as `Attachment(id, name, mime_type)` — if chatkit-python 1.6.3's exact constructor differs, adjust the constructor call but keep the LOGIC identical."* This is the same forward-compat allowance applied to ThreadItem; documented in the store.py module docstring "ChatKit type notes" block.
- **Committed in:** `3b7d5a8` (Task 2 GREEN commit).

**3. [Rule 3 — Blocking] Extended `tests/conftest.py` to register chatkit_attachments**
- **Found during:** Task 2 RED authoring (writing `_seed_attachment_row` helper; realized it would fail because the chatkit_attachments table wouldn't exist in the test DB)
- **Issue:** `tests/conftest.py` had two seven-table footprints: (a) `from app.persistence.models import (...)` block that Base.metadata.create_all walks — needed `chatkit_attachment` added so the table is created in the test DB; (b) the `_truncate_all` SQL that wipes test state between tests — needed `chatkit_attachments` added in FK-reverse position (before `conversations`). Plan 04-04 added the model + migration but didn't update conftest (no test in 04-04 used the table); plan 04-05 is the first plan whose tests round-trip rows through the table.
- **Fix:** Added `chatkit_attachment` to the imports tuple alphabetically (between `agent_config` and `chatkit_item`); prepended `chatkit_attachments` to the TRUNCATE list (per FK-reverse rule). Updated docstring + comment from "7 tables" / "7 backend tables" to "8 tables" / "8 backend tables"; extended the FK-reverse-rule comment to call out chatkit_attachments → conversations specifically.
- **Files modified:** `services/backend/tests/conftest.py`
- **Verification:** Full backend test suite (85 passed, 4 skipped) confirms no regression; the new behavioral tests (`test_load_attachment_returns_attachment_when_present`, `test_load_attachment_raises_notfound_when_missing`, `test_delete_attachment_removes_row`) all pass against the real Postgres test DB.
- **Committed in:** `e52e800` (Task 2 RED commit; bundled because the conftest changes were authored alongside the RED tests that depend on them).

---

**Total deviations:** 3 auto-fixed (1 Rule-1 author bug, 1 Rule-1 plan-spec sketch correction, 1 Rule-3 blocking conftest lockstep)
**Impact on plan:** All three fixes are correctness-first inside the plan's intended scope. Fix #1 is a test-author bug introduced in this same plan. Fix #2 is a plan-spec sketch correction that the plan's `<action>` block already anticipated for the Attachment case (we extend the same forward-compat allowance to ThreadItem). Fix #3 is a cross-suite lockstep matching the plan 04-04 → test_migration_schema.py precedent. The plan's substantive contracts — 13 Store methods + UPSERT pattern + NotFoundError on missing + 0 commit/rollback + slots-not-frozen dataclass — are met exactly.

## Issues Encountered

- **Pre-existing Ruff E501 in `tests/test_attachment_validation.py`** — two long-comment lines (104 + 101 cols) that exceed the 100-col line-length limit. Authored by plan 04-01 as a Wave-0 stub. Out of scope per SCOPE BOUNDARY rule; logged to `.planning/phases/04-chatkit-integration/deferred-items.md` as DEF-04-01 and routed to plan 04-06 (which rewrites the stub with real test bodies).
- **`make lint-backend` still fails on `.ruff_cache` permission** — pre-existing infra issue documented in plans 04-02 + 04-03 SUMMARYs (docker bind-mount UID mismatch). Worked around with `ruff check --no-cache` (and `mypy --no-incremental --cache-dir=/tmp/mypy_cache` for type-checking). Phase 8 DEPL-04 territory.
- **`InsecureKeyLengthWarning` from PyJWT during tests** — pre-existing (plan 04-03 documented). The dev placeholder `user-session-secret-change-me` is 29 bytes; PyJWT 2.x warns when the HMAC key is < 32 bytes. Not a correctness issue — production gate refuses to boot with the dev placeholder. Phase 4 plan 04-09 (env finalization) or Phase 8 (deployment hardening) is the right place to either bump the dev placeholder length or pytest-filter the warning.

## User Setup Required

None — pure code addition with no env-var or external-service config. The `chatkit_attachments` table was migrated in by plan 04-04; no schema changes in this plan.

## Next Phase Readiness

- **Wave 2 sibling plan 04-06 (AttachmentStoreImpl) unblocked.**
  - Will subclass `chatkit.server.AttachmentStore` analogously to PgChatKitStore.
  - Will INSERT into `chatkit_attachments` with all 8 typed columns from the filetype.py sniff pipeline (write_file).
  - Will call `self.store.save_attachment` / `self.store.load_attachment` if it needs cross-Store coordination — both methods are now stable.
  - Will rewrite `tests/test_attachment_validation.py` (the Wave-0 stub) — closing DEF-04-01 in the same plan.

- **Wave 2 sibling plan 04-07 (AgentKitServer) unblocked.**
  - Will subclass `chatkit.server.ChatKitServer[AgentKitContext]`.
  - `super().__init__(store=PgChatKitStore(), attachment_store=AttachmentStoreImpl())` — both classes now exist (AttachmentStoreImpl after 04-06).
  - `respond()` will instantiate `chatkit.agents.AgentContext` from inside the method body (NOT subclass it; AgentContext is the SDK type) and run the echo agent through `chatkit.agents.stream_agent_response`.
  - Plan 04-07's mount of the global instance: `app.state.chatkit_server = AgentKitServer()` in lifespan; the single `PgChatKitStore()` lives at `app.state.chatkit_server.store`.

- **Wave 3 plan 04-08 (API routers) consumes `AgentKitContext`.**
  - The chatkit_protected_router endpoint constructs `AgentKitContext(request=request, db_session=session, user_session=user_session)` and calls `await server.process(payload, context)`.
  - ChatKit threads the context into every PgChatKitStore method AND into respond().

- **Wave 3 plan 04-08 SC5 row-count smoke test will exercise PgChatKitStore.add_thread_item.**
  - Pre-POST: 0 rows in chatkit_threads + chatkit_items.
  - Post-POST (with monkeypatched Runner.run_streamed yielding stub events): 1 thread + ≥2 items.
  - The exactly-once guarantee comes from chatkit.agents.stream_agent_response calling `Store.add_thread_item` once per finalized ThreadItem; PgChatKitStore.add_thread_item INSERTs without ON CONFLICT, so a duplicate would surface as a PK violation.

- **CHAT-02 marked complete in REQUIREMENTS.md.** The "PgChatKitStore against Postgres as the only write path for ChatKit thread/item state" requirement is satisfied by this plan's PgChatKitStore + the no-other-writers Pitfall #1 enforcement (grep gate in store.py + plan 04-08's chatkit_protected_router being the only HTTP path that ends up calling Store.add_thread_item via chatkit.agents).

- **No Phase 3 / plans 04-01..04-04 regressions.** Full backend test suite: 85 passed, 4 skipped (was 55/4 pre-plan; +30 tests for plan 04-05; the 4 remaining skipped are the Wave-0 stubs from plan 04-01 — test_chatkit_session, test_attachment_validation, test_chatkit_endpoint_smoke, plus 1 pre-existing Phase 3 skip).

- **Phase 5 swap path preserved.** PgChatKitStore is unchanged in Phase 5; AgentKitContext gains `bus` + `crm` fields (slots=True allows this; frozen would have blocked it). Only respond() inside AgentKitServer (plan 04-07) changes between Phase 4 and Phase 5.

## Self-Check: PASSED

Verification of claimed commits and files:

- `services/backend/app/chatkit/__init__.py` — FOUND (20 lines; module docstring lists the 4 allowed wrappers)
- `services/backend/app/chatkit/context.py` — FOUND (54 lines; `@dataclass(slots=True)` + 3 fields; module docstring mentions Phase 5 extension)
- `services/backend/app/chatkit/store.py` — FOUND (~280 lines; `class PgChatKitStore(Store[AgentKitContext]):`; 13 method bodies; 4 NotFoundError raises; 2 on_conflict_do_update calls; 0 commit/rollback)
- `services/backend/tests/test_chatkit_context.py` — FOUND (171 lines; 11 tests; all green)
- `services/backend/tests/test_chatkit_store.py` — FOUND (~445 lines; 19 tests; all green)
- `services/backend/tests/conftest.py` — MODIFIED (chatkit_attachment in imports tuple; chatkit_attachments in TRUNCATE list; "8 tables" docstring)
- `.planning/phases/04-chatkit-integration/deferred-items.md` — FOUND (DEF-04-01 logged)
- Commit `3b6443a` (Task 1 RED) — FOUND in git log
- Commit `667a919` (Task 1 GREEN) — FOUND in git log
- Commit `e52e800` (Task 2 RED) — FOUND in git log
- Commit `3b7d5a8` (Task 2 GREEN) — FOUND in git log
- `docker compose exec -T backend uv run pytest --tb=no -q` post-plan — `85 passed, 4 skipped, 37 warnings`
- `docker compose exec -T backend uv run python -c "from app.chatkit.store import PgChatKitStore; PgChatKitStore()"` — constructs without error (validates "stateless instantiable" + "all abstract methods implemented")
- `docker compose exec -T backend uv run mypy --no-incremental app/` — `Success: no issues found in 34 source files`
- `ruff check --no-cache app/chatkit/ tests/test_chatkit_context.py tests/test_chatkit_store.py tests/conftest.py` — `All checks passed!`
- 13 method-presence assertion (from plan's automated verify) — all 13 expected method names present on PgChatKitStore

---
*Phase: 04-chatkit-integration*
*Completed: 2026-05-03*
