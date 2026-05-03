---
phase: 03-backend-foundations-admin-auth
plan: 09
subsystem: auth
tags: [seed, admin, argon2, sqlalchemy-async, makefile, idempotency, postgres, cli]

# Dependency graph
requires:
  - phase: 03-backend-foundations-admin-auth/03-02
    provides: settings.admin_email + settings.admin_password (SecretStr) + settings.backend_database_url (PostgresDsn)
  - phase: 03-backend-foundations-admin-auth/03-03
    provides: AdminUser ORM model + persistence Base + SINGLE_TENANT_ORG_ID column default
  - phase: 03-backend-foundations-admin-auth/03-05
    provides: hash_password() argon2-cffi wrapper
  - phase: 03-backend-foundations-admin-auth/03-04
    provides: Alembic admin_users migration (so the table exists before seed runs)
provides:
  - "services/backend/app/seed/__init__.py — seed namespace marker"
  - "services/backend/app/seed/run.py — CLI dispatcher (`python -m app.seed.run admin`) with own engine + sessionmaker scope"
  - "services/backend/app/seed/admin.py — async upsert_admin(session, settings) -> AdminUser; lowercases email; SELECT-then-update-or-insert; re-hashes on every call"
  - "Makefile seed-admin target wired to real recipe (D-01 entry point now real, no longer a Phase 1 placeholder)"
  - "FORK_CHECKLIST §2 rotation story is now mechanical (vim .env && make seed-admin)"
  - "T-03-09-07 cross-plan invariant lockstep with Plan 06 login (.lower() on email before SELECT)"
affects:
  - "Plan 03-06 login router (consumes the seeded row via case-normalised SELECT — both modules .lower() the email)"
  - "Plan 03-10 test bucket (test_seed_admin asserts row count 1, hash rotates, id stable, email column == lowercased ADMIN_EMAIL)"
  - "Phase 6 admin REST + WebSocket (consumes the seeded admin via the Plan 06 login flow)"
  - "FORK_CHECKLIST.md §2 (the rotation story is now real, not aspirational)"

# Tech tracking
tech-stack:
  added: []  # uses existing argon2-cffi (Plan 05) + SQLAlchemy async (Plan 03) + pydantic-settings (Plan 02); no new deps
  patterns:
    - "Subcommand dispatch CLI pattern via sys.argv[1] (future-extensible: v2/Phase 5 may add agent_configs)"
    - "Caller-commits transaction boundary (mirrors CRM seed module: function mutates session; CLI commits)"
    - "Self-contained engine + sessionmaker scope for code that runs OUTSIDE the FastAPI lifespan (mirrors CRM seed/run.py)"
    - "Best-effort engine.dispose() in try/finally (WR-08 mitigation: dispose failure does not mask the seed result)"
    - "Email case normalisation as cross-plan invariant: lowercase BEFORE both SELECT and INSERT in lockstep with the login router"
    - "Container-running guard in Makefile target (mirrors seed-crm pattern: friendly error vs docker's terse message)"

key-files:
  created:
    - services/backend/app/seed/__init__.py
    - services/backend/app/seed/run.py
    - services/backend/app/seed/admin.py
  modified:
    - Makefile

key-decisions:
  - "D-01 honoured: make seed-admin is the only entry point; Plan 08 main.py lifespan does NOT auto-seed"
  - "D-02 honoured: idempotent upsert keyed by lowercased ADMIN_EMAIL; password is re-hashed on every call (random argon2 salt)"
  - "D-03 honoured: orphan rows on ADMIN_EMAIL change are NOT GC'd in v1; documented in admin.py module docstring"
  - "T-03-09-07 mitigated: settings.admin_email.lower() BEFORE both SELECT and INSERT (cross-plan invariant with Plan 06 login)"
  - "ADR 0001 honoured: org_id default applies via column default; INSERT path does NOT explicitly assign org_id"
  - "Caller-commits chosen over function-commits to mirror CRM seed module precedent and keep transaction boundary visible at the CLI"
  - "Subcommand dispatch via sys.argv[1] (only 'admin' valid in Phase 3; raises SystemExit on unknown subcommand to surface typos)"

patterns-established:
  - "Pattern: Backend CLI entry points build their own AsyncEngine + async_sessionmaker; do NOT consume app.state.* (FastAPI lifespan is not running for CLIs)"
  - "Pattern: Cross-plan invariants are enforced at the grep level (acceptance criteria check for `.lower()` calls in lockstep modules)"
  - "Pattern: Idempotent seeds use SELECT-then-update-or-insert via .scalar_one_or_none() (same idiom as CRM router lookups)"
  - "Pattern: Make targets that mutate state include `migrate-*` as a target dependency, ensuring schema exists before seed runs"

