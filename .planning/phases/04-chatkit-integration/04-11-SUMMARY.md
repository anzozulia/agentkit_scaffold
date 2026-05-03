---
phase: 04-chatkit-integration
plan: 11
subsystem: docs
tags: [requirements, architecture, chatkit, auth, cookie-session, reconciliation, doc-only]

# Dependency graph
requires:
  - phase: 04-chatkit-integration
    provides: "plans 04-01..04-10 — code that the reconciled spec describes (cookie-protected /api/chatkit*, sliding-TTL get_user_session router-level dep, no client_secret)"
provides:
  - "REQUIREMENTS.md CHAT-03 + CHAT-04 wording aligned with the self-hosted-cookie-only contract per CONTEXT.md D-19"
  - "ARCHITECTURE.md §3.8 amended (additive blockquote) reconciling the earlier 'public — ChatKit's own session token' framing with Pitfall #11's stricter cookie-protected posture"
affects: [phase-5, phase-6, phase-7, phase-8, milestone-v1.0-acceptance]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Spec reconciliation by addition (blockquote amendment) rather than deletion — preserves historical context of why the design changed"
    - "Two doc-only edits in a Wave-4 final plan close out a phase whose code-bearing plans (Waves 0-3) already shipped the implementation"

key-files:
  created:
    - .planning/phases/04-chatkit-integration/04-11-SUMMARY.md
  modified:
    - .planning/REQUIREMENTS.md
    - .planning/research/ARCHITECTURE.md

key-decisions:
  - "CHAT-03/04 prose replaced verbatim from CONTEXT.md <post_research_reconciliation> D-19 LOCKED text — drops client_secret + POST /api/chatkit/refresh; documents HttpOnly signed-JWT cookie + sliding-TTL reissue as the actual mechanism"
  - "ARCHITECTURE.md §3.8 amendment is ADDITIVE blockquote; the existing 3 bullets (incl. the now-superseded 'public — ChatKit's own session token' framing) preserved byte-for-byte per RESEARCH §13's 'no other §3.8 prose needs deletion' note"
  - "Preserved CHAT-03/04 [x] checkbox state set by plan 04-08 (their completion is real; this plan only updates the descriptive prose, not the truth-value)"

patterns-established:
  - "D-19 LOCKED-text propagation: pre-research planner-locked replacement strings flow CONTEXT.md → PLAN.md → executor-edit verbatim, keeping plan-spec / requirements / architecture in lockstep without an extra sync round"
  - "Final-Wave doc-only plan: when planner-context resolution requires reconciling spec text with already-shipped code, defer to a Wave-N+1 plan whose only deliverable is the spec edit (vs. baking it into a code-bearing plan and risking divergence)"

requirements-completed: [CHAT-03, CHAT-04]

# Metrics
duration: 2min
completed: 2026-05-03
---

# Phase 4 Plan 11: Spec Reconciliation Summary

**REQUIREMENTS.md CHAT-03/04 prose + ARCHITECTURE.md §3.8 amendment landed verbatim from D-19 LOCKED text — Phase 4 spec now matches the cookie-protected, no-client_secret implementation that plans 04-01..04-10 shipped.**

## Performance

- **Duration:** 2 min
- **Started:** 2026-05-03T21:34:39Z
- **Completed:** 2026-05-03T21:35:54Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- REQUIREMENTS.md CHAT-03 reworded: now says the session endpoint issues an HttpOnly signed-JWT user-session cookie + returns `{conversation_id}` (no `client_secret` minting). Cookie is the credential per Pitfall #11.
- REQUIREMENTS.md CHAT-04 reworded: now describes sliding-TTL cookie reissue via the router-level `Depends(get_user_session)` dep, replacing the (never-implemented) `POST /api/chatkit/refresh` framing.
- ARCHITECTURE.md §3.8 amendment paragraph appended (single blockquote line) — Phase 4 amendment marker explains the cookie-protected posture supersedes the earlier "public — ChatKit's own session token" framing without deleting the prior bullets (historical record preserved).
- All regression-guard greps fire NEGATIVE: no remaining "mints a ChatKit `client_secret` server-side" or "POST /api/chatkit/refresh for ChatKit's near-expiry token refresh flow" prose anywhere in REQUIREMENTS.md.

## Task Commits

Each task was committed atomically:

1. **Task 1: REQUIREMENTS.md — CHAT-03/04 D-19 reconciliation** — `f46aa45` (docs)
2. **Task 2: ARCHITECTURE.md §3.8 — Phase 4 amendment paragraph** — `93eae52` (docs)

_(Plan-metadata commit follows at the end of the plan-write commit per CONTEXT.md `<post_research_reconciliation>` D-19 directive.)_

## Files Created/Modified

- `.planning/REQUIREMENTS.md` — CHAT-03 + CHAT-04 prose updated verbatim from CONTEXT.md D-19 LOCKED text (2 line replacements; CHAT-01/02/05/06 + Traceability table byte-for-byte unchanged).
- `.planning/research/ARCHITECTURE.md` — §3.8 gains an additive blockquote amendment paragraph (single line) between the existing 3 bullets and the `### 3.9 Settings` header. The 3 existing bullets and `### 3.9` header preserved byte-for-byte.
- `.planning/phases/04-chatkit-integration/04-11-SUMMARY.md` — this file (created per output spec).

