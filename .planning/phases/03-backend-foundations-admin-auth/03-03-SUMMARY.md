---
phase: 03-backend-foundations-admin-auth
plan: 03
subsystem: database
tags: [sqlalchemy, asyncpg, postgres, org-id, adr-0001, declarative-base, async-session, jsonb, persistence-models]

# Dependency graph
requires:
  - phase: 02-dummy-crm-service-seed
    provides: "services/crm/app/models/base.py + models/__init__.py + db.py canonical analogs (Phase 3 mirrors with inverted Pitfall #14 ownership)"
  - phase: 03-backend-foundations-admin-auth
    provides: "Plan 01 — sqlalchemy[asyncio] 2.0.49 + asyncpg 0.31 + email-validator runtime deps; mypy override block; .env.example BACKEND_DATABASE_URL active"
  - phase: 03-backend-foundations-admin-auth
    provides: "Plan 02 — services/backend/app/settings.py with backend_database_url field; eager Settings() instance importable from app.settings"
provides:
  - "services/backend/app/persistence/__init__.py — namespace marker"
  - "services/backend/app/persistence/base.py — Base(DeclarativeBase) + SINGLE_TENANT_ORG_ID sentinel (ADR 0001)"
  - "services/backend/app/persistence/models/__init__.py — re-exports all 7 modules so alembic env.py picks up Base.metadata (Pitfall #9 mitigation #1)"
  - "services/backend/app/persistence/models/admin_user.py — AdminUser model (UUID PK, email unique+indexed, password_hash, last_login_at, org_id)"
  - "services/backend/app/persistence/models/agent_config.py — AgentConfig model (UUID PK, key unique, model+instructions, FK admin_users)"
  - "services/backend/app/persistence/models/conversation.py — Conversation model (UUID PK = ChatKit thread_id, lifecycle timestamps)"
  - "services/backend/app/persistence/models/turn.py — Turn model (UUID PK + conversation FK + token counters all nullable)"
  - "services/backend/app/persistence/models/tool_call.py — ToolCall model (UUID PK + turn FK + JSONB args/result)"
  - "services/backend/app/persistence/models/chatkit_thread.py — ChatKitThread model (STRING(255) PK + JSONB data)"
  - "services/backend/app/persistence/models/chatkit_item.py — ChatKitItem model (STRING(255) PK + STRING FK + JSONB data)"
  - "services/backend/app/db.py — get_sessionmaker / get_session / SessionDep (verbatim CRM port per D-14)"
affects:
  - "03-04 (Alembic env.py) — reads Base.metadata via app.persistence.models import to autogenerate ALL 7 tables in one migration"
  - "03-05 (Auth endpoints) — query AdminUser by email; constant-time argon2 verify; SessionDep for the auth router"
  - "03-06 (Seed admin) — upsert AdminUser by ADMIN_EMAIL; populate password_hash from argon2 over ADMIN_PASSWORD"
  - "03-07 (Logging contextvars) — pre-stages conversation_id / turn_id slots that Phase 5 fills against Conversation.id and Turn.id"
  - "03-08 (Readiness) — uses get_sessionmaker/SessionDep + persistence layer for SELECT 1 probe"
  - "03-09 (Metrics) — db_pool gauge polls the engine bound by lifespan to app.state.sessionmaker"
  - "04 (ChatKit integration) — PgChatKitStore writes ChatKitThread/ChatKitItem rows; updates Conversation.last_activity_at"
  - "05 (Agents + RunHooks) — PersistRunHooks writes Turn + ToolCall rows; populates AgentConfig seed"
  - "06 (Admin REST + WS) — reads Conversation/Turn/ToolCall via SessionDep; AdminMeResponse omits password_hash (T-03-03-01 mitigation)"