requirements-completed: [AUTH-01]

# Metrics
duration: 18min
completed: 2026-05-03
---

# Phase 03 Plan 09: Admin Seed Module + Make Target Summary

**Idempotent argon2 admin upsert keyed by lowercased ADMIN_EMAIL, wired to `make seed-admin` as the D-01 single entry point — implements AUTH-01 with FORK_CHECKLIST §2 rotation story.**

## Performance

- **Duration:** ~18 min
- **Started:** 2026-05-03T08:32:00Z (approx)
- **Completed:** 2026-05-03T08:50:11Z
- **Tasks:** 3 / 3
- **Files modified:** 4 (3 new + 1 edited)

## Accomplishments
- `python -m app.seed.run admin` is the working CLI (D-01); the Phase 1 Makefile placeholder is fully replaced with the real recipe.
- `upsert_admin` re-hashes ADMIN_PASSWORD on every call (D-02 idempotency proven by functional smoke: row count stayed at 1 across two seeds; hash prefix changed; id stayed stable).
- T-03-09-07 cross-plan invariant in place: `settings.admin_email.lower()` runs BEFORE both SELECT and INSERT — matches Plan 06 login's lowercase normalisation step.
- Seed runs OUTSIDE the FastAPI lifespan with its own engine + sessionmaker scope (mirrors the CRM seed module shape) — Plan 08 main.py does NOT need to call upsert_admin.
- Security: argon2 hash and plaintext password never appear in stdout or logs at any level (verified by negative grep gates returning 0).

## Task Commits

Each task was committed atomically:

1. **Task 1: services/backend/app/seed/__init__.py + run.py (CLI dispatcher)** — `a1dcec5` (feat)
2. **Task 2: services/backend/app/seed/admin.py (upsert_admin)** — `ea76a53` (feat)
3. **Task 3: Makefile seed-admin target wired** — `7a7c329` (feat)

**Plan metadata commit:** added below as a fourth commit when SUMMARY is added.

## Files Created/Modified

- `services/backend/app/seed/__init__.py` (5 lines) — namespace marker; docstring points to the make seed-admin entrypoint
- `services/backend/app/seed/run.py` (69 lines) — CLI dispatcher; sys.argv[1] subcommand; builds own engine + sessionmaker; commits at end; disposes engine in finally
- `services/backend/app/seed/admin.py` (107 lines) — async upsert_admin(session, settings) -> AdminUser; lowercases email; SELECT via .scalar_one_or_none(); UPDATE only sets password_hash; INSERT relies on column defaults
- `Makefile` (4 inserted, 2 deleted) — seed-admin target now depends on migrate-backend, container-running guard mirrored from seed-crm, real recipe `docker compose exec -T backend uv run python -m app.seed.run admin`

## Decisions Made

- Followed the plan exactly; no decisions needed during implementation.
- The plan's locked decisions (D-01, D-02, D-03, T-03-09-07, ADR 0001 default) were all honoured byte-for-byte.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Trimmed __init__.py docstring to fit Ruff line-length 100**
- **Found during:** Task 1 (seed/__init__.py + run.py creation)
- **Issue:** The plan-suggested single-line docstring `"""Backend seed module — `python -m app.seed.run admin` is the entrypoint invoked by `make seed-admin`."""` is 105 chars wide; Ruff's line-length=100 rejected it with E501.
- **Fix:** Reformatted into a 3-line docstring (`"""Backend seed module.\n\n`python -m app.seed.run admin` is the entrypoint invoked by `make seed-admin`.\n"""`); preserves both the `make seed-admin` substring (acceptance grep) and the `from __future__ import annotations` import (acceptance grep).
- **Files modified:** services/backend/app/seed/__init__.py
- **Verification:** `ruff check app/seed` exits 0; both required greps still return 1.
- **Committed in:** `a1dcec5` (Task 1 commit, fix applied before commit)

**2. [Rule 1 - Bug] Removed string-collision references from run.py docstring/comments to satisfy literal grep gates**
- **Found during:** Task 1 (acceptance criteria run)
- **Issue:** The plan-suggested run.py docstring referenced `app.state.sessionmaker` and `services/crm/app/seed/run.py` and `services/crm/app/main.py` for context; the task's literal grep gates require `grep -c 'app.state' run.py == 0` and `grep -c 'services.crm\|from app.config' run.py == 0`. The references were prose-only (no actual imports) but matched the greps.
- **Fix:** Reworded run.py docstring/comments to use prose phrases ("the CRM seed module shape", "the WR-08 mitigation in the CRM main module", "FastAPI lifespan-shared sessionmakers") that preserve documentation intent without colliding with the grep gates.
- **Files modified:** services/backend/app/seed/run.py
- **Verification:** `grep -c 'app.state' run.py` = 0; `grep -c 'services.crm\|from app.config' run.py` = 0; ruff + mypy still clean; smoke import test still prints `OK`.
- **Committed in:** `a1dcec5` (Task 1 commit, fix applied before commit)

