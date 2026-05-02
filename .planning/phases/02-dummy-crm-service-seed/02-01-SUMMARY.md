---
phase: 02-dummy-crm-service-seed
plan: 01
subsystem: docs
tags: [requirements, roadmap, planning, spec-edits, crib-correction]

# Dependency graph
requires:
  - phase: 02-dummy-crm-service-seed
    provides: "Phase 2 context and research artifacts (CONTEXT.md crib table, RESEARCH.md Deltas 3/4/5)"
provides:
  - "REQUIREMENTS.md with CRM-06 removed and AI-03 reworded (no 'faqs')"
  - "ROADMAP.md Phase 2 goal/SC2/SC4/Requirements list reworded; Phase 5 indirectly clean via REQUIREMENTS.md"
  - "CONTEXT.md crib table corrected for price (string-with-suffix), stock_status (descriptive string + phrase-match), image (chained extension safe)"
affects: [02-08-parser, 02-11-verification, 03-backend-foundations, 05-multi-agent-ai]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Wave 0 spec-edits-before-code: source-of-truth planning docs are calcified before any executable artifact references them, so the requirement-coverage gate at Plan 11 cannot flag a removed requirement as unimplemented"
    - "Crib-table provenance comments: a single-line '> **Crib correction (DATE):**' note above the corrected table cites the verification source, so downstream executors see the why not just the what"

key-files:
  created: []
  modified:
    - .planning/REQUIREMENTS.md
    - .planning/ROADMAP.md
    - .planning/phases/02-dummy-crm-service-seed/02-CONTEXT.md

key-decisions:
  - "CRM-06 (/faqs endpoint) removed entirely — Returns/Cancel agent will ground policy answers via system-prompt instructions, admin-editable in Phase 7 AGNT-03"
  - "ROADMAP Phase 2 SC2 corrected to D-01 URL shape (/api/{resource} plural on internal port 8000) — locks the Phase 5 tool-URL contract"
  - "ROADMAP Phase 2 SC4 replaced (was FAQ-specific) with the make refresh-catalog fixture-commit guarantee that asserts what Phase 2 actually delivers"
  - "Crib table corrected per RESEARCH live-API verification: price/discount are strings with ' грн' suffix (regex-extract digits), stock_status is descriptive (phrase-match), image URLs may have chained extensions like .jpg.png (use Path().suffix.lower() for the FINAL extension)"

patterns-established:
  - "Spec-edits Wave 0: any user-directed source-of-truth change is a separate plan that lands BEFORE the implementation plans for that phase"
  - "Verify-as-negative-grep on docs: remove-an-item edits use ! grep ... assertions in their <verify> block so partial deletions fail the gate"
  - "Plan-listing self-consistency: when a removal also appears in the plan-listing line of ROADMAP itself (e.g. '02-01-PLAN.md — remove CRM-06 (/faqs) ...'), that line must be reworded too so the verify gate holds"

requirements-completed: [CRM-06]

# Metrics
duration: 2min
completed: 2026-05-02
---

# Phase 2 Plan 01: Spec edits — remove CRM-06, reword AI-03, correct crib table

**REQUIREMENTS.md drops CRM-06 (/faqs) and reworded AI-03 (no faqs); ROADMAP.md Phase 2 reworded (goal/SC2/SC4/Requirements/plan-listing); CONTEXT.md crib table corrected per live-API verification (price as string-with-suffix, stock_status as descriptive phrase-match, image with chained-extension note).**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-05-02T19:51:17Z (Task 1 commit timestamp)
- **Completed:** 2026-05-02T19:52:52Z (Task 3 commit timestamp)
- **Tasks:** 3
- **Files modified:** 3 (1 commit each)

## Accomplishments

- **CRM-06 fully removed** from REQUIREMENTS.md (bullet, traceability row, Phase 2 distribution count 8→7, coverage block 114→113); AI-03 reworded so "faqs" never appears
- **ROADMAP Phase 2 reworded** end-to-end: short summary, Goal sentence, Requirements list, SC2 (now references D-01 URL shape `/api/products`, `/api/orders/{id}`, `/api/returns/{id}`, `/api/customers/{id}` on internal port 8000), SC4 (now references the `make refresh-catalog` fixture-commit guarantee), and the plan-listing line for 02-01-PLAN.md (dropped "(/faqs)" parenthetical so the negative-grep verify gate holds)
- **CONTEXT.md crib table corrected** per RESEARCH §"Adapted Parser" Deltas 3/4/5 with provenance comment: `price` and `discount` are strings with " грн" suffix that need regex extraction (was incorrectly listed as numbers to multiply); `stock_status` is descriptive ("2-3 Days", "In Stock", "Out of Stock") with phrase-match heuristic (was incorrectly listed as the literal string "in_stock"); `image` URLs may have chained extensions like `.jpg.png` and must be parsed via `Path(urlparse(url).path).suffix.lower()` for the FINAL extension (was previously underspecified)

