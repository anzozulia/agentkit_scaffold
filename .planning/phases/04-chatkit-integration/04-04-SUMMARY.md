---
phase: 04-chatkit-integration
plan: 04
subsystem: persistence

tags: [postgres, alembic, sqlalchemy, persistence, attachments, d-06, wave-1, migration, fk-constraint, big-integer]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth
    provides: Phase 3 initial migration b7630a67cf01 (chain anchor); Pitfall #9 mitigations 1-4 already in env.py from plan 03-04; Base + SINGLE_TENANT_ORG_ID + ADR 0001 column shape; conversations.id (uuid.UUID PK) as FK target
  - phase: 04-chatkit-integration
    provides: plan 04-01 Wave-0 harness (no Wave-0 stub for this plan — model+migration is pure backend with no test stubs to fill)
provides:
  - ChatKitAttachment ORM model — 8 columns matching D-06 schema lock
  - alembic migration fe8a89f34ed5 — Phase 4's first migration, chained off b7630a67cf01
  - 3 indexes (org_id single, conversation_id single, composite org_id+id)
  - 1 FK to conversations.id (enforces D-17 per-conversation auth invariant at the DB layer)
  - test_migration_schema.py updated to pin 8-table count (was 7)
affects: [04-05, 04-06, 04-08]

# Tech tracking
tech-stack:
  added: []  # No new libraries — pure Postgres schema addition using SQLAlchemy 2.0 + Alembic already pinned
  patterns:
    - "First Phase-4 alembic migration — confirms the Phase-3 4-mitigation env.py keeps working when Phase-4 inserts a model into the imports block"
    - "Cross-suite test lockstep: Phase 3's test_migration_schema.py table-count assertion is updated in the same plan that adds the 8th table (mirrors plan 04-02's approach for test_settings.py + new gated keys)"
    - "Alembic-versions bind-mount gap: docker-compose.override.yml maps app/ + tests/ + pyproject.toml + uv.lock but NOT alembic/, so newly-generated migrations inside the backend container must be copied to the host via `docker compose cp` before commit"

key-files:
  created:
    - services/backend/app/persistence/models/chatkit_attachment.py (64 lines: 1 dataclass + 1 composite index; full docstring explaining 8-column rationale)
    - services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py (51 lines: auto-generated; down_revision = 'b7630a67cf01')
  modified:
    - services/backend/app/persistence/models/__init__.py (+2 lines: chatkit_attachment inserted alphabetically into imports + __all__)
    - services/backend/alembic/env.py (+1 line: chatkit_attachment inserted alphabetically into the L29-37 imports block)
    - services/backend/tests/test_migration_schema.py (~11 lines net: table count 7→8; added "chatkit_attachments" to expected list; updated docstrings + test name; comment about 8-model side-effect)

key-decisions:
  - "Updated test_migration_schema.py to expect 8 tables rather than waiting for a separate plan. Rule 3 blocking: the plan's success criteria explicitly requires 'No regression on Phase 3's test_migration_schema.py'. The Phase-3 test had a hard-coded `assert len(table_names) == 7` and an explicit list of 7 expected names — adding the 8th model without updating the test would have flipped 1 Phase-3 test from green to red. Same surgical fix pattern plan 04-02 used to update test_settings.py for the new gated keys."
  - "Used `docker compose cp` to copy the autogen-produced migration from container `/app/alembic/versions/` to host `services/backend/alembic/versions/` because docker-compose.override.yml does not bind-mount alembic/ into the backend container. The Phase-3 initial migration was committed at the host level pre-Phase-4; future migrations need this copy step. Documented for future plan executors."
  - "Did NOT manually edit the auto-generated migration to fix Ruff E501 / I001 noise. Plan instructed: 'Do NOT manually edit the auto-generated migration except to remove leading/trailing whitespace.' Phase 3's initial migration also has 3 Ruff errors and was left untouched — same precedent. The migration's correctness gates (down_revision, columns, FK, indexes, downgrade body) all hit cleanly; lint cosmetics on alembic-autogen output is a Phase 8 docker-hardening / lint-config-broaden concern."
  - "Renamed the table-count test from `test_target_metadata_has_exactly_seven_tables` to `test_target_metadata_has_exactly_eight_tables`. Function rename rather than just changing the integer keeps the test's intent self-documenting and makes future N→N+1 lockstep updates one search-and-replace."

