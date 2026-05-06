# Phase 07.2 Deferred Items

Out-of-scope discoveries logged during plan execution per the GSD scope-boundary rule.

## DEF-07.2-04-01 (from plan 04, 2026-05-06)

**Plan acceptance literal mismatch — Phase 7.1 D-Gap5 non-regression check:**

Plan 07.2-04 acceptance specified:
- `grep -cE 'turn_id_var\.set\(None\)' services/backend/app/agents/hooks.py` returns >= 3
- `grep -cE 'Token\.reset' services/backend/app/agents/hooks.py` returns 0

Actual disk state at execution time (from prior work, no plan-04 modifications to hooks.py):
- `turn_id_var.set(None)`: 2 occurrences (lines 338, 548) — NOT 3
- `Token.reset` literal: 3 occurrences — all are docstring (line 39) or comments
  ("was Token.reset()" at lines 338, 548), zero are actual `.reset()` invocations

Semantic intent (no `Token.reset()` invocations remain on the hot path) is satisfied:
both clear sites at 338 and 548 use the new `turn_id_var.set(None)` idiom from
Phase 7.1 plan 04 (commit d2cea72). The literal grep was authored against an older
snapshot. Out-of-scope to fix in plan 04 (no hooks.py edits in this plan).

**Routing:** Owner of `services/backend/app/agents/hooks.py` should re-baseline the
non-regression literal-grep counts in any future plan that asserts them, OR refactor
the docstring/comments at lines 39/338/548 to no longer mention "Token.reset" verbatim
if the literal-grep posture is to remain.

## DEF-07.2-07-01 (from plan 07, 2026-05-06)

**Pre-existing TZ-sensitive failure in `services/admin-frontend/src/lib/__tests__/format.test.ts`:**

Test `formatDateTime > formats ISO Z to HH:mm dd/MM/yyyy` hard-codes the assertion
`expect(formatDateTime("2026-05-05T11:00:00Z")).toBe("11:00 05/05/2026")`, which only
holds when the test runner's local TZ is UTC. On a non-UTC runner (e.g. macOS host
in `Europe/Kyiv` / +03:00) the assertion fails: received "14:00 05/05/2026".

The test file itself comments on this fragility (line 8: "If the test runner is in a
non-UTC TZ, this assertion will need …"). Confirmed pre-existing by `git stash` round-trip
before any plan-07 edits — failure reproduces against the worktree base
(commit 4f95cc2 / before plan 07).

**Out of scope for plan 07** (only chrome/layout files in scope; format.ts not touched).
**Routing:** A future plan that owns `services/admin-frontend/src/lib/format.ts` (or any
date-utils consolidation work) should either pin Vitest to UTC via `process.env.TZ = "UTC"`
in the test setup, or refactor the assertion to use `Date.UTC` constructors that don't
drift with runner TZ.