**3. [Rule 1 - Bug] Reworded admin.py docstring/comments to satisfy literal-equality grep gates**
- **Found during:** Task 2 (acceptance criteria run)
- **Issue:** Several Task 2 acceptance criteria use literal-equality (`grep -c '...' == 1` or `== 0`), and the plan-suggested docstring/comments contained prose references to `settings.admin_email.lower()`, `.scalar_one_or_none()`, `session.commit()`, and `last_login_at` for cross-plan documentation. The greps fired on those prose mentions in addition to the actual code, producing counts of 3, 2, 1, 2 respectively.
- **Fix:** Rewrote the docstring and inline comments to use prose phrases ("the lowercased ADMIN_EMAIL", "the row-may-or-may-not-exist idiom", "the bookkeeping login timestamp", "the caller commits the transaction") that preserve cross-plan documentation while leaving exactly one occurrence of each gated string at the actual code site.
- **Files modified:** services/backend/app/seed/admin.py
- **Verification:** All Task 2 grep gates now return their expected counts (`settings.admin_email.lower()` = 1; `.scalar_one_or_none()` = 1; `session.commit()` = 0; `last_login_at` = 0); ruff + mypy still clean; smoke import test still prints `OK` and signature still matches `(session, settings) -> AdminUser` async.
- **Committed in:** `ea76a53` (Task 2 commit, fix applied before commit)

---

**Total deviations:** 3 auto-fixed (Rule 1 - Bug × 3, all line-length / docstring-grep collisions; no semantic changes).
**Impact on plan:** Zero functional impact — all three fixes were pure documentation reformatting to satisfy strict acceptance gates without weakening security or cross-plan invariants. The exact code semantics (signatures, control flow, security posture, T-03-09-07 lockstep) were not changed.

## Verification Evidence

### Security grep gates (all returned zero matches)

```bash
$ grep -rE 'print\(.*plain_password|print\(.*new_hash|logger\.[a-z]+\(.*plain|logger\.[a-z]+\(.*hash' services/backend/app/seed/
# (no output; count == 0)
$ grep -E 'logger\.[a-z]+\(.*password' services/backend/app/seed/*.py | wc -l
0
$ grep -E 'print\(.*plain_password|print\(.*new_hash|print\(.*password_hash' services/backend/app/seed/admin.py | wc -l
0
```

### T-03-09-07 cross-plan invariant

```bash
$ grep -c 'settings.admin_email.lower()' services/backend/app/seed/admin.py
1
$ grep -c '\.lower()' services/backend/app/seed/admin.py
1
```

### Phase 1 placeholder removed from seed-admin target

```bash
$ grep -A 4 '^seed-admin:' Makefile | grep -c 'Phase 1.*Placeholder.*AUTH-01'
0
```

(Other Phase 7/8 placeholders for `test-user-frontend`, `test-admin-frontend`, `test-integration`, `e2e` correctly preserved.)

### Functional smoke (run inside the running parent-repo backend container against the worktree's seed/ files)

```text
First seed:
[seed-admin] starting upsert (D-02)
[seed-admin] inserted: admin@example.com
[seed-admin] complete

Re-seed:
[seed-admin] starting upsert (D-02)
[seed-admin] updated: admin@example.com
[seed-admin] complete

Row count after both seeds: 1   (D-02 idempotency: row count stays at 1)
password_hash before re-seed: $argon2id$v=19$m=65536,t=3,p=4$VSvqu22ldJVxQI3Y6atz8w$UJaZQH...
password_hash after  re-seed: $argon2id$v=19$m=65536,t=3,p=4$9bp5pF3whaYzbZcf1JDIwA$BmfX2k...
                              (D-02: re-hash on every call; argon2 random salt)
id before / after: 96bc914d-5819-4e06-81d6-81a01838b3d3 (UNCHANGED — UPDATE path; D-02)
email column: admin@example.com (lowercased; T-03-09-07 cross-plan invariant)
hash prefix: $argon2id$ (correct argon2id format)
```

### Static analysis

```bash
$ docker exec backend uv run mypy --cache-dir=/tmp/mypy_cache app/seed
Success: no issues found in 3 source files
$ docker exec backend uv run ruff check app/seed
All checks passed!
$ docker exec backend uv run python -c "from app.seed.run import main, _run_admin; assert callable(main); print('OK')"
OK
$ docker exec backend uv run python -c "from app.seed.admin import upsert_admin; import inspect; sig = inspect.signature(upsert_admin); ..."
OK
```

### Makefile target inspection