# Tech tracking
tech-stack:
  added: []  # Plan 03 adds no new packages — sqlalchemy[asyncio] + asyncpg + JSONB came via Plan 01 (Wave 1)
  patterns:
    - "DeclarativeBase per service (Pitfall #14 architectural seam) — backend Base lives in app.persistence.base; CRM Base lives in app.models.base; the two never cross-import."
    - "ADR 0001 column shape: every persistence model has `org_id: Mapped[uuid.UUID]` with default=SINGLE_TENANT_ORG_ID, index=True, plus composite Index('ix_TABLE_org_id_id', 'org_id', 'id')."
    - "Phase 3 ships NO relationship() declarations — Phase 4/5 add when needed (D-08). FK columns are present; back-population is deferred."
    - "JSONB columns typed `Mapped[dict[str, Any]]` (mypy strict requires generic params) with `from typing import Any` import; payload validation is the writer's responsibility (Phase 4 PgChatKitStore + Phase 5 PersistRunHooks)."
    - "ChatKit tables use String(255) PKs (externally-issued IDs) per ARCHITECTURE 3.5; non-ChatKit tables use uuid.UUID PKs with default=uuid.uuid4."
    - "models/__init__.py re-exports all model modules with `# noqa: F401` so Python evaluates the imports → Base.metadata.tables populates → alembic autogenerate is non-empty (Pitfall #9 mitigation #1)."

key-files:
  created:
    - "services/backend/app/persistence/__init__.py (1 line — namespace marker)"
    - "services/backend/app/persistence/base.py (24 lines — Base + SINGLE_TENANT_ORG_ID)"
    - "services/backend/app/persistence/models/__init__.py (29 lines — re-exports + __all__)"
    - "services/backend/app/persistence/models/admin_user.py (35 lines)"
    - "services/backend/app/persistence/models/agent_config.py (35 lines)"
    - "services/backend/app/persistence/models/conversation.py (37 lines)"
    - "services/backend/app/persistence/models/turn.py (47 lines)"
    - "services/backend/app/persistence/models/tool_call.py (39 lines)"
    - "services/backend/app/persistence/models/chatkit_thread.py (37 lines)"
    - "services/backend/app/persistence/models/chatkit_item.py (37 lines)"
    - "services/backend/app/db.py (37 lines — verbatim CRM port per D-14)"
  modified: []

key-decisions:
  - "Used `Mapped[dict[str, Any]]` (with `from typing import Any`) instead of `Mapped[dict]` for the three JSONB columns (tool_calls.arguments_json/result_json, chatkit_threads.data, chatkit_items.data). The plan's `<action>` block prescribed bare `Mapped[dict]` and `Mapped[dict | None]` but mypy strict (configured in services/backend/pyproject.toml) rejects `dict` without type parameters with `[type-arg]` errors. Treated as Rule 1 auto-fix — strict mypy is a hard project constraint."
  - "Re-ordered imports in services/backend/app/persistence/models/__init__.py to put `from app.persistence.base import …` before `from app.persistence.models import …` (alphabetical). The plan's `<action>` listed them in the opposite order, which ruff I001 flags. The substantive intent (re-export every model module + the Base/sentinel) is preserved; this is a cosmetic ruff rearrangement, not a semantic change."
  - "Did NOT add `name` field to AdminUser (CRM Customer has it; admin doesn't need it per plan). The auth flow keys off `email` only (D-02)."
  - "Did NOT add ANY relationship() declaration anywhere in Phase 3, even where intuitive (e.g. Conversation→Turn, Turn→ToolCall, AgentConfig→AdminUser). Phase 4/5 add as needed per D-08; this prevents back-population import-order complexity from leaking into Phase 3 scope."

patterns-established:
  - "Inverted Pitfall #14 ownership comment in services/backend/app/persistence/base.py — module + class docstrings both say 'NEVER imported by services/crm/' (the CRM analog says 'NEVER imported by services/backend/'). Phase 10 will add tests/test_no_crm_import.py mirroring services/crm/tests/test_no_backend_import.py."
  - "JSONB import line: `from sqlalchemy.dialects.postgresql import JSONB` — used in tool_call.py + chatkit_thread.py + chatkit_item.py. Postgres-specific (not portable), which is fine because the entire backend persistence layer targets Postgres only (D-04 of Phase 1 + STACK.md)."
  - "Token counter columns on Turn (input/output/total/reasoning) are all `Mapped[int | None]` because user turns and stub assistant turns may not have token data. Phase 5 RunHooks fills them when available."

requirements-completed: [BEND-02, BEND-03]

# Metrics
duration: 6min
completed: 2026-05-03
---

# Phase 3 Plan 03: Persistence Models + Async Session Infrastructure Summary