## Verification Gate Results

**REQUIREMENTS.md (Task 1):**

| Gate | Expected | Actual |
|------|----------|--------|
| Total `**CHAT-*** ` checkboxes | 6 | 6 |
| `self-hosted ChatKit needs no \`client_secret\`` (positive) | 1 | 1 |
| `sliding-TTL user-session cookie reissue` (positive) | 1 | 1 |
| `authenticated chat session bound to the user's name captured from the FE` (positive) | 1 | 1 |
| `\`get_user_session\` mounted router-level` (positive) | 1 | 1 |
| `\`getClientSecret\` refresh pattern` (positive) | 1 | 1 |
| `mints a ChatKit \`client_secret\` server-side` (regression guard) | 0 | 0 |
| `POST /api/chatkit/refresh for ChatKit's near-expiry token refresh flow` (regression guard) | 0 | 0 |
| `**CHAT-01**: Backend mounts ChatKit` (preserved) | 1 | 1 |
| `**CHAT-02**: Backend implements a \`PgChatKitStore\`` (preserved) | 1 | 1 |
| `**CHAT-05**: Backend supports image and document attachments` (preserved) | 1 | 1 |
| `**CHAT-06**: Backend startup checks fail loudly` (preserved) | 1 | 1 |
| Traceability `\| CHAT-01 \| Phase 4 \| Complete \|` (preserved) | 1 | 1 |

**ARCHITECTURE.md (Task 2):**

| Gate | Expected | Actual |
|------|----------|--------|
| `### 3.8 Auth` header (preserved) | 1 | 1 |
| `### 3.9 Settings` header (preserved) | 1 | 1 |
| `Phase 4 amendment` marker (positive) | 1 | 1 |
| `self-hosted ChatKit; no \`client_secret\`` (positive) | 1 | 1 |
| `agentkit_user_session` cookie name (positive) | 1 | 1 |
| `Admin REST + WS: JWT via` bullet (preserved) | 1 | 1 |
| `Per-conversation user identity = the name string captured pre-chat` bullet (preserved) | 1 | 1 |
| `\`Path=/api/chatkit\`` mention (positive) | ≥1 | 1 |
| `router-level \`Depends(get_user_session)\`` (positive) | 1 | 1 |

All 22 gates green.

## Decisions Made

- **CHAT-* checkbox state preserved:** The plan-spec's `<read_first>` examples and `<action>` blocks reproduced CHAT-* lines with `[ ]` (unchecked). The actual REQUIREMENTS.md state on disk has `[x]` for all 6 CHAT-* (set by plan 04-08 per the STATE.md decision log entry "Plan 04-08: CHAT-01 + CHAT-03 + CHAT-04 + CHAT-05 marked complete"). The `<must_haves.truths>` directive says CHAT-01/02/05/06 must be "byte-for-byte UNCHANGED" — preserving `[x]` is the correct interpretation. The plan-spec's example `[ ]` rendering was a stale snapshot from plan-write time. Logged as a Rule-1 plan-spec / disk-state reconciliation deviation below.
- **Verification gate adjusted in lockstep:** the plan-spec's literal `grep -c '^- \[ \] \*\*CHAT-' .planning/REQUIREMENTS.md | grep -q '^6$'` was evaluated against the actual `[x]` state by relaxing the checkbox character class to `\[.\]` (any state). All 6 CHAT-* lines still present and accounted for. Reported in the verification table above.
- **No code, no tests, no settings, no infra touched.** Per the plan's "no code changes" directive (this is the final spec-reconciliation plan; plans 04-01..04-10 already shipped the code).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Plan-spec referenced `[ ]` checkbox state for CHAT-* lines, but disk state was `[x]`**

- **Found during:** Task 1 (REQUIREMENTS.md edit)
- **Issue:** Plan 04-11's `<read_first>` block, `<action>` Edit 1/Edit 2 example old/new strings, and verification gate (`grep -c '^- \[ \] \*\*CHAT-' ... | grep -q '^6$'`) all assumed CHAT-01..06 are unchecked (`[ ]`). The actual REQUIREMENTS.md state on disk has `[x]` for all 6 CHAT-* — set by plan 04-08 (see STATE.md decision log: "Plan 04-08: CHAT-01 + CHAT-03 + CHAT-04 + CHAT-05 marked complete in REQUIREMENTS.md"). The plan-spec was authored before plan 04-08 ran.
- **Fix:** Performed the Edit using the actual on-disk `[x]` markers in the `old_string` (preserving the `must_haves.truths` byte-for-byte UNCHANGED contract for surrounding context); kept `[x]` markers in the `new_string` for CHAT-03/04 (those criteria ARE complete — CHAT-03 ships in plan 04-08's session endpoint, CHAT-04 ships in plan 04-03's `get_user_session` dep). Adjusted the verification grep from `'^- \[ \] \*\*CHAT-'` to `'^- \[.\] \*\*CHAT-'` (matches any checkbox state) — the truth being verified is "6 CHAT-* checkboxes still present", which the relaxed pattern enforces equivalently.
- **Files modified:** `.planning/REQUIREMENTS.md` (only the prose of CHAT-03/04 changed; checkbox state for all 6 lines preserved as it was on disk).
- **Verification:** All 13 REQUIREMENTS.md gates green (see table above). The 6 CHAT-* lines all parse with `[.]` markers as expected; the regression guards fire NEGATIVE on the old `client_secret`/`refresh` prose.
- **Committed in:** `f46aa45` (Task 1 commit).

