---
phase: 08-observability-tooling-containerisation-demo-hardening
plan: 11
subsystem: testing
tags: [vcr, pytest-recording, redaction, seed, mock-llm, hygiene, gap-closure]

# Dependency graph
requires:
  - phase: 08
    provides: "Plan 08-05 cassette VCR scaffolding (filter_headers + autouse enforcement fixture); Plan 08-04 demo conversation seeder (recipe.started_at backdating semantics)"
provides:
  - "WR-03 closed: openai-project added to vcr_config.filter_headers between openai-organization and x-api-key; _enforce_redaction_on_commit widened from authorization-only to all four credentialed headers (authorization, openai-organization, openai-project, x-api-key) with named-missing-header failure message"
  - "WR-02 closed: seeder UserSession iat now bound to int(recipe.started_at.timestamp()) instead of int(time.time()); exp = iat + 3600 preserved (1-hour TTL semantic)"
affects: ["Phase 8 verification re-run (08-VERIFICATION.md table loses WR-02 + WR-03 entries)", "Any future telemetry hook reading user_session.iat - turn.started_at deltas (now internally consistent across 30-day seed spread)"]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Multi-credential header enforcement: _has(name) helper closure + tuple iteration handles both ('name', 'REDACTED') and bare-string filter shapes; failure message lists every missing header so a future contributor dropping any one gets a clear actionable error."
    - "Backdated-iat seed pattern: synthetic UserSession.iat = int(recipe.started_at.timestamp()) keeps iat in lockstep with the backdated Turn.started_at the seeder applies post-stream. Future telemetry reading (iat − started_at) sees consistent values across the 30-day seed spread."

key-files:
  created: []
  modified:
    - "services/backend/tests/cassettes/conftest.py — +24 / −9 lines; added openai-project tuple + widened _enforce_redaction_on_commit fixture to assert all four credentialed headers."
    - "services/backend/app/seed/conversations.py — +10 / −4 lines; UserSession.iat now derived from recipe.started_at.timestamp(); unused `import time` removed."

key-decisions:
  - "Hygiene-only plan: WR-02 + WR-03 are defense-in-depth (no production behavior change). PersistRunHooks does not currently read user_session.iat, and no cassettes have been recorded with a real OpenAI-Project header — both fixes prevent future-time-bomb scenarios."
  - "Removed the now-unused `import time` import as a Rule 3 deviation: Ruff F401 (unused-import) would fail lint after the WR-02 fix removed the only `time.time()` call. Plan-text said 'DO NOT remove import time' but qualified it with 'likely there are other uses' — the qualifier was false (no remaining time.* call sites), so the conditional carve-out applied."
  - "WR-04..WR-08 deferred to a future polish pass per plan output spec — Phase 8 verification is unblocked by closing WR-02 + WR-03 alone."

patterns-established:
  - "Multi-name redaction enforcement: declare `required = (...)` tuple of header names, compute `missing = [...]` via the `_has(name)` permissive-match helper, assert `not missing`. Reusable for any future filter-header set that needs N-of-N coverage."
  - "Conditional plan-spec deviation: when an executor-time check (`grep -c \"time.\" >= 1`) contradicts the plan's default guidance, follow the check, not the guidance. Document the reasoning inline in the commit message."

requirements-completed: [TEST-05, POL-01]

# Metrics
duration: ~10min
completed: 2026-05-18
---

# Phase 8 Plan 11: Gap-Closure — Cassette Redaction Widening + Seeder iat Consistency Summary

**Closes WR-02 (seeder UserSession.iat tied to wall-clock NOW instead of recipe.started_at) and WR-03 (cassette filter_headers + autouse enforcement only redacted/asserted 3 of 4 credentialed OpenAI headers) from 08-REVIEW.md, both as defense-in-depth edits with no production behavior change.**

## Performance

- **Duration:** ~10 min wall-clock (plus ~6 min spent on seed integration test runs which dominate any cassette-redaction change)
- **Started:** 2026-05-18T12:39:00Z (approx — after worktree-base reset)
- **Completed:** 2026-05-18T12:50:00Z
- **Tasks:** 2 (both `type="auto" tdd="true"`)
- **Files modified:** 2 (services/backend/tests/cassettes/conftest.py, services/backend/app/seed/conversations.py)

## Accomplishments

- **WR-03 closed.** `vcr_config["filter_headers"]` now includes `("openai-project", "REDACTED")` alphabetically within the openai-* group (between openai-organization and x-api-key). The autouse `_enforce_redaction_on_commit` fixture is widened from a single-header (authorization) check to a four-header (authorization, openai-organization, openai-project, x-api-key) check with a `_has(name)` helper closure and a named-missing-header failure message. Closes a doc-vs-code gap: `docs/testing/llm-mocking.md:51` already names OpenAI-Project as one of the four credentialed headers; the code lagged.
- **WR-02 closed.** `_drive_mock_scenario` now constructs `session_iat = int(recipe.started_at.timestamp())` and seeds `UserSession(iat=session_iat, exp=session_iat + 3600, ...)`. Future telemetry reading `(iat − started_at)` for session-age deltas now sees consistent timestamps across the 30-day seed spread — previously the synthetic UserSession was minted at wall-clock NOW for every conversation, including 30-day-old backdated ones.
- **RED→GREEN demonstrated for WR-03.** Temporarily removing the openai-project tuple from `filter_headers` produced the expected failure: all 3 cassette tests ERROR'd with the message `Phase 8 TEST-05 / Pitfall #19 / WR-03: vcr_config must redact ALL of (...). Missing: ['openai-project']. Do not remove these filters.` Restored before commit.
- **End-to-end seed pipeline contract preserved.** `python -m app.seed.run conversations` with `MOCK_LLM=1` upserted all 55 conversations (indices 0..54) without TypeError. Earliest seeded turn in `turns` is dated 2026-04-19 — ~29 days backdated, confirming the backdate path remains intact.

