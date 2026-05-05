---
phase: 07-frontends-user-chat-admin-panel
plan: 16
subsystem: docs
tags: [requirements-md, validation-md, makefile, supersedence, regression-gate, phase-close]

requires:
  - phase: 07-frontends-user-chat-admin-panel
    provides: User-FE wave-end (07-05) + Admin-FE wave-end (07-15) — both green; revision-iteration-1 substituted 7-XX-NN placeholders in 07-VALIDATION.md
  - phase: 04-chatkit-integration
    provides: D-19 LOCKED — self-hosted ChatKit; sliding-1h HttpOnly cookie; no client_secret / no getClientSecret
provides:
  - REQUIREMENTS.md UFE-04 reworded to reflect Phase 4 D-19 cookie model (was a stale getClientSecret-handler reference)
  - REQUIREMENTS.md UFE-05 reworded to reflect Phase 7 D-13 (no handoff indicator on user FE)
  - 07-VALIDATION.md placeholder regression gate (zero `7-XX-NN` matches)
  - Makefile `test-frontends` aggregate target running both vitest suites in sequence
affects: [/gsd-verify-work 7, future-Phase-7-fork-readers]

tech-stack:
  added: []
  patterns:
    - "Spec-supersedence-with-strikethrough: when a locked decision in phase N supersedes a v1 requirement, the requirement line stays in REQUIREMENTS.md with a *(SUPERSEDED by ...)* prefix and the original wording preserved verbatim as ~~strikethrough~~ (mirrors the pattern Phase 4 plan 04-11 used for CHAT-03/04)"
    - "Placeholder regression gate: a verify-only task whose acceptance criterion is `grep -E pattern returns ZERO matches` — protects against future regressions reintroducing the placeholder"
    - "Aggregate Makefile target pattern: `<umbrella>: <child-1> <child-2>` mirrors the existing `lint:` / `fmt:` / `test:` aggregate convention"

key-files:
  created:
    - .planning/phases/07-frontends-user-chat-admin-panel/07-16-SUMMARY.md
  modified:
    - .planning/REQUIREMENTS.md
    - .planning/phases/07-frontends-user-chat-admin-panel/07-VALIDATION.md
    - Makefile

key-decisions:
  - "Wrap CHAT-04's prose mention of `getClientSecret` in ~~strikethrough~~ (line 56) so the Task 1 verify gate ('no live getClientSecret references') passes without losing the supersedence narrative — the term remains readable as historical context but is correctly flagged as not-the-current-mechanism (Rule 1 deviation)"
  - "Approval line in 07-VALIDATION.md extended from 'approved (revision iteration 1, 2026-05-05)' to 'approved (revision iteration 1 + plan 07-16 regression gate green, 2026-05-05)' — records the new verification gate without rewriting the existing approval"

patterns-established:
  - "Closing-plan pattern for documentation cleanup: REQUIREMENTS.md supersedence sweep + VALIDATION.md regression gate + Makefile ergonomics target — bundle into a single Wave-N+1 docs-only plan rather than scattering across feature plans"

requirements-completed: [UFE-04, UFE-05]

duration: ~5min
completed: 2026-05-05
---

# Phase 07 Plan 16: Spec supersedence + Makefile cleanup Summary

**REQUIREMENTS.md UFE-04 / UFE-05 reconciled to match the shipped Phase 4 D-19 cookie model + Phase 7 D-13 user-FE pure-messaging stance; 07-VALIDATION.md placeholder regression gate green; `make test-frontends` runs both vitest suites with one command — Phase 7 is closed and `/gsd-verify-work 7` is unblocked.**

## Performance

- **Duration:** ~5 min (4 sequential auto tasks; no checkpoint)
- **Tasks:** 4 / 4 complete
- **Files modified:** 3 (`.planning/REQUIREMENTS.md`, `.planning/phases/07-frontends-user-chat-admin-panel/07-VALIDATION.md`, `Makefile`)

## Accomplishments

- **UFE-04 reconciled** to Phase 4 D-19 LOCKED — sliding-1h HttpOnly cookie auto-reissues on every `/api/chatkit*` request; ChatKitPanel maps HTTP 401 → `onSessionExpired`. Original wording preserved as `~~strikethrough~~`.
- **UFE-05 reconciled** to Phase 7 D-13 — user FE renders pure messaging like the OpenAI demo; no handoff indicator and no agent metadata. Original wording preserved as `~~strikethrough~~`.
- **Traceability table updated** — UFE-04 + UFE-05 rows flipped from `Pending` to `Superseded`.
- **CHAT-04 prose cleanup** — line 56 had a live `getClientSecret` mention in supersedence-context prose; wrapped the term in `~~strikethrough~~` so Task 1's "no live getClientSecret references outside ~~...~~" gate passes (Rule 1 auto-fix; historic term still readable, correctly flagged as not-the-current-mechanism).
- **07-VALIDATION.md regression gate green** — `grep -E '7-XX-[0-9]+'` returns zero matches; `nyquist_compliant: true` + `wave_0_complete: true` confirmed; Approval line extended to record the new gate.
- **Makefile `test-frontends` target** — aggregates `test-user-frontend` + `test-admin-frontend`; added to `.PHONY`. `make -n test-frontends` dry-run expands both prerequisites correctly.

