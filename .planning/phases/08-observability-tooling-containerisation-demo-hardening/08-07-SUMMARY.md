---
phase: 08-observability-tooling-containerisation-demo-hardening
plan: 07
subsystem: docs
tags: [phase-8, docs, fork-checklist, demo-narrative, deviations, llm-mocking, grafana]

# Dependency graph
requires:
  - phase: 08-01
    provides: BEND-08 MOCK_LLM prod-secret extension + `make sync-deps` Make target + alembic bind-mount
  - phase: 08-02
    provides: committed `infra/grafana/dashboards/agentkit-overview.json` + Prometheus retention defaults
  - phase: 08-03
    provides: `services/backend/app/mock_llm/` deterministic-pacing fake + 7 MockScenario constants
  - phase: 08-04
    provides: 55-conversation seed with planted outliers (index 4 cancel-nonexistent, 7 long, 12 attachment, 17 slow, 23 return, 31-34 weekend)
  - phase: 08-05
    provides: `services/backend/tests/cassettes/` redaction-enforced cassette layer (3 sentinel tests)
  - phase: 08-06
    provides: `e2e/` Playwright project (`make e2e` target + 3 deviation tests)
provides:
  - FORK_CHECKLIST.md with zero TODO markers + §6 Grafana / ops dashboard section
  - docs/DEMO.md — 5-scene sales-engineer walkthrough (Ukrainian mono-agent + multi-agent fork callout)
  - docs/DOCKER-TROUBLESHOOTING.md — both D-04 papercuts documented
  - docs/DEMO-DEVIATIONS.md — 2 codified + 5 manual deviation scenarios (Pitfall #16 mitigation)
  - docs/testing/llm-mocking.md §5-§8 — canonical layered-strategy doc (MOCK_LLM, cassettes, Playwright, L1-L4 summary)
affects: [08-08 (smoke test verifies these docs link to working artifacts), milestone-v1.0, all commercial forks]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Sales-narrative doc structure: 5 timed scenes (~30-60s each), present-tense, told-audience callout blocks for sales engineers"
    - "Past-tense blockquote pattern for TODO resolution (Phase 1 → Phase 8 lifecycle)"
    - "Two-axis deviations checklist: codified (Playwright) vs manual (operator-driven), with explicit cross-references"

key-files:
  created:
    - docs/DEMO.md
    - docs/DOCKER-TROUBLESHOOTING.md
    - docs/DEMO-DEVIATIONS.md
  modified:
    - FORK_CHECKLIST.md
    - docs/testing/llm-mocking.md

key-decisions:
  - "Admin frontend has no `tailwind.config.*` file — Tailwind v4 uses CSS-based config; FORK_CHECKLIST §5 theme-token list updated to reflect this (admin FE tokens live entirely in `services/admin-frontend/src/index.css`)"
  - "FORK_CHECKLIST §6 Grafana retention adjustment notes a `--storage.tsdb.retention.time=7d` Prometheus flag; forks needing longer history adjust the compose command line + set a matching `PROMETHEUS_RETENTION` env var"
  - "DEMO.md addresses sales engineers in present tense with verbatim audience callouts as blockquotes; ~3-5 min total spoken pace; commercial-fork multi-agent enablement called out twice (Scene 4 + the demo persona blockquote at the top)"
  - "DEMO-DEVIATIONS first 2 items cross-reference `e2e/test_deviation_*.py` files Plan 06 ships; remaining 5 are manual operator walkthroughs (Pitfall #16 contract)"
  - "llm-mocking.md §5-§8 inserted BEFORE the Phase 8 Wave 0 Probes section (line 93 in pre-Plan-07 state) so the probe section stays as the terminal addendum it was committed as in Plan 01"

patterns-established:
  - "Pattern: sales-narrative docs use present tense + audience-facing blockquote callouts (Scene 1-5 in DEMO.md)"
  - "Pattern: troubleshooting docs structure each issue as Symptom / Cause / Fix / Workaround quadrant (DOCKER-TROUBLESHOOTING.md Papercuts #1 + #2)"
  - "Pattern: deviation checklists split into Codified (E2E-test-backed) vs Manual (operator-driven) sections (DEMO-DEVIATIONS.md)"
  - "Pattern: layered-strategy summary tables enumerate L1-L4 with Where / When / Why columns (llm-mocking.md §8)"

requirements-completed: [POL-05, TEST-05]

# Metrics
duration: 4min
completed: 2026-05-18
---

# Phase 8 Plan 07: POL-05 Documentation Finalisation Summary

**FORK_CHECKLIST closed (zero TODOs, +§6 Grafana ops) + 5-scene sales-engineer DEMO.md + DOCKER-TROUBLESHOOTING + DEMO-DEVIATIONS + canonical 4-layer llm-mocking strategy doc (§5-§8) — all of Phase 8's documentation surface finalised in one execution-light, narrative-heavy plan**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-05-18T08:22:39Z
- **Completed:** 2026-05-18T08:26:20Z
- **Tasks:** 3
- **Files created:** 3 (docs/DEMO.md, docs/DOCKER-TROUBLESHOOTING.md, docs/DEMO-DEVIATIONS.md)
- **Files modified:** 2 (FORK_CHECKLIST.md, docs/testing/llm-mocking.md)

## Accomplishments

- Replaced all 3 `<!-- TODO: Phase X -->` markers in FORK_CHECKLIST.md with concrete content (explicit env-var list referencing `_refuse_dev_defaults_in_production`; FK-ordered truncate list + verification psql; theme-token file list per Tailwind v3.4 vs v4 reality)
- Added FORK_CHECKLIST §6 Grafana / ops dashboard section covering secret rotation, mono/multi-agent panel scope, production port-publishing posture, and retention adjustment (RESEARCH §Security Domain L1360-1362)
- Updated FORK_CHECKLIST opening blockquote from "Phase 1 ships this as a skeleton" (present tense) to "Phase 1 shipped this as a skeleton; Phase 8 (POL-05) finalised content" (past tense — TODOs are now resolved)
- Created docs/DEMO.md — 5 scenes (User side / Tool flow / Admin panel / Grafana / Wrap) targeting sales engineers presenting to prospective clients; Ukrainian mono-agent demo persona explicitly called out + multi-agent fork callout in Scene 4; references PersistRunHooks observability seam (Phase 5 OBS-01), ConversationBusProtocol (Phase 6 D-39), and the planted ORD-9999 cancel-nonexistent outlier (seed index 4)
- Created docs/DOCKER-TROUBLESHOOTING.md — both D-04 papercuts (alembic-versions out-of-sync RETIRED by Plan 08-01's bind-mount; macOS overlay-fs `pyproject.toml` inode race MITIGATED by `make sync-deps`) with Symptom / Cause / Fix / Workaround quadrants
- Created docs/DEMO-DEVIATIONS.md — 7 deviation scenarios (2 codified Playwright + 5 manual); the codified entries cross-reference `e2e/test_deviation_empty_conv_list.py` and `e2e/test_deviation_crm_down.py` Plan 06 ships
- Expanded docs/testing/llm-mocking.md with 4 new Phase 8 sections (§5 MOCK_LLM env-mode + production safety; §6 cassette layer with `Authorization` redaction enforcement + re-record snippet; §7 Playwright e2e/ install command; §8 L1-L4 layered-strategy summary table). Phase 1 §1-§4 plus the Phase 8 Wave 0 Probes section (Plan 01) preserved verbatim — §5-§8 inserted between them so the probes section stays as the file's terminal addendum

## Task Commits

Each task was committed atomically with `--no-verify` (parallel worktree convention):

1. **Task 1: Finalise FORK_CHECKLIST.md** — `af92f5d` (docs)
2. **Task 2: Write docs/DEMO.md** — `3df4bc6` (docs)
3. **Task 3: Write DOCKER-TROUBLESHOOTING + DEMO-DEVIATIONS + expand llm-mocking.md** — `a2fda9c` (docs)

## Files Created/Modified

- `FORK_CHECKLIST.md` — replaced 3 TODOs + added §6 Grafana / ops dashboard + past-tense blockquote update (55 insertions, 10 deletions)
- `docs/DEMO.md` — 5-scene 123-line sales-engineer walkthrough (created)
- `docs/DOCKER-TROUBLESHOOTING.md` — both D-04 papercuts + `make sync-deps` mitigation + `--wait` flag note (created)
- `docs/DEMO-DEVIATIONS.md` — 2 codified + 5 manual deviation scenarios (created)
- `docs/testing/llm-mocking.md` — appended §5-§8 between Phase 1's "Phase 1's contract" section and the Phase 8 Wave 0 Probes section (preserves prior probe content)

## Decisions Made

- **Tailwind config reality vs plan spec:** plan §1.3 instructed listing `services/{user,admin}-frontend/tailwind.config.*` symmetrically, but `ls` confirmed `admin-frontend/` has no `tailwind.config.*` file (Tailwind v4 uses CSS-based config). FORK_CHECKLIST §5 theme-token list updated to reflect this: user FE entry points at `tailwind.config.js`; admin FE entry explains the Tailwind v4 CSS-based posture. Plan §1.3 explicitly allowed this adjustment ("If `services/user-frontend/tailwind.config.*` or its admin counterpart doesn't exist… adjust the path list").
- **llm-mocking.md §5-§8 insertion point:** the Wave 0 Probes section (Plan 01's contribution) ends the file as a deliberate terminal addendum documenting Plans 03 + 06 decisions. §5-§8 inserted between "## Phase 1's contract" and "## Phase 8 Wave 0 Probes" preserves that terminal-addendum status. Alternative (append §5-§8 after probes) would visually demote the probes; rejected.
- **DEMO.md scene timings:** explicit ~30s / ~60s / ~30s / ~30s / ~30s budgets sum to ~3 min reading, leaving ~1-2 min of audience interaction headroom inside the 3-5 min target. Plan §2 codified this.

## Deviations from Plan

None — plan executed exactly as written, with one minor allowed adjustment (FORK_CHECKLIST §5 theme-token list reflects Tailwind v4 admin FE not having a `tailwind.config.*` — plan §1.3 explicitly permitted this).

## Issues Encountered

None.

## Threat Surface Scan

No new security surface introduced. All five files are documentation only; none introduce network endpoints, auth paths, file-access patterns, or schema changes. T-08-07-01 (DEMO.md references `admin@example.com` + `.env`-managed password) is accepted in the plan's threat register — FORK_CHECKLIST §2 owns the rotation contract.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- Plan 08-08 (final smoke test plan) can now grep the 5 docs to verify cross-references point at real artifacts (`infra/grafana/dashboards/agentkit-overview.json`, `services/backend/app/seed/conversations.py`, `e2e/test_deviation_*.py`, `make sync-deps`, etc.)
- POL-05 + TEST-05 requirements completed (see frontmatter `requirements-completed`); Plan 08-08's smoke test is the SC#1 + SC#2 gate that closes Phase 8

## Self-Check: PASSED

**Files verified to exist:**
- `FORK_CHECKLIST.md` — FOUND (modified)
- `docs/DEMO.md` — FOUND (created)
- `docs/DOCKER-TROUBLESHOOTING.md` — FOUND (created)
- `docs/DEMO-DEVIATIONS.md` — FOUND (created)
- `docs/testing/llm-mocking.md` — FOUND (modified, §5-§8 appended; Wave 0 Probes section preserved)

**Commits verified in git log:**
- `af92f5d` — FOUND (Task 1)
- `3df4bc6` — FOUND (Task 2)
- `a2fda9c` — FOUND (Task 3)

**Acceptance criteria verified:**
- `grep -c '<!-- TODO: Phase' FORK_CHECKLIST.md` → 0 (target: 0) ✓
- `grep -c '^## 6. Grafana / ops dashboard' FORK_CHECKLIST.md` → 1 (target: 1) ✓
- `grep -c '^## Scene [1-5]' docs/DEMO.md` → 5 (target: 5) ✓
- `grep -c '^## Papercut #[12]' docs/DOCKER-TROUBLESHOOTING.md` → 2 (target: 2) ✓
- `grep -cE '^- \[ \]' docs/DEMO-DEVIATIONS.md` → 7 (target: ≥5) ✓
- `grep -cE '^## §[5-8]' docs/testing/llm-mocking.md` → 4 (target: 4) ✓
- `grep -c '^## Phase 8 Wave 0 Probes' docs/testing/llm-mocking.md` → 1 (target: 1, preserved) ✓

---
*Phase: 08-observability-tooling-containerisation-demo-hardening*
*Completed: 2026-05-18*