## Task Commits

Each task was committed atomically:

1. **Task 1: WR-03 — Add openai-project to cassette redaction + enforcement** — `e872a22` (fix)
   - Two-block edit to `services/backend/tests/cassettes/conftest.py`: extend `filter_headers` + widen `_enforce_redaction_on_commit`.
2. **Task 2: WR-02 — Thread recipe.started_at into seeder UserSession iat** — `f6dd2b8` (fix)
   - Single-block edit to `_drive_mock_scenario` in `services/backend/app/seed/conversations.py` + remove now-unused `import time`.

_No Wave-3 metadata commit — per parallel-executor instructions, STATE.md / ROADMAP.md are not modified; SUMMARY.md committed separately below._

## Files Created/Modified

### Diff 1 — `services/backend/tests/cassettes/conftest.py` (+24 / −9)

Edit 1 — Add `openai-project` to `filter_headers`:

```python
 return {
     "filter_headers": [
         ("authorization", "REDACTED"),
         ("openai-organization", "REDACTED"),
+        ("openai-project", "REDACTED"),     # WR-03 — Pitfall #19 fourth credentialed header
         ("x-api-key", "REDACTED"),
         "cookie",
         "set-cookie",
     ],
```

Edit 2 — Widen `_enforce_redaction_on_commit`:

```python
 @pytest.fixture(autouse=True, scope="module")
 def _enforce_redaction_on_commit(vcr_config):
-    """Sanity-check: assert vcr_config has filter_headers set with authorization.
-
-    A future contributor removing the filter accidentally would trigger this
-    on every cassette test. Pairs with the gitleaks pre-commit hook.
-    """
-    headers = vcr_config.get("filter_headers", [])
-    assert any(
-        (isinstance(h, tuple) and h[0] == "authorization") or h == "authorization"
-        for h in headers
-    ), (
-        "Phase 8 TEST-05 / Pitfall #19: vcr_config must redact 'authorization' "
-        "header before cassette commit. Do not remove this filter."
-    )
+    """Sanity-check: assert vcr_config has filter_headers set with ALL four credentialed headers.
+    ...
+    WR-03 (Phase 8 gap closure): widened from authorization-only to the four
+    headers docs/testing/llm-mocking.md §3 Layer 3 + Pitfall #19 name as
+    credentialed:
+      - authorization
+      - openai-organization
+      - openai-project
+      - x-api-key
+    """
+    headers = vcr_config.get("filter_headers", [])
+
+    def _has(name: str) -> bool:
+        return any(
+            (isinstance(h, tuple) and h[0] == name) or h == name
+            for h in headers
+        )
+
+    required = ("authorization", "openai-organization", "openai-project", "x-api-key")
+    missing = [h for h in required if not _has(h)]
+    assert not missing, (
+        "Phase 8 TEST-05 / Pitfall #19 / WR-03: vcr_config must redact ALL of "
+        f"{required} before cassette commit. Missing: {missing}. Do not remove these filters."
+    )
```

### Diff 2 — `services/backend/app/seed/conversations.py` (+10 / −4)

```python
-import random
-import time
-import uuid
+import random
+import uuid
```

```python
-    now_unix = int(time.time())
-    user_session = UserSession(
-        conversation_id=conv_id,
-        user_name=recipe.user_name,
-        iat=now_unix,
-        exp=now_unix + 3600,
-    )
+    # WR-02 (Phase 8 gap closure): iat is bound to the conversation's
+    # backdated start time (recipe.started_at), not wall-clock now. PersistRunHooks
+    # currently does not read user_session.iat, but the seeder backdates
+    # Turn.started_at to recipe.started_at; future telemetry that reads
+    # (iat - started_at) for session-age deltas would otherwise see 30-day
+    # offsets on day-1 metrics. exp = iat + 3600 preserves the existing
+    # 1-hour TTL semantic.
+    session_iat = int(recipe.started_at.timestamp())
+    user_session = UserSession(
+        conversation_id=conv_id,
+        user_name=recipe.user_name,
+        iat=session_iat,
+        exp=session_iat + 3600,
+    )
```

## Decisions Made