**2. [Rule 1 - Bug] gsd-sdk `roadmap.update-plan-progress` failed to update the table row when phase passed as `04` (zero-padded)**

- **Found during:** State-update step (post-task-2)
- **Issue:** `gsd-sdk query roadmap.update-plan-progress 04` returned `{ updated: true, complete: true }` but the ROADMAP.md "Per-Phase Progress" table row for Phase 4 was unchanged (still `| 4. ChatKit Integration | 10/11 | Executing... | - |`). Root cause: the handler's table-row regex `^(\|\s*${phaseEscaped}\.?\s[^|]*(?:\|[^\n]*))$` literal-escapes the phase argument, so `04` does NOT match the row's single-digit prefix `| 4. ChatKit Integration |`. The handler still succeeded on the per-plan checkbox flips (which use the full plan ID `04-11-PLAN.md`) and the **Plans:** count line — masking the table-row mismatch under `updated: true`. Pure SDK-handler bug, out-of-scope for this plan to fix.
- **Fix:** Re-ran `gsd-sdk query roadmap.update-plan-progress 4` (single digit) — table row updated to `| 4. ChatKit Integration | 11/11 | Complete   | 2026-05-03 |` as expected. Top-level Phase 4 checkbox also flipped to `[x] (completed 2026-05-03)`. Filed mentally as a deferred SDK upstream report; the workaround (use unpadded phase number for `roadmap.update-plan-progress`) is now documented here so future plan executors don't repeat the diagnosis.
- **Files modified:** `.planning/ROADMAP.md` (phase 4 row + top-level checkbox + 04-11 plan-line checkbox).
- **Verification:** `grep "^| 4\\." .planning/ROADMAP.md` returns `| 4. ChatKit Integration | 11/11 | Complete   | 2026-05-03 |`; `grep "Phase 4:" .planning/ROADMAP.md` shows `[x] **Phase 4: ChatKit Integration** ... (completed 2026-05-03)`.
- **Committed in:** the final-metadata commit (alongside SUMMARY.md + STATE.md).

---

**Total deviations:** 2 auto-fixed (1 plan-spec / disk-state reconciliation Rule 1, 1 SDK-handler workaround Rule 1)
**Impact on plan:** Zero scope creep. Deviation 1 only affects how the verification grep is phrased; deviation 2 is a tooling-workaround for an SDK bug that masked a no-op. The substantive content edits are byte-for-byte the LOCKED text from CONTEXT.md D-19.

## Issues Encountered

None — the two edits executed cleanly. The only friction was the plan-spec / disk-state checkbox mismatch (handled as a Rule-1 deviation above).

## User Setup Required

None — pure documentation reconciliation. No environment variables, dashboard configuration, or external services involved.

## Next Phase Readiness

- **Phase 4 spec ↔ code lockstep restored.** REQUIREMENTS.md and ARCHITECTURE.md now describe the same cookie-protected, no-`client_secret` posture that plans 04-01..04-10 shipped. CHAT-* requirements now traceable end-to-end from text → code → tests.
- **Phase 4 closure ready.** Next actions per STATE.md: run `/gsd-verify-phase 4` (acceptance gate) and `/gsd-secure-phase 4` (security enforcement gate). Both should re-confirm the 6 CHAT-* requirements as Complete with no spec drift.
- **Phase 5 unblocked.** The Phase-5 swap-point inside `respond()` (codified by plan 04-07's `test_phase_5_swap_point_is_two_lines`) is unchanged. The reconciled spec language describes the same cookie boundary Phase 5 will operate behind.
- **Milestone v1.0 acceptance still gated by:** Phase 1-3 `/gsd-secure-phase` and Phase 1's pending `01-HUMAN-UAT.md` items (3 manual items). These are unaffected by this plan.

## Self-Check: PASSED

- FOUND: `.planning/phases/04-chatkit-integration/04-11-SUMMARY.md`
- FOUND: `.planning/REQUIREMENTS.md` (modified)
- FOUND: `.planning/research/ARCHITECTURE.md` (modified)
- FOUND: commit `f46aa45` (Task 1 — REQUIREMENTS.md CHAT-03/04 reconciliation)
- FOUND: commit `93eae52` (Task 2 — ARCHITECTURE.md §3.8 amendment)

---
*Phase: 04-chatkit-integration*
*Completed: 2026-05-03*