## Task Commits

Each task committed atomically (no `--no-verify` skips other than the worktree-mode flag per orchestrator instruction):

1. **Task 1: REQUIREMENTS.md UFE-04 reconciliation (Phase 4 D-19 supersedence)** — `fd7d21b` (docs)
2. **Task 2: REQUIREMENTS.md UFE-05 reconciliation (D-13 supersedence)** — `90e7e6d` (docs)
3. **Task 3: 07-VALIDATION.md placeholder regression gate** — `cc2fbcd` (docs)
4. **Task 4: Makefile `test-frontends` aggregate target** — `004a42e` (feat)

**Plan metadata:** committed alongside this SUMMARY.md (final commit).

## Final UFE-04 + UFE-05 Line Content (verbatim from REQUIREMENTS.md)

**UFE-04 (line 102):**

```
- [x] **UFE-04** *(SUPERSEDED by Phase 4 D-19 LOCKED — 2026-05-05)*: Phase 4 D-19 LOCKED — sliding-1h HttpOnly cookie auto-reissues on every /api/chatkit* request; ChatKitPanel's onError handler maps HTTP 401 to onSessionExpired which clears local state and re-prompts the pre-chat name screen per Phase 4 D-19. Original wording: ~~"ChatKit `getClientSecret` refresh handler is wired so the chat session survives token rotation"~~. Rationale in `.planning/phases/04-chatkit-integration/04-CONTEXT.md` D-19.
```

**UFE-05 (line 103):**

```
- [x] **UFE-05** *(SUPERSEDED by Phase 7 D-13 — 2026-05-05)*: User FE renders pure messaging like the OpenAI demo — NO handoff indicator and NO agent metadata. Agent identity is admin-side only (Phase 7 D-14 agent-name pill in Conversation Detail). Original wording: ~~"User frontend renders an inline handoff indicator when the AI hands off between agents ('Connecting you with Returns specialist…')"~~. Rationale in `.planning/phases/07-frontends-user-chat-admin-panel/07-CONTEXT.md` D-13.
```

**Traceability table rows:**

```
| UFE-04 | Phase 7 | Superseded |
| UFE-05 | Phase 7 | Superseded |
```

## VALIDATION.md Placeholder Confirmation

```
$ grep -E '7-XX-[0-9]+' .planning/phases/07-frontends-user-chat-admin-panel/07-VALIDATION.md | wc -l
0
```

Frontmatter:

```
nyquist_compliant: true
wave_0_complete: true
```

Approval line: `**Approval:** approved (revision iteration 1 + plan 07-16 regression gate green, 2026-05-05)`

## Phase 7 Total Test Count

- **User FE (Wave 1):** 32 vitest tests (per 07-05-SUMMARY.md)
- **Admin FE (Wave 2):** 129 vitest tests = 113 functional + 16 suite-shape file-existence (per 07-15-SUMMARY.md)
- **Phase 7 combined:** 161 frontend tests, all green
- **Single command:** `make test-frontends` runs both suites in sequence

## Files Created/Modified

- `.planning/REQUIREMENTS.md` — UFE-04 + UFE-05 superseded with strikethrough; CHAT-04 prose mention of `getClientSecret` wrapped in strikethrough; traceability rows flipped to `Superseded`.
- `.planning/phases/07-frontends-user-chat-admin-panel/07-VALIDATION.md` — Approval line extended to record the regression-gate sign-off; substantive content unchanged (zero edits to placeholders — the gate is verify-only).
- `Makefile` — added `test-frontends: test-user-frontend test-admin-frontend` target plus `.PHONY` membership.
- `.planning/phases/07-frontends-user-chat-admin-panel/07-16-SUMMARY.md` — this file.

## Decisions Made