**Backend ships a fresh DeclarativeBase + 7 SQLAlchemy 2.0 mapped models (admin_users, agent_configs, conversations, turns, tool_calls, chatkit_threads, chatkit_items) all carrying ADR 0001 org_id + composite Index — plus the verbatim-port async session machinery from CRM (get_sessionmaker / get_session / SessionDep) — so Plan 04's Alembic autogenerate produces ALL 7 tables in one migration.**

## Performance

- **Duration:** ~6 min
- **Started:** 2026-05-03T07:48:00Z (worktree spawn)
- **Completed:** 2026-05-03T07:54:00Z (SUMMARY committed below)
- **Tasks:** 2 / 2
- **Files created:** 11
- **Files modified:** 0

## Accomplishments

- `services/backend/app/persistence/base.py` ships the backend's own `Base(DeclarativeBase)` plus the ADR 0001 `SINGLE_TENANT_ORG_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")` constant — same value the CRM uses, but a separate `Base` per Pitfall #14. The class + module docstrings call out "NEVER imported by services/crm/" and reference the Plan 10 architectural-seam test that will prove it.
- `services/backend/app/db.py` is a verbatim port of `services/crm/app/db.py` per D-14 — `get_sessionmaker(request)` reads `request.app.state.sessionmaker`, `get_session()` is the async-iterator dep with commit-on-success / rollback-on-exception (Pitfall #8 mitigation), and `SessionDep = Annotated[AsyncSession, Depends(get_session)]` is the type alias every Phase 3+ router endpoint will use.
- All 7 BEND-03 models exist with the full D-08 column shape:
  - **admin_users** — UUID PK + email unique+indexed + password_hash + created_at + last_login_at + org_id (D-02 + D-09)
  - **agent_configs** — UUID PK + key unique + display_name + model + instructions + updated_at + updated_by_admin_id FK + org_id (Phase 3 ships table EMPTY; Phase 5 seeds 4 defaults)
  - **conversations** — UUID PK (= ChatKit thread_id) + user_name + lifecycle timestamps + title + org_id
  - **turns** — UUID PK + conversation FK + role + content + 4 nullable token counters + nullable model + org_id
  - **tool_calls** — UUID PK + turn FK + JSONB args/result + duration_ms + nullable error + org_id
  - **chatkit_threads** — String(255) PK (externally-issued ChatKit ID) + JSONB data + org_id
  - **chatkit_items** — String(255) PK + String(255) FK to chatkit_threads + JSONB data + org_id
- Every model declares the ADR 0001 composite index `Index("ix_TABLE_org_id_id", "org_id", "id")` — verified by per-model grep.
- `services/backend/app/persistence/models/__init__.py` re-exports all 7 model modules with `# noqa: F401` so the Plan 04 `alembic/env.py` import block triggers Python evaluation, populating `Base.metadata.tables` (Pitfall #9 mitigation #1).
- `Base.metadata.tables` reports exactly the 7 expected table names sorted alphabetically — verified by running `import app.persistence.models; from app.persistence.base import Base; sorted(Base.metadata.tables)` inside the backend image (the one Plan 01 sibling rebuilt with all Phase 3 deps).

## Task Commits

Each task was committed atomically on the worktree branch:

1. **Task 1: Create persistence package skeleton (base.py, db.py, namespace markers)** — `a95cfa3` (feat)
2. **Task 2: Create the 7 SQLAlchemy models + models/__init__.py re-export** — `23f5759` (feat)

**Plan metadata commit:** to be added immediately after this SUMMARY is written (worktree mode: SUMMARY.md only; STATE.md / ROADMAP.md untouched per parallel_execution rules).

## Files Created/Modified

### Created (11 files, 358 lines total)

| Path | Lines | Purpose |
|------|-------|---------|
| `services/backend/app/persistence/__init__.py` | 1 | Namespace marker (single-line docstring) |
| `services/backend/app/persistence/base.py` | 24 | `Base(DeclarativeBase)` + `SINGLE_TENANT_ORG_ID` (ADR 0001) |
| `services/backend/app/db.py` | 37 | Verbatim CRM port — `get_sessionmaker` + `get_session` + `SessionDep` |
| `services/backend/app/persistence/models/__init__.py` | 29 | Re-exports of all 7 models + `__all__` (Pitfall #9 #1) |
| `services/backend/app/persistence/models/admin_user.py` | 35 | AdminUser model (D-02 + D-09) |
| `services/backend/app/persistence/models/agent_config.py` | 35 | AgentConfig model (Phase 5 seeds 4 rows) |
| `services/backend/app/persistence/models/conversation.py` | 37 | Conversation model (id = ChatKit thread_id) |
| `services/backend/app/persistence/models/turn.py` | 47 | Turn model (4 nullable token counters) |
| `services/backend/app/persistence/models/tool_call.py` | 39 | ToolCall model (JSONB args/result) |
| `services/backend/app/persistence/models/chatkit_thread.py` | 37 | ChatKitThread model (String PK + JSONB data) |
| `services/backend/app/persistence/models/chatkit_item.py` | 37 | ChatKitItem model (String PK + String FK) |

### Modified

None — Plan 03-03 is purely additive; no existing files touched.

## `Base.metadata.tables` Output

Verified inside the backend container image (`agentkit_scaffold_tech_demo-backend:latest`, built by Plan 01 sibling at 2026-05-03T07:36):

```python
>>> import app.persistence.models
>>> from app.persistence.base import Base
>>> sorted(Base.metadata.tables)
['admin_users', 'agent_configs', 'chatkit_items', 'chatkit_threads', 'conversations', 'tool_calls', 'turns']
>>> len(Base.metadata.tables)
7
```

## Verification Evidence

### File-system acceptance criteria (all green)

- `ls services/backend/app/persistence/models/*.py | wc -l` → **8** (7 models + `__init__.py`) ✅
- `grep -lE 'org_id: Mapped\[uuid\.UUID\]' services/backend/app/persistence/models/*.py | grep -v __init__ | wc -l` → **7** ✅
- `grep -lE '__tablename__' services/backend/app/persistence/models/*.py | grep -v __init__ | wc -l` → **7** ✅
- All 7 composite index names (`ix_admin_users_org_id_id`, `ix_agent_configs_org_id_id`, `ix_conversations_org_id_id`, `ix_turns_org_id_id`, `ix_tool_calls_org_id_id`, `ix_chatkit_threads_org_id_id`, `ix_chatkit_items_org_id_id`) → grep returns **1** for each ✅
- `grep -c 'String(255), primary_key=True' services/backend/app/persistence/models/chatkit_thread.py` → **1** (string PK confirmed) ✅
- `grep -c 'String(255), primary_key=True' services/backend/app/persistence/models/chatkit_item.py` → **1** ✅
- `grep -c 'primary_key=True, default=uuid.uuid4' services/backend/app/persistence/models/admin_user.py` → **1** ✅
- `grep -lE 'relationship\(' services/backend/app/persistence/models/*.py | wc -l` → **0** (no relationship() declarations in Phase 3 per D-08) ✅
- `grep -E '^from app\.models' services/backend/app/persistence/models/*.py | wc -l` → **0** (no leftover CRM-style imports) ✅
- `grep -lE 'from app\.persistence\.base import' services/backend/app/persistence/models/*.py | grep -v __init__ | wc -l` → **7** ✅
- `grep -c '"admin_user"' services/backend/app/persistence/models/__init__.py` → **1** (in `__all__`) ✅
- `grep -c '"chatkit_item"' services/backend/app/persistence/models/__init__.py` → **1** ✅
- `grep -c 'noqa: F401' services/backend/app/persistence/models/__init__.py` → **1** ✅
- `grep -c 'JSONB' services/backend/app/persistence/models/tool_call.py` → **3** (≥ 2 expected) ✅
- `grep -c 'JSONB' services/backend/app/persistence/models/chatkit_thread.py` → **2** (≥ 1 expected) ✅
- `grep -c 'JSONB' services/backend/app/persistence/models/chatkit_item.py` → **2** (≥ 1 expected) ✅
- `grep -c 'class Base(DeclarativeBase)' services/backend/app/persistence/base.py` → **1** ✅
- `grep -c 'SINGLE_TENANT_ORG_ID' services/backend/app/persistence/base.py` → **2** (≥ 2 expected) ✅
- `grep -c 'SessionDep = Annotated\[AsyncSession' services/backend/app/db.py` → **1** ✅
- `grep -c 'async with sessionmaker() as session' services/backend/app/db.py` → **1** ✅
- `grep -c 'await session.commit()' services/backend/app/db.py` → **1** ✅
- `grep -c 'await session.rollback()' services/backend/app/db.py` → **1** ✅

### In-container Python checks (run inside `agentkit_scaffold_tech_demo-backend:latest` with worktree files mounted, Phase 1 deps + dev extras synced via `uv sync --extra dev --frozen`)

- `from app.persistence.base import Base, SINGLE_TENANT_ORG_ID; from app.db import SessionDep, get_session, get_sessionmaker` → imports cleanly; `SINGLE_TENANT_ORG_ID == uuid.UUID('00000000-0000-0000-0000-000000000001')` is True; "OK" printed ✅
- `import app.persistence.models; sorted(Base.metadata.tables)` → exactly the 7 expected names; `len(Base.metadata.tables) == 7` ✅
- `uv run mypy --cache-dir /tmp/.mypy_cache app/persistence app/db.py` → "Success: no issues found in 11 source files" (exit 0) ✅
- `uv run ruff check --cache-dir /tmp/.ruff_cache app/persistence app/db.py` → "All checks passed!" (exit 0) ✅

### Pitfall #14 cross-import absence (full-tree scan)

- `grep -rE '^from app\.models' services/backend/app/` → **0** (no backend file imports a CRM-style `app.models.*` path) ✅
- `grep -rE 'from services\.crm' services/backend/app/` → **0** (no backend file imports anything from the CRM service tree) ✅

The architectural seam holds. Plan 10 will add `tests/test_no_crm_import.py` as the persistent CI guard.

## Decisions Made

See key-decisions in frontmatter for the four execution-time decisions:

1. `Mapped[dict[str, Any]]` (mypy strict — Rule 1 auto-fix; documented below).
2. `__init__.py` import order rearrangement to satisfy ruff I001 (Rule 1 auto-fix; documented below).
3. No `name` field on AdminUser (plan-prescribed; the CRM analog has it but admin doesn't need it).
4. No `relationship()` declarations anywhere in Phase 3 (D-08 explicitly defers to Phase 4/5).

The plan's locked decisions (D-08 column shapes, D-14 verbatim CRM db.py port, ADR 0001 org_id + composite index) were implemented exactly as specified — no architectural deviation, no scope creep.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Bug] mypy strict: `Mapped[dict]` → `Mapped[dict[str, Any]]` for JSONB columns**

- **Found during:** Task 2 (mypy strict verification step)
- **Issue:** The plan's `<action>` block prescribed bare `Mapped[dict]` and `Mapped[dict | None]` for JSONB columns. mypy strict (configured in `services/backend/pyproject.toml` `[tool.mypy] strict = true`) rejects unparametrized generic types with `error: Missing type arguments for generic type "dict" [type-arg]`. Four errors raised across `tool_call.py:25,26`, `chatkit_thread.py:32`, `chatkit_item.py:32`.
- **Fix:** Changed all three JSONB-using models to use `Mapped[dict[str, Any]]` (and `Mapped[dict[str, Any] | None]` for nullable). Added `from typing import Any` to each of the three files (tool_call.py, chatkit_thread.py, chatkit_item.py). This is the canonical SQLAlchemy 2.0 typed-mapped style for JSONB; payload validation is the responsibility of the writer (Phase 4 PgChatKitStore + Phase 5 PersistRunHooks).
- **Files modified:** `services/backend/app/persistence/models/tool_call.py` (added `from typing import Any`; changed lines 25, 26), `chatkit_thread.py` (added `from typing import Any`; changed line 32), `chatkit_item.py` (added `from typing import Any`; changed line 32).
- **Verification:** Re-ran `uv run mypy --cache-dir /tmp/.mypy_cache app/persistence app/db.py` → "Success: no issues found in 11 source files" (exit 0).
- **Committed in:** `23f5759` (Task 2 commit body documents the auto-fix).

**2. [Rule 1 — Bug] ruff I001: re-ordered `__init__.py` imports alphabetically**

- **Found during:** Task 2 (ruff verification step, immediately after the dict[str, Any] fix landed)
- **Issue:** The plan's `<action>` block listed the imports in `services/backend/app/persistence/models/__init__.py` as `from app.persistence.models import (...)` THEN `from app.persistence.base import ...`. ruff's I001 rule (selected via `select = ["E", "F", "I", "UP", "B"]` in `pyproject.toml`) sorts imports alphabetically within a group, and `app.persistence.base` < `app.persistence.models` lexicographically, so I001 flagged the block.
- **Fix:** Swapped the two import statements so `from app.persistence.base import SINGLE_TENANT_ORG_ID, Base` comes before `from app.persistence.models import (admin_user, ...)`. The substantive intent (re-export every model module + the Base/sentinel) is preserved; the `# noqa: F401` stays on the model-package import block. `__all__` ordering is unchanged.
- **Files modified:** `services/backend/app/persistence/models/__init__.py` (lines 8-17 swap).
- **Verification:** Re-ran `uv run ruff check --cache-dir /tmp/.ruff_cache app/persistence app/db.py` → "All checks passed!" (exit 0). The acceptance-criteria greps still pass: `grep -c 'noqa: F401' = 1`, `grep -c '"admin_user"' = 1`, `grep -c '"chatkit_item"' = 1`.
- **Committed in:** `23f5759` (Task 2 commit body documents the auto-fix).

---

**Total deviations:** 2 auto-fixed (2 × Rule 1 — Bug, both in Task 2). No Rule 2/3/4 triggers.

**Impact on plan:** Both auto-fixes are mypy/ruff compliance — `pyproject.toml` enforces strict mypy and the ruff I001 rule, which are project-wide hard constraints (Pitfall F lockstep + Phase 1 D-12 conventions). The plan's locked interfaces (`<interfaces>` block: 7 column lists, ADR 0001 org_id + composite index, JSONB-column locations, String PKs for ChatKit tables, no relationship() declarations) match the implementation byte-for-byte. No scope creep — all changes confined to the 11 files in `files_modified`.

## Issues Encountered

**1. Worktree environment didn't ship with `.env`.**
The orchestrator-spawned worktree at `.claude/worktrees/agent-a9b8944d55b737945/` does NOT inherit `.env` (it's gitignored). `docker compose` requires `.env` next to the compose file. Resolution: copied `/Users/anzozulia/Desktop/agentkit_scaffold_tech_demo/.env` → worktree root for verification only (Docker-side). The copy is not committed (gitignored). All commits stay clean of `.env` content.

**2. Backend image was built without dev tools (`mypy`, `ruff`).**
The `agentkit_scaffold_tech_demo-backend:latest` image (built by Plan 01 sibling at 2026-05-03T07:36 with `uv sync --frozen --no-dev`) does NOT have mypy or ruff installed. Resolution: ran the verification commands inside a `docker run --rm` container against that image with `uv sync --extra dev --frozen` invoked first (resolves to `/app/.venv`, picks up dev extras from the worktree pyproject which Plan 01 already updated). All verification commands ran cleanly after the dev sync.

**3. No Postgres container running for SQL-level smoke check.**
The plan's overall `<verification>` block does not require an actual `alembic upgrade head` against a live Postgres in this plan (Plan 04 owns Alembic). Verified `Base.metadata.tables` length and content via in-process Python instead, which is the same metadata Plan 04's autogenerate will read.

**4. CWD drift warning was actively guarded against.**
Per the orchestrator's `<critical_cwd_warning>`, all Bash calls used absolute paths and `pwd` was confirmed at agent startup. All commits landed on the worktree branch `worktree-agent-a9b8944d55b737945`, never on `master`.

These are infrastructure / wave-merge concerns, not deviations from the plan's specification or scope.

## Cross-Plan / Wave-Merge Concerns (Heads-up for Orchestrator)

- **Plan 04 (Alembic) reads `app.persistence.models` for autogenerate.** The `__init__.py` re-export block triggers Python evaluation → `Base.metadata.tables` populates with 7 tables. Plan 04's `assert len(target_metadata.tables) > 0` (Pitfall #9 mitigation #2) will pass; the autogenerated migration will create all 7 tables in one revision per BEND-03 + ROADMAP SC2.
- **Plan 06 (Auth endpoints) MUST omit `password_hash` from `AdminMeResponse`** per threat T-03-03-01 mitigation. The model column is `password_hash: Mapped[str]` so it IS on the model — the schema layer is responsible for filtering it out. Plan 06 acceptance criteria already require `extra="forbid"` ConfigDict on AdminMeResponse.
- **Plan 06 + Plan 07 (seed-admin) MUST normalize email to lowercase** before insert/lookup per threat T-03-03-03. The `email` column is `String(255), unique=True` (case-sensitive Postgres default), so case-different emails (e.g. `Admin@example.com` vs `admin@example.com`) would slip past the unique constraint and create duplicate admins. The model itself does NOT enforce normalization (would require either a CITEXT column or a CHECK constraint, both out of scope for Phase 3). The mitigation lives in the writer's logic.
- **Phase 4 PgChatKitStore is the SOLE writer to `chatkit_threads` + `chatkit_items` + the `data` JSONB column on each.** Phase 3 ships the tables EMPTY. Phase 4 owns the validation seam at the write boundary (T-03-03-05 mitigation).
- **Phase 5 PersistRunHooks is the SOLE writer to `turns` + `tool_calls` + the `arguments_json`/`result_json` JSONB columns.** Phase 3 ships these tables EMPTY. Phase 5 owns the validation seam at the write boundary (T-03-03-05 mitigation).

## User Setup Required

None — no external service configuration required. This plan is purely backend-internal model definitions.

## Next Phase Readiness

Wave 3+ of Phase 3 can now land cleanly:

- **Plan 04 (Alembic env.py):** `from app.persistence.models import …` will populate `target_metadata.tables` with all 7 tables; `assert len(target_metadata.tables) > 0` passes; autogenerate produces ONE migration creating all 7 tables + their composite indexes per ADR 0001.
- **Plan 05 (Auth endpoints):** `from app.persistence.models.admin_user import AdminUser` + `from app.db import SessionDep` are ready. Login flow can `select(AdminUser).where(AdminUser.email == lowercased_email)` and update `last_login_at` on success.
- **Plan 06 (Seed admin):** `from app.persistence.models.admin_user import AdminUser` + `from app.db import …` ready. Upsert pattern: select by email; if exists update password_hash; else insert. Lowercase normalization is the seeder's responsibility.
- **Plan 07 (Logging contextvars):** Pre-stages `conversation_id` + `turn_id` slots that match the Conversation.id / Turn.id types (UUID).
- **Plan 08 (/ready endpoint):** `get_sessionmaker` + `SessionDep` ready for the Postgres `SELECT 1` probe.
- **Plan 09 (Metrics):** `db_pool_in_use` Gauge polls `app.state.sessionmaker.kw['bind']` (the engine), which Plan 08 lifespan binds.
- **Plan 10 (Architectural-seam test):** `tests/test_no_crm_import.py` will mirror `services/crm/tests/test_no_backend_import.py` and fail if any backend file ever imports from `services.crm.*` or `app.models.*` (CRM Base path).

No blockers raised by this plan. The 4 issues noted in "Issues Encountered" are environment artifacts (missing `.env` in worktree, missing dev tools in `--no-dev` image), not plan-blockers; they were addressed inline during verification.

## Self-Check: PASSED

Verification of claims against the worktree (`worktree-agent-a9b8944d55b737945`):

- [x] FOUND: `services/backend/app/persistence/__init__.py`
- [x] FOUND: `services/backend/app/persistence/base.py`
- [x] FOUND: `services/backend/app/persistence/models/__init__.py`
- [x] FOUND: `services/backend/app/persistence/models/admin_user.py`
- [x] FOUND: `services/backend/app/persistence/models/agent_config.py`
- [x] FOUND: `services/backend/app/persistence/models/conversation.py`
- [x] FOUND: `services/backend/app/persistence/models/turn.py`
- [x] FOUND: `services/backend/app/persistence/models/tool_call.py`
- [x] FOUND: `services/backend/app/persistence/models/chatkit_thread.py`
- [x] FOUND: `services/backend/app/persistence/models/chatkit_item.py`
- [x] FOUND: `services/backend/app/db.py`
- [x] FOUND commit: `a95cfa3` (feat(03-03): add persistence skeleton — Base, SINGLE_TENANT_ORG_ID, async session)
- [x] FOUND commit: `23f5759` (feat(03-03): add 7 SQLAlchemy persistence models for BEND-03)
- [x] No deletions in any task commit (verified via `git diff --diff-filter=D --name-only HEAD~1 HEAD` returning empty after each commit)

---

*Phase: 03-backend-foundations-admin-auth*
*Plan: 03*
*Completed: 2026-05-03*