## Task Commits

Each task was committed atomically with `--no-verify` (parallel-executor convention):

1. **Task 1: Edit REQUIREMENTS.md to delete CRM-06 and reword AI-03** — `4aafac2` (docs)
2. **Task 2: Edit ROADMAP.md to drop /faqs / FAQs from Phase 2 + plan-listing** — `458bc88` (docs)
3. **Task 3: Correct CONTEXT.md crib table per RESEARCH live-API verification** — `5ef0d22` (docs)

## Files Created/Modified

- `.planning/REQUIREMENTS.md` — Deleted CRM-06 bullet (line was 28); reworded AI-03 (line was 65); deleted CRM-06 traceability row; updated Phase 2 distribution count (8→7); updated coverage totals (114→113)
- `.planning/ROADMAP.md` — Reworded Phase 2 short summary (line 18), Goal (48), Requirements list (50), SC2 (53), SC4 (55), and the plan-listing line for 02-01-PLAN.md (58) — all six edits drop FAQs / faqs / /faqs references
- `.planning/phases/02-dummy-crm-service-seed/02-CONTEXT.md` — Added a `> **Crib correction (2026-05-02):**` provenance comment above the crib table; rewrote four rows (`price`, `discount`, `image`, `stock_status`) with the live-API-verified field shapes

## Decisions Made

- **Edit 6 of Task 2 (line 58 plan-listing reword)** — The plan's stated `<verify>` step is `! grep -i 'faqs\|/faqs' .planning/ROADMAP.md` (zero matches). The plan-listing line for 02-01-PLAN.md itself contained "(/faqs)" — without rewording, the verify gate would fail. Reworded to drop the parenthetical, preserving the description's meaning. Plan Task 2 explicitly anticipated this: "search ROADMAP for any remaining lowercase `faqs` string ... and reword any remaining match." So this is plan-instructed, not a deviation.
- **Phase 5 §AI-03 in ROADMAP** — verified that the ROADMAP Phase 5 block does NOT contain "faqs" outside of the Requirements list (which references AI-03 by ID, not by content). The AI-03 content lives in REQUIREMENTS.md and was already reworded in Task 1, so no Phase 5 ROADMAP edit was needed beyond what Task 2 already covered.
- **No edit to other Phase 5 references** — the plan's Edit 6 hint says "verify with `grep -i 'faqs' .planning/ROADMAP.md` after Edits 1-5 and reword any remaining match." Only line 58 remained; reworded. No other Phase 5 lines required editing.

## Deviations from Plan

None — plan executed exactly as written. The plan-listing line edit (Edit 6 of Task 2) was explicitly anticipated by the plan's instructions ("search ROADMAP for any remaining lowercase `faqs` string ... and reword any remaining match"), so it counts as plan-instructed work, not a deviation.

## Issues Encountered

None.

## User Setup Required

None — no external service configuration required for this plan.

## Next Phase Readiness

- **Plan 02-08 (parser)** — the crib correction is in place. The executor will read the corrected `price`/`discount`/`image`/`stock_status` rows directly without needing to consult RESEARCH §Deltas 3/4/5. The provenance comment cites the source so the executor can verify if needed.
- **Plan 02-11 (verification)** — the requirement-coverage gate scanning REQUIREMENTS.md will see no CRM-06 row and will not flag a removed requirement as unimplemented. The Phase 2 distribution count (7) and coverage total (113) are internally consistent.
- **Phase 5 (multi-agent AI)** — AI-03 in REQUIREMENTS.md and the ROADMAP Phase 5 block are consistent: Returns/Cancel agent grounds policy answers via its system-prompt instructions (admin-editable in Phase 7 AGNT-03), no `/faqs` tool dependency.
- **No blockers carried forward.**

## Self-Check: PASSED

All claims verified:

- [x] `.planning/REQUIREMENTS.md` exists, contains AI-03 reworded with no "faqs", no CRM-06 bullet/traceability row, Phase 2 count 7, coverage 113.
- [x] `.planning/ROADMAP.md` exists, no `faqs|/faqs|FAQs` matches anywhere; Phase 2 Requirements list reads `CRM-01, CRM-02, CRM-03, CRM-04, CRM-05, CRM-07, CRM-08`; SC2 references `crm:8000/api/products`; SC4 references `make refresh-catalog`.
- [x] `.planning/phases/02-dummy-crm-service-seed/02-CONTEXT.md` exists, has the `> **Crib correction (2026-05-02):**` comment, and the four corrected rows (price/discount/image/stock_status).
- [x] Commits `4aafac2` (Task 1), `458bc88` (Task 2), `5ef0d22` (Task 3) exist in `git log --all`.
- [x] Each task commit modifies exactly one file; no collateral changes elsewhere.

---
*Phase: 02-dummy-crm-service-seed*
*Plan: 01*
*Completed: 2026-05-02*