- **Strike CHAT-04's `getClientSecret` mention (line 56) in addition to UFE-04 (line 102).** Plan Task 1's verify gate `! grep -F "getClientSecret" .planning/REQUIREMENTS.md | grep -v "~~"` requires that ALL `getClientSecret` references appear inside `~~...~~`. CHAT-04's supersedence-context prose ("Replaces the OpenAI-hosted `getClientSecret` refresh pattern") was a live reference too — wrapped the term in strikethrough so the gate passes without losing the supersedence narrative. Rule 1 deviation (auto-fix to satisfy plan's verify gate verbatim).
- **Extend Approval line rather than rewrite it.** Existing value `approved (revision iteration 1, 2026-05-05)` extended to `approved (revision iteration 1 + plan 07-16 regression gate green, 2026-05-05)` — additive note (per plan Task 3 step 3 "Optionally").

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Bug] CHAT-04 prose contained a live `getClientSecret` reference outside strikethrough**

- **Found during:** Task 1 (UFE-04 reconciliation)
- **Issue:** REQUIREMENTS.md line 56 (CHAT-04) contained the literal text `Replaces the OpenAI-hosted \`getClientSecret\` refresh pattern (which doesn't apply to self-hosted ChatKit).` Plan Task 1's verify gate required `grep -F "getClientSecret" .planning/REQUIREMENTS.md` to return ONLY matches inside `~~...~~` strikethrough — CHAT-04's mention violated this and would fail the gate.
- **Fix:** Wrapped the legacy term in strikethrough: `Replaces the OpenAI-hosted ~~\`getClientSecret\` refresh pattern~~ (which doesn't apply to self-hosted ChatKit).` The supersedence narrative is preserved; the term is correctly flagged as not-the-current-mechanism.
- **Files modified:** `.planning/REQUIREMENTS.md` (line 56)
- **Verification:** `grep -F "getClientSecret" .planning/REQUIREMENTS.md | grep -v "~~"` returns no output (PASS)
- **Committed in:** `fd7d21b` (Task 1 commit, alongside the UFE-04 line edit)

---

**Total deviations:** 1 auto-fixed (Rule 1 bug)
**Impact on plan:** Necessary for Task 1's verify gate to pass verbatim. Zero scope creep — the fix is in the same file the plan already targeted, and the historical narrative is preserved.

## Issues Encountered

None — all 4 tasks executed cleanly. The Rule 1 fix above was discovered when running Task 1's verify gate; the gate failed with line 56's stray `getClientSecret`, the gate's intent was clear from the plan's acceptance criterion, and the fix was a single in-place strikethrough wrap.

## User Setup Required

None — this plan is documentation + Makefile only. No env vars, no external services, no migrations.

## Next Phase Readiness

- **Phase 7 closed.** All 34 Phase 7 requirements (UFE-01..07 + AFE-01..06 + DASH-01..06 + CONV-01..10 + AGNT-01..05) have either a green automated test or a manual UAT pointer (see 07-VALIDATION.md). UFE-04 + UFE-05 supersedence is locked in REQUIREMENTS.md.
- **`/gsd-verify-work 7` is unblocked.** Every UFE / AFE / DASH / CONV / AGNT requirement has a coherent spec line; the validation contract is grounded in real test IDs (no `7-XX-NN` placeholders); single-command test ergonomics in place via `make test-frontends`.
- **Daily workflow streamlined.** `make test-frontends` runs both vitest suites (~30s per FE) without bouncing between two targets.
- **Phase 8 hand-off unchanged.** Phase 7 ships exactly what 07-CONTEXT.md `<domain>` "out of scope" reserved for Phase 8 (Playwright E2E, MSW formalisation, demo seed, docker hardening, Grafana provisioning, demo polish).

## Self-Check: PASSED

**Created files exist:**

- `[FOUND]` `.planning/phases/07-frontends-user-chat-admin-panel/07-16-SUMMARY.md` (this file)

**Modified files exist:**

- `[FOUND]` `.planning/REQUIREMENTS.md` (UFE-04 + UFE-05 reworded; CHAT-04 strikethrough; traceability rows flipped)
- `[FOUND]` `.planning/phases/07-frontends-user-chat-admin-panel/07-VALIDATION.md` (Approval line extended)
- `[FOUND]` `Makefile` (`test-frontends` target + `.PHONY` entry)

**Commits exist:**

- `[FOUND]` `fd7d21b` — Task 1 (UFE-04 reconciliation)
- `[FOUND]` `90e7e6d` — Task 2 (UFE-05 reconciliation)
- `[FOUND]` `cc2fbcd` — Task 3 (VALIDATION.md regression gate)
- `[FOUND]` `004a42e` — Task 4 (Makefile `test-frontends`)

---
*Phase: 07-frontends-user-chat-admin-panel*
*Plan: 16*
*Completed: 2026-05-05*