patterns-established:
  - "Alembic-versions bind-mount gap workaround: after `make migrate-backend-revision`, run `docker compose cp backend:/app/alembic/versions/<file> services/backend/alembic/versions/<file>` to expose the new file to the host repo. Until docker-compose.override.yml is amended (Phase 8 candidate), every plan that runs autogen needs this step."
  - "Cross-suite migration-schema lockstep: when adding a new model, the same plan that adds the model must also update tests/test_migration_schema.py's expected-table-list + count. Plan 04-04 documents this for plans 04-08, 05-XX, 06-XX (and beyond) which add their own models."

requirements-completed: []  # CHAT-05 (attachment validation requirement) is SATISFIED by plan 04-06 (AttachmentStoreImpl). This plan only provides the table for that plan to write into. The plan's frontmatter `requirements: [CHAT-05]` is forward-pointing — REQUIREMENTS.md will flip CHAT-05 only when 04-06 lands.

# Metrics
duration: 4min
completed: 2026-05-03
---

# Phase 4 Plan 04: chatkit_attachments Postgres Table + Alembic Migration (D-06) Summary

**Phase 4's first alembic migration lands — `chatkit_attachments` table (8 columns, 3 indexes, FK to `conversations.id`) chained off Phase 3's initial revision `b7630a67cf01`. ChatKitAttachment ORM model + re-export + alembic env.py update + auto-generated migration file all committed; Phase 3's `test_migration_schema.py` updated in lockstep from 7 to 8 expected tables. `make migrate-backend` runs cleanly + `\d chatkit_attachments` shows the right shape.**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-05-03T19:58:29Z
- **Completed:** 2026-05-03T20:02:12Z
- **Tasks:** 2 of 2
- **Files modified:** 5 (2 created, 3 modified)

## Accomplishments