- **POL-01 / TEST-05 phase posture unchanged.** Both edits are hygiene / defense-in-depth, not new functionality. PersistRunHooks does not currently consult `user_session.iat`; no cassettes have been recorded yet against an environment carrying `OpenAI-Project: proj_...`. Closing WR-02 + WR-03 turns these two future-time-bomb scenarios into non-issues.
- **Removed unused `import time` per Rule 3.** After the WR-02 fix, no `time.X` call sites remain in `services/backend/app/seed/conversations.py` (the docstring matches are `datetime.now(UTC)` strings only). Ruff F401 would fail lint with the import retained. Plan-text guidance "DO NOT remove the `import time` import" was explicitly conditional on the `grep -c "time."` check returning ≥1; the qualifier was false post-edit, so removal applied.
- **WR-04..WR-08 left in place.** Per plan output spec, the remaining REVIEW.md warnings (WR-04 cold-start image-pull error attribution, WR-05 `_run_conversations` usage message, WR-06 mock streamer keyword overlap, WR-07 hardcoded model literals, WR-08 `_StubTool` ABC drift) are explicitly NOT addressed in this plan. They are deferred to a future polish pass or accepted as documented quality debt. Phase 8 verification is now unblocked.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 — Blocking] Removed unused `import time` from services/backend/app/seed/conversations.py**
- **Found during:** Task 2 (WR-02 edit). After replacing the only `time.time()` call with `recipe.started_at.timestamp()`, `import time` became unused.
- **Issue:** Ruff lint (`F` ruleset selected in services/backend/pyproject.toml) emits `F401 unused-import` for `import time`, blocking `make lint-backend`.
- **Fix:** Removed `import time` from the import block.
- **Files modified:** services/backend/app/seed/conversations.py
- **Verification:** `docker compose exec -T backend uv run ruff check --no-cache app/seed/conversations.py` → "All checks passed!"
- **Committed in:** f6dd2b8 (Task 2 commit)
- **Plan-text relationship:** Plan-text said "DO NOT remove the `import time` import" but the very next sentence qualified that with "Confirm with `grep -c \"time.\" services/backend/app/seed/conversations.py` >= 1 before deciding (likely there are other uses)." The post-edit grep finds only docstring matches (`datetime.now(UTC)`) — no `time.X` call sites remain. The conditional carve-out applied.

---

**Total deviations:** 1 auto-fixed (1 Rule 3 blocking)
**Impact on plan:** No scope creep. The deviation is a direct consequence of completing the WR-02 fix (the original `time.time()` call site was the only `time.` user in the module).

## Issues Encountered

- **Mypy 1.20.2 INTERNAL ERROR on `uv run mypy app`.** Verified pre-existing (crashes on baseline `git stash` state too). Out of scope for this plan per executor scope boundary. Recommendation: log to phase-level `deferred-items.md` or open mypy upstream issue — not addressed here.
- **Pytest / Ruff cache permission warnings inside the backend container** (`Permission denied: '/app/.pytest_cache/...'` and `/app/.ruff_cache/...`). Cosmetic; tests and lint succeed via `--no-cache` or by warning-and-continue. Pre-existing infra papercut (likely host-mount overlay-fs interaction); not addressed.
- **Plan-spec arithmetic detail.** The plan-spec's Task 2 acceptance criterion 5 said "All 5 tests in `tests/integration/test_seed_conversations.py` PASS". The current test file contains **6** tests (a `test_turns_table_not_empty` arm was added at some point in Phase 8). All 6 PASS — the spirit of the criterion (no regressions) is fully satisfied; flagged here for traceability.

## Threat Flags

None — both edits narrow the threat surface (more headers redacted; more internally-consistent telemetry timestamps) and introduce no new surface.

## User Setup Required

None — no external service configuration or environment-variable changes.

## Next Phase Readiness

- **Phase 8 verification re-run unblocked.** Both WR-02 and WR-03 should drop out of the `Anti-Patterns Found` table on 08-VERIFICATION.md re-run; only WR-04..WR-08 (deferred per plan spec) remain.
- **No follow-on commitments.** Plan is a pure gap-closure; no Wave-N+1 prerequisites land here.

## Self-Check

Files modified verified to exist and contain expected markers:
- `services/backend/tests/cassettes/conftest.py` — FOUND; `grep -c '"openai-project"'` == 2 ✓; `grep -c 'WR-03'` >= 1 ✓
- `services/backend/app/seed/conversations.py` — FOUND; `grep -c 'recipe.started_at.timestamp'` == 1 ✓; `grep -c 'WR-02'` >= 1 ✓; `grep -c 'iat=now_unix'` == 0 ✓

Commits verified to exist:
- `e872a22` (Task 1) — FOUND in git log
- `f6dd2b8` (Task 2) — FOUND in git log

Test contracts verified:
- `tests/cassettes/` → 2 PASSED, 1 SKIPPED, 0 FAILED (matches baseline shape)
- `tests/integration/test_seed_conversations.py` → 6 PASSED, 0 FAILED (matches baseline shape)
- End-to-end seed (`python -m app.seed.run conversations` with `MOCK_LLM=1`) → exit 0; all 55 conversations upserted; earliest backdated turn ~29 days old

## Self-Check: PASSED

---
*Phase: 08-observability-tooling-containerisation-demo-hardening*
*Plan: 11*
*Completed: 2026-05-18*