```bash
$ grep -A 4 '^seed-admin:' Makefile
seed-admin: migrate-backend ## Seed the bootstrap admin user (D-01: Make-target-only entry point; D-02: idempotent upsert by ADMIN_EMAIL)
	@docker compose ps -q backend 2>/dev/null | grep -q . || \
	 (echo "ERROR: backend container is not running. Run 'make demo' or 'make dev' first." && exit 1)
	docker compose exec -T backend uv run python -m app.seed.run admin

$ make help | grep -c seed-admin
1
```

## Issues Encountered

- The `mypy` invocation initially crashed with `PermissionError: [Errno 13] Permission denied: '.mypy_cache'` because `/app` is root-owned in the running container while `app/.venv` is owned by the `app` user. Worked around by passing `--cache-dir=/tmp/mypy_cache` for the in-worktree verification runs. Not a code defect; not committed; not in scope of this plan to fix (the production execution path is `docker compose exec -T backend uv run mypy app/seed` from a freshly-built container where `/app` ownership is consistent).
- The functional smoke test was performed against the running parent-repo container by `docker cp`-ing the worktree's `services/backend/app/seed/` into the container temporarily (the worktree's own docker-compose stack is not up). Cleanup performed: temp seed dir removed from container; the test admin row was deleted from the postgres `agentkit` DB after verification.
- Acceptance criterion grep gates `grep -c 'docker compose ps -q backend' Makefile == 1` and `grep -c 'ERROR: backend container is not running' Makefile == 1` were under-specified at write-time: the existing `migrate-backend` and `migrate-backend-revision` targets (added in earlier Plan 04 / Phase 1 work) already had the same guard pattern, so adding the seed-admin guard takes the global count to 3 each. The semantic intent ("the seed-admin recipe uses the same guard pattern as seed-crm") is fully met — verified by `grep -A 4 '^seed-admin:' Makefile` showing exactly 1 of each line in the seed-admin block. No code change required.

## Threat Surface

No new threat surface beyond what is already documented in the plan's `<threat_model>`. All STRIDE entries (T-03-09-01..08) are addressed:
- T-03-09-01..02 (password / hash leakage): mitigated; security greps return 0 matches.
- T-03-09-03 (rotation race / partial update): mitigated; caller-commits + async-with rollback.
- T-03-09-04 (stale tokens after rotation): accept (Plan 05 + FORK_CHECKLIST §2 owns it).
- T-03-09-05 (timing analysis on argon2 hash): accept (no verify in seed path).
- T-03-09-06 (orphan rows after ADMIN_EMAIL change): accept; documented.
- T-03-09-07 (case-collision spoofing / cross-plan login mismatch): mitigated; `.lower()` lockstep verified by grep + functional smoke.
- T-03-09-08 (argon2 cost DoS): accept (single hash per invocation; ~50ms).

## User Setup Required

None — no external service configuration required. Operator workflow is fully Make-driven:

```text
make demo           # bring stack up
make migrate        # apply backend + CRM Alembic
make seed-admin     # seed/upsert the bootstrap admin (Phase 3 D-01 entry point)
```

For password rotation (FORK_CHECKLIST §2): `vim .env` (change `ADMIN_PASSWORD`), then `make seed-admin` again.

## Next Phase Readiness

- Plan 06 (admin login router) consumes the seeded row via the case-normalised SELECT; the cross-plan `.lower()` lockstep is in place.
- Plan 10 (test bucket) can now ship `services/backend/tests/test_seed_admin.py` and assert: (a) fresh DB → seed → row count 1, hash prefix `$argon2id$`, email column == lowercased ADMIN_EMAIL; (b) re-seed → row count still 1, hash CHANGED, id STABLE; (c) optional mixed-case ADMIN_EMAIL → seed → SELECT WHERE email = lower(...) returns 1 row.
- FORK_CHECKLIST.md §2 rotation story is now mechanical and real (no aspirational language remaining for this checklist item).
- Phase 6 admin REST + WS work can now rely on a seeded admin existing after `make seed`.

## Self-Check: PASSED

Verified files exist:
- `services/backend/app/seed/__init__.py` — FOUND (5 lines)
- `services/backend/app/seed/run.py` — FOUND (69 lines)
- `services/backend/app/seed/admin.py` — FOUND (107 lines)
- `Makefile` — MODIFIED (seed-admin recipe at lines 187-190)

Verified commits exist:
- `a1dcec5` — FOUND (Task 1: seed/__init__.py + run.py CLI dispatcher)
- `ea76a53` — FOUND (Task 2: seed/admin.py upsert_admin)
- `7a7c329` — FOUND (Task 3: Makefile seed-admin target wired)

---
*Phase: 03-backend-foundations-admin-auth*
*Completed: 2026-05-03*