- New `services/backend/app/persistence/models/chatkit_attachment.py` (64 lines) — `ChatKitAttachment(Base)` with the locked D-06 8-column schema: STRING PK `id` (matches ChatKit external `att_*` IDs), `org_id` (UUID + `default=SINGLE_TENANT_ORG_ID` per ADR 0001), `conversation_id` (UUID + FK to `conversations.id` + `index=True` for D-17 per-conversation auth lookup), `filename` (String(512)), `sniffed_mime` + `claimed_mime` (String(64) each — separate columns for forensic comparison + commercial-fork forward-compat), `size_bytes` (BigInteger — headroom for forks raising the 25 MB cap), `created_at` (DateTime tz-aware, default `datetime.now(UTC)`). Composite index `ix_chatkit_attachments_org_id_id` per ADR 0001.
- `app/persistence/models/__init__.py` and `alembic/env.py` both gain `chatkit_attachment` alphabetically (Pitfall #9 mitigation #1 stays intact). `Base.metadata.tables` now contains 8 entries.
- New `alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py` (51 lines, auto-generated). Reviewer checklist (RESEARCH §12.2) all hit:
  - `down_revision = 'b7630a67cf01'` ✓
  - `op.create_table('chatkit_attachments', ...)` with all 8 columns + `sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], )` ✓
  - `sa.Column('size_bytes', sa.BigInteger(), nullable=False)` ✓
  - 3 indexes: `ix_chatkit_attachments_conversation_id`, `ix_chatkit_attachments_org_id`, `ix_chatkit_attachments_org_id_id` ✓
  - `downgrade()` body drops indexes + table cleanly ✓
  - No spurious changes — Phase 3's 7 tables untouched ✓
- `make migrate-backend` ran cleanly: `Running upgrade b7630a67cf01 -> fe8a89f34ed5, add chatkit_attachments table`. Verified by `\d chatkit_attachments` (8 cols + 3 indexes + 1 FK) and by `alembic downgrade -1 → upgrade head` round-trip (table dropped + recreated cleanly).
- Phase 3's `test_migration_schema.py` updated in lockstep: `test_target_metadata_has_exactly_seven_tables` → `test_target_metadata_has_exactly_eight_tables`, expected list extended by `"chatkit_attachments"`. All 3 schema tests pass.
- Full backend test suite: **55 passed, 4 skipped** (same as post-04-03 baseline; no regressions; this plan adds no new tests but updates 1 existing Phase 3 test in lockstep).

## Task Commits

Each task was committed atomically (TDD RED + GREEN + Task-2 GREEN):

1. **Task 1 (RED): expect 8 tables incl. chatkit_attachments** — `b70a9c7` (test)
2. **Task 1 (GREEN): add ChatKitAttachment model + re-export + alembic env.py update** — `4ff7e80` (feat)
3. **Task 2: add chatkit_attachments alembic migration** — `61bfb05` (feat)

(Plan-metadata commit will be added in the final-commit step covering this SUMMARY.md, STATE.md, and ROADMAP.md.)

## Files Created/Modified

- `services/backend/app/persistence/models/chatkit_attachment.py` — NEW. 64 lines. Module docstring explains the 8-column rationale (STRING PK, FK design, sniffed/claimed dual columns, BigInteger headroom, no JSONB blob). `ChatKitAttachment(Base)` with `__tablename__ = "chatkit_attachments"`, 8 typed `mapped_column` declarations, `__table_args__` composite index. Passes `mypy --strict` clean and `ruff check --no-cache` clean.
- `services/backend/app/persistence/models/__init__.py` — `chatkit_attachment` inserted alphabetically into both the `from app.persistence.models import (...)` block AND the `__all__` list (between `agent_config` and `chatkit_item`). Net +2 lines.
- `services/backend/alembic/env.py` — `chatkit_attachment` inserted alphabetically into the L29-37 imports block (Pitfall #9 mitigation #1). Net +1 line. The other 3 mitigations (assert non-empty, NullPool, URL %-escape) byte-for-byte unchanged.
- `services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py` — NEW. 51 lines (auto-generated, untouched). Phase 4's first migration; chains off Phase 3's `b7630a67cf01`.
- `services/backend/tests/test_migration_schema.py` — table-count test renamed + expected list extended. Module docstring updated to reflect "8 tables" (was "7 tables"). The other 2 invariant tests (`test_each_table_has_org_id_column`, `test_each_table_has_composite_org_id_id_index`) iterate over `Base.metadata.tables` so they pass automatically once the new model is registered (no edits needed). Net ~11 changed lines (3 added + 8 modified).

## Decisions Made

- **Updated test_migration_schema.py in this plan, not deferred.** Rule 3 blocking: the plan's success criteria explicitly says "No regression on Phase 3's test_migration_schema.py" — but the Phase 3 test had `assert len(table_names) == 7` and a literal list of 7 expected names. Adding the 8th model without the test update would have failed the criteria. The fix is surgical (rename test, +1 entry in expected list, count 7→8) and matches the cross-suite lockstep pattern plan 04-02 established for test_settings.py.
- **Used `docker compose cp` to expose the autogenerated migration to the host.** Plan 04-04's RESEARCH §12 didn't anticipate that `docker-compose.override.yml` only bind-mounts `app/`, `tests/`, `pyproject.toml`, `uv.lock` — NOT `alembic/`. So `make migrate-backend-revision` writes the new file inside the container's `/app/alembic/versions/` but it doesn't appear on the host. `docker compose cp backend:/app/alembic/versions/fe8a89f34ed5_*.py services/backend/alembic/versions/` copies it out. Phase 3's initial migration `b7630a67cf01_*.py` is on the host because it was created on the host pre-bind-mount-discrepancy. Future migration plans will hit this; documented as a pattern + flagged for Phase 8 docker-hardening to add `./services/backend/alembic:/app/alembic` to the override.
- **Did NOT edit the auto-generated migration** despite Ruff E501 noise on the 3 long `op.create_index` lines and an I001 import-block warning. Plan instruction: "Do NOT manually edit the auto-generated migration except to remove leading/trailing whitespace." Phase 3's initial migration has the same Ruff noise and was also left as-is. The migration's *correctness* gates (down_revision, table+columns+FK+indexes shape, downgrade body) all hit; lint cosmetics on alembic-autogen output should be a config-level fix in Phase 8 (e.g. `[tool.ruff] extend-exclude = ["alembic/versions"]`).
- **Verified downgrade -1 + re-upgrade head round-trip works cleanly.** Plan listed downgrade in must-haves but verify automation only ran upgrade. Did the explicit round-trip to confirm: `alembic downgrade -1` reverted alembic_version to `b7630a67cf01` + dropped only `chatkit_attachments` (Phase 3's 7 tables preserved), then `alembic upgrade head` recreated cleanly.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking] Updated `services/backend/tests/test_migration_schema.py` to expect 8 tables**
- **Found during:** Task 1 GREEN verification (running the full backend test suite to confirm no regressions)
- **Issue:** Phase 3's `test_target_metadata_has_exactly_seven_tables` had a hard-coded `assert len(table_names) == 7` and a literal list of 7 expected table names. Adding the 8th model (`chatkit_attachments`) without updating this test would have failed the plan's success criterion: "No regression on Phase 3's test_migration_schema.py (the migration chain is intact)". Same class of bug plan 04-02 hit with test_settings.py: when an upstream invariant changes, the pinning test must be updated in the same plan or a regression sneaks in.
- **Fix:** Renamed `test_target_metadata_has_exactly_seven_tables` → `test_target_metadata_has_exactly_eight_tables`, updated `len(table_names) == 7` → `== 8`, added `"chatkit_attachments"` to the expected list, updated module docstring + comment from "7 tables" / "7 models" to "8 tables" / "8 models", and updated the violation-message string from "D-08 violation: expected 7" to "D-06/D-08 violation: expected 8". The other 2 invariant tests (`test_each_table_has_org_id_column`, `test_each_table_has_composite_org_id_id_index`) iterate `Base.metadata.tables` and pass automatically once the new model is registered — no changes needed there.
- **Files modified:** `services/backend/tests/test_migration_schema.py`
- **Verification:** `pytest tests/test_migration_schema.py -v` → 3 passed (3 tests including the renamed one). Full suite: 55 passed, 4 skipped (post-plan; no regressions vs. 55/4 baseline).
- **Committed in:** `b70a9c7` (Task 1 RED commit; bundled because it IS the RED gate — flipping the test to expect 8 tables intentionally fails until the model lands in the next commit)

**2. [Rule 3 — Blocking] Used `docker compose cp` to copy autogenerated migration from container to host**
- **Found during:** Task 2 (after `make migrate-backend-revision` succeeded but `ls services/backend/alembic/versions/` on the host showed only the Phase 3 file)
- **Issue:** `docker-compose.override.yml`'s backend service block bind-mounts `./services/backend/app:/app/app`, `./services/backend/tests:/app/tests`, `./services/backend/pyproject.toml:/app/pyproject.toml`, `./services/backend/uv.lock:/app/uv.lock` — but NOT `./services/backend/alembic`. So when alembic inside the container writes a new revision file to `/app/alembic/versions/fe8a89f34ed5_*.py`, it lives only inside the container's writable layer and never appears on the host repo for `git add`.
- **Fix:** `docker compose cp backend:/app/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py` copied the file out. The migration content is byte-identical to what alembic produced inside the container (verified by reading the resulting host file).
- **Files modified:** `services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py` (created on host)
- **Verification:** `test -f services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py` → present; all 7 grep gates from the plan's `<verify>` block hit; `\d chatkit_attachments` in psql shows the table after `make migrate-backend`.
- **Committed in:** `61bfb05` (Task 2 commit)
- **Forward impact:** Phase 4's remaining plans (04-05..04-11) don't add new migrations, but Phase 5+ will. Documented this gotcha in `patterns-established` so future plan executors know to add the `docker compose cp` step. Phase 8 docker-hardening should add `./services/backend/alembic:/app/alembic` to `docker-compose.override.yml` as a permanent fix.

---

**Total deviations:** 2 auto-fixed (both Rule-3 blocking)
**Impact on plan:** Both fixes are correctness-first inside the plan's intended scope. The test_migration_schema.py fix preserves Phase 3 invariant testing under Phase 4's schema growth — exactly the same pattern plan 04-02 used. The `docker compose cp` fix bridges a docker-bind-mount gap that the plan's RESEARCH §12 didn't cover; without it, the migration file would have been generated in the container and lost when the container restarted. The plan's intent — model + re-export + alembic env.py update + checked-in autogen migration with all D-06 invariants intact — is met exactly.

## Issues Encountered

- **`alembic/versions/` not bind-mounted into the backend container** — see Deviation #2. Worked around with `docker compose cp`; flagged for Phase 8 docker-hardening to amend `docker-compose.override.yml`.
- **Auto-generated migration tripped Ruff E501 + I001** — same as Phase 3's initial migration. Did not fix per plan instruction. Phase 8 candidate: add `[tool.ruff] extend-exclude = ["alembic/versions"]` (or the per-file equivalent) to suppress migration-file lint noise across the codebase.
- **`make lint-backend` still fails on `.ruff_cache` permission** — pre-existing infra issue documented in plans 04-02 + 04-03 SUMMARYs. Worked around with `--no-cache` flag. Phase 8 DEPL-04 territory.

## User Setup Required

None — pure backend schema addition with no env-var or external-service config. The migration applies on top of any DB that's already at Phase 3 head (`b7630a67cf01`).

## Next Phase Readiness

- **Wave 2 plans 04-05 + 04-06 unblocked.**
  - **04-05** (PgChatKitStore) imports `from app.persistence.models.chatkit_attachment import ChatKitAttachment` for `save_attachment` / `load_attachment` / `delete_attachment` Store methods.
  - **04-06** (AttachmentStoreImpl) imports the same model and INSERTs a row from inside `write_file` (D-07 sniff pipeline). Phase 4's `settings.max_attachment_bytes` (set in 04-02) gates the file size before insertion.
- **Wave 3 plan 04-08** doesn't touch `ChatKitAttachment` directly — it consumes `PgChatKitStore` + `AttachmentStoreImpl` which sit on top. The migration applies on Phase 4 startup so no plan-08-side migration step is needed.
- **No Phase 3 regressions.** Full backend test suite: 55 passed, 4 skipped (post-plan; same as post-04-03 baseline). All 3 `test_migration_schema.py` tests pass with the new 8-table count. The 4 remaining skipped tests are the Wave-0 stubs from plan 04-01 (test_chatkit_session, test_attachment_validation, test_chatkit_endpoint_smoke; the 4th is a pre-existing Phase 3 skip).
- **D-06 SCHEMA LOCKED.** No commercial fork or downstream Phase-4 plan needs to alter the chatkit_attachments column shape — every column has a documented rationale in the model docstring. If a fork raises the 25 MB cap, the BigInteger column already has headroom (no migration needed). If a fork relaxes MIME validation to "log mismatches but accept", the dual `sniffed_mime` + `claimed_mime` columns already store the divergence (no migration needed).
- **Wave 1 complete.** Plans 04-01 (Wave 0 harness), 04-02 (Settings extension / CHAT-06), 04-03 (user-session cookie / CHAT-04), and now 04-04 (chatkit_attachments model + migration / D-06) all committed. Phase 4 is now ready for Wave 2 (plans 04-05 + 04-06 + 04-07).

## Self-Check: PASSED

Verification of claimed commits and files:

- `services/backend/app/persistence/models/chatkit_attachment.py` — FOUND (64 lines; passes mypy --strict and ruff --no-cache clean; ChatKitAttachment registers in Base.metadata.tables['chatkit_attachments'] with all 8 expected columns)
- `services/backend/app/persistence/models/__init__.py` — FOUND (modified; `chatkit_attachment,` present alphabetically in both imports tuple and __all__ list)
- `services/backend/alembic/env.py` — FOUND (modified; `chatkit_attachment,` present alphabetically in L29-37 imports block; other 3 mitigations untouched)
- `services/backend/alembic/versions/fe8a89f34ed5_add_chatkit_attachments_table.py` — FOUND (51 lines; down_revision='b7630a67cf01'; all 7 plan grep gates hit)
- `services/backend/tests/test_migration_schema.py` — FOUND (modified; renamed table-count test; expected list has 8 entries incl. chatkit_attachments; all 3 tests pass)
- Commit `b70a9c7` (Task 1 RED: test) — FOUND in git log
- Commit `4ff7e80` (Task 1 GREEN: feat) — FOUND in git log
- Commit `61bfb05` (Task 2: feat) — FOUND in git log
- `\d chatkit_attachments` in psql — 8 columns + 3 indexes + 1 FK to conversations.id (matches D-06)
- `make migrate-backend` — `Running upgrade b7630a67cf01 -> fe8a89f34ed5, add chatkit_attachments table` (clean)
- `alembic downgrade -1 → upgrade head` round-trip — table drops + recreates cleanly; alembic_version round-trips correctly
- `make test-backend` post-plan — 55 passed, 4 skipped (no regressions vs. baseline)
- 5 PATTERNS.md grep gates on the model file — `__tablename__ = "chatkit_attachments"` (1), `ForeignKey("conversations.id")` (1), `BigInteger` (3 incl. import + annotations), `default=SINGLE_TENANT_ORG_ID` (1), `Index("ix_chatkit_attachments_org_id_id", "org_id", "id")` (1) — all hit

---
*Phase: 04-chatkit-integration*
*Completed: 2026-05-03*
