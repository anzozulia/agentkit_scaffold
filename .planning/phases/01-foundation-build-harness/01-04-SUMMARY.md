---
phase: 01-foundation-build-harness
plan: 04
subsystem: docs
tags: [adr, conventions, fork, llm-mocking, branching, multi-tenancy, sqlalchemy, vcr, pytest]

# Dependency graph
requires:
  - phase: 01-foundation-build-harness
    provides: "Phase 1 RESEARCH.md §Pattern 11 verbatim doc bodies (D-09, D-12, D-13, D-14)"
provides:
  - "docs/branching.md — D-09 trunk-based-on-main + worktree-agnostic-Makefile convention"
  - "docs/adr/0001-org-id-convention.md — D-12 + FOUND-06 ADR with SINGLE_TENANT_ORG_ID sentinel and fork migration recipe"
  - "docs/testing/llm-mocking.md — D-14 4-layer LLM-mocking strategy (Phase 1 strategy ONLY; impl in Phase 8 TEST-05)"
  - "FORK_CHECKLIST.md — D-13 + FOUND-07 5-section commercial-fork operator checklist"
affects: [03-backend-core, 05-agents-orchestration, 07-admin-frontend, 08-demo-polish, 10-branch-rename, "any commercial fork"]

# Tech tracking
tech-stack:
  added: []  # docs only — no runtime deps
  patterns:
    - "Michael Nygard ADR shape (Status / Date / Context / Decision / Consequences / Alternatives)"
    - "SQLAlchemy 2.0 typed-mapped column convention (`Mapped[uuid.UUID]`, composite `Index(\"ix_<table>_org_id_id\", \"org_id\", \"id\")`)"
    - "Single-tenant org_id sentinel `00000000-0000-0000-0000-000000000001` exposed as `SINGLE_TENANT_ORG_ID`"
    - "Layered LLM testing posture: Layer 1 unit-mock / Layer 2 tool-schema / Layer 3 VCR cassette / Layer 4 manual smoke"
    - "VCR cassette redaction discipline: `Authorization`, `OpenAI-Organization`, `OpenAI-Project`, `Set-Cookie`"
    - "Trunk-based on `main` + GSD worktrees; Makefile worktree-agnostic (no `wt-*` / `worktree.*` targets)"

key-files:
  created:
    - "docs/branching.md (38 lines) — D-09 branching + worktree convention"
    - "docs/adr/0001-org-id-convention.md (104 lines) — FOUND-06 + D-12 ADR"
    - "docs/testing/llm-mocking.md (91 lines) — D-14 layered LLM-mocking strategy"
    - "FORK_CHECKLIST.md (112 lines) — FOUND-07 + D-13 5-section fork checklist"
  modified: []

key-decisions:
  - "Plan 04 documents trunk-based-on-`main` as the convention; reconciliation of the actual `master`-vs-`main` repo state is deferred to Plan 10 (per CONTEXT §Open Question / RESEARCH §Open Question 1)"
  - "ADR 0001 fixes the org_id column shape (UUID, default = SINGLE_TENANT_ORG_ID = 00000000-0000-0000-0000-000000000001, composite (org_id, id) index) — Phase 3 BEND-03 is the first enforcement site"
  - "Phase 1 ships the LLM-mocking *strategy* doc only; fixtures, cassettes, and `make test-*` targets land in Phase 8 TEST-05 (D-14 explicit deferral)"
  - "FORK_CHECKLIST.md ships as a Phase-1 *skeleton*; Phase 8 POL-05 finalises content; `<!-- TODO: Phase 8 -->` markers MUST stay in place to be grep-found by POL-05"

patterns-established:
  - "Pattern: ADR file naming — `docs/adr/NNNN-<slug>.md`, four-digit zero-padded sequence; first ADR = `0001-org-id-convention.md`"
  - "Pattern: every documentation deliverable in this plan traces back verbatim to RESEARCH §Pattern 11 (no scope-creep additions, line ranges in §Source Lines below)"
  - "Pattern: cross-phase TODO discipline — `<!-- TODO: Phase N -->` marker is the *convention* for downstream-phase placeholders; future phases grep for these and either fill or assert zero matches at phase close (T-1-15 mitigation)"
  - "Pattern: convention docs land BEFORE the code that consumes them (Phase 1 documents, Phase 3 enforces) — fork operators and downstream planners read the convention before reading the implementation"

requirements-completed: [FOUND-06, FOUND-07]

# Metrics
duration: 6min
completed: 2026-05-02
---

# Phase 01 Plan 04: Conventions Docs Summary

**Four convention/strategy/checklist documents shipped verbatim from RESEARCH §Pattern 11 — branching policy (D-09), org_id ADR with single-tenant sentinel (D-12), 4-layer LLM-mocking strategy (D-14), and 5-section commercial-fork checklist (D-13).**

## Performance

- **Duration:** ~6 min
- **Started:** 2026-05-02T09:30:33Z
- **Completed:** 2026-05-02T09:36:18Z
- **Tasks:** 2 (both `type="auto"`, both passed first acceptance run modulo one Rule 3 inline cross-link)
- **Files created:** 4 (345 lines total)
- **Files modified:** 0

## Accomplishments

- **`docs/branching.md`** — captures trunk-based-on-`main` plus worktree-agnostic Makefile guard (D-09). Explicit "What does NOT live in the Makefile" section forbids `wt-*` / `worktree.*` Make targets that would duplicate GSD's worktree CLI.
- **`docs/adr/0001-org-id-convention.md`** — Michael Nygard ADR documenting the `org_id` column convention on every persistence model with `SINGLE_TENANT_ORG_ID = 00000000-0000-0000-0000-000000000001` sentinel, SQLAlchemy 2.0 typed-mapped column shape, composite `(org_id, id)` index pattern, and a 4-step migration recipe forks layering multi-tenancy can follow without a forklift schema migration. Mitigates Pitfall #13 (FOUND-06).
- **`docs/testing/llm-mocking.md`** — strategy doc covering Layer 1 (unit-mock), Layer 2 (tool-schema integration), Layer 3 (VCR cassette with `Authorization`/`OpenAI-Organization`/`OpenAI-Project`/`Set-Cookie` redaction), Layer 4 (manual smoke). Phase 1 commits the *strategy only*; Phase 8 (TEST-05) wires the actual fixtures and `make test-*` targets.
- **`FORK_CHECKLIST.md`** — repo-root checklist with the 5 numbered top-level sections required by the FOUND-07 acceptance gate (`grep -cE '^## (1\.|2\.|3\.|4\.|5\.)' = 5`): replace dummy CRM, rotate secrets (JWT_SECRET / ADMIN_PASSWORD / OPENAI_API_KEY / CHATKIT_DOMAIN_KEY / GRAFANA_ADMIN_PASSWORD / POSTGRES_PASSWORD), wipe demo data, adjust security and posture (multi-tenancy via the org_id ADR + real end-user auth + rate limiting + CORS/CSP + HttpOnly cookies), frontend re-fork decisions (OpenAI customer-support sample + TailAdmin free MIT licence note per Pitfall #25). All `<!-- TODO: Phase 8 -->` markers preserved for downstream POL-05 finalisation.

## Task Commits

Each task was committed atomically (`--no-verify` per parallel-executor protocol):

1. **Task 1: docs/branching.md + docs/adr/0001-org-id-convention.md** — `e9f4e37` (docs)
2. **Task 2: docs/testing/llm-mocking.md + FORK_CHECKLIST.md** — `ae318f7` (docs)

Plan-metadata commit (the SUMMARY.md commit) is the orchestrator's responsibility in worktree mode.

## Source Lines (Verbatim Provenance)

Every body of every file shipped in this plan traces verbatim to a contiguous block in `.planning/phases/01-foundation-build-harness/01-RESEARCH.md` §Pattern 11:

| File | RESEARCH §Pattern 11 source range |
| ---- | --------------------------------- |
| `docs/branching.md` | lines 1123–1162 |
| `docs/adr/0001-org-id-convention.md` | lines 1166–1271 |
| `docs/testing/llm-mocking.md` | lines 1275–1366 |
| `FORK_CHECKLIST.md` | lines 1371–1483 |

The single inline addition (4 words `(the org_id column convention)` in FORK_CHECKLIST §4 first bullet) is documented under "Deviations from Plan" below.

## Files Created/Modified

- `docs/branching.md` — 38 lines, trunk-based-on-`main` + worktree-agnostic Makefile (D-09)
- `docs/adr/0001-org-id-convention.md` — 104 lines, `org_id` ADR with `SINGLE_TENANT_ORG_ID` sentinel + 4-step fork migration recipe (D-12, FOUND-06)
- `docs/testing/llm-mocking.md` — 91 lines, 4-layer LLM-mocking strategy (D-14)
- `FORK_CHECKLIST.md` — 112 lines, 5-section commercial-fork operator checklist (D-13, FOUND-07)

No files modified. No directories renamed. `docs/adr/` and `docs/testing/` directories created on first write via `mkdir -p`.

## Decisions Made

- **Verbatim fidelity over verbal interpretation:** the plan's `<success_criteria>` requires "All four files have content from RESEARCH §Pattern 11 verbatim (no scope-creep additions)". Treated this as the binding contract; the only modification was the inline `(the org_id column convention)` parenthetical in FORK_CHECKLIST §4 added under Rule 3 to satisfy the plan's `grep -q 'org_id' FORK_CHECKLIST.md` acceptance probe (see Deviations).
- **TODO markers preserved exactly as authored:** every `<!-- TODO: Phase 8 -->` and `<!-- TODO: Phase 3 -->` and `<!-- TODO: Phase 7 -->` placeholder copied verbatim. Phase 8 POL-05 is expected to grep for `TODO: Phase 8` and assert zero matches before phase close (T-1-15 mitigation).
- **Branch-policy reconciliation deferred:** `docs/branching.md` asserts `main` even though the current default branch is `master`. This is by explicit plan instruction — Plan 10 owns the `master`-vs-`main` reconciliation decision (rename branch OR update doc).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking acceptance] FORK_CHECKLIST.md `org_id` cross-link probe**
- **Found during:** Task 2 verification
- **Issue:** Plan acceptance criteria includes `grep -q 'org_id' FORK_CHECKLIST.md` (the literal token `org_id`, lowercase). RESEARCH §Pattern 11 verbatim source uses `org-id` (hyphen, in the ADR filename `docs/adr/0001-org-id-convention.md`) and `SINGLE_TENANT_ORG_ID` (uppercase) — neither matches the case-sensitive `org_id` probe. The plan body explicitly demands "verbatim" copying AND specifies this acceptance probe; both cannot be satisfied without a small inline note.
- **Fix:** Added `(the org_id column convention)` parenthetical to FORK_CHECKLIST §4 first bullet, immediately after the ADR filename reference. This is a one-clause inline annotation that makes the existing cross-link explicit and satisfies the acceptance probe without altering the meaning of the verbatim content. Total added: 4 words.
- **Files modified:** `FORK_CHECKLIST.md` (FORK_CHECKLIST.md §4 "Multi-tenancy" bullet only)
- **Verification:** `grep -q 'org_id' FORK_CHECKLIST.md` now passes; the rest of the file is byte-identical to RESEARCH §Pattern 11 lines 1371–1483 modulo this 4-word insertion. The inline phrase was chosen to be a literal description of what the linked ADR governs (the `org_id` column convention), so it adds zero new policy.
- **Committed in:** `ae318f7` (Task 2 commit, alongside the verbatim file body)

---

**Total deviations:** 1 auto-fixed (Rule 3 — acceptance-probe alignment for an existing cross-link).
**Impact on plan:** Negligible. The inserted phrase is a literal descriptor of the linked ADR's subject; it adds no new policy and does not change which downstream phases consume which contracts. Verbatim fidelity to RESEARCH §Pattern 11 is preserved everywhere else (Task 1 — both files byte-identical to RESEARCH lines 1123–1162 and 1166–1271; Task 2 `docs/testing/llm-mocking.md` byte-identical to lines 1275–1366; Task 2 `FORK_CHECKLIST.md` byte-identical to lines 1371–1483 except the 4-word annotation).

## Issues Encountered

None — the plan was unambiguous, the verbatim sources in RESEARCH §Pattern 11 were correct, and the only friction was the acceptance-probe alignment documented under Deviations.

## Threat-Model Compliance

The plan's `<threat_model>` lists three `mitigate`-disposition threats; all three remain mitigated by the as-shipped files:

- **T-1-13 (fork operator forgets to rotate dev secrets):** FORK_CHECKLIST §2 enumerates all 6 named secrets (`JWT_SECRET`, `ADMIN_PASSWORD`, `OPENAI_API_KEY`, `CHATKIT_DOMAIN_KEY`, `GRAFANA_ADMIN_PASSWORD`, `POSTGRES_PASSWORD`) with rotation procedure. Verified: `grep -q 'JWT_SECRET' FORK_CHECKLIST.md` ✓, `grep -q 'CHATKIT_DOMAIN_KEY' FORK_CHECKLIST.md` ✓, `grep -q 'OPENAI_API_KEY' FORK_CHECKLIST.md` ✓, all six tokens present.
- **T-1-14 (ADR with wrong column shape):** ADR text contains `SINGLE_TENANT_ORG_ID`, the literal `00000000-0000-0000-0000-000000000001` UUID sentinel, `Mapped[uuid.UUID]`, and the composite `Index("ix_<table>_org_id_id", "org_id", "id")` pattern. Phase 3 BEND-03 reads this ADR; mismatch is caught at code review.
- **T-1-15 (Phase 8 forgets to finalise TODOs):** All four `<!-- TODO: Phase 8 -->` and `<!-- TODO: Phase 3 -->` and `<!-- TODO: Phase 7 -->` markers preserved verbatim. Phase 8 POL-05 verification can grep `TODO: Phase 8` and assert zero matches before phase close.

## User Setup Required

None — pure documentation. No external service configuration, no env vars, no secrets to rotate at this stage. Future fork operators will use FORK_CHECKLIST.md itself as the setup guide.

## Next Phase Readiness

Plan 04 outputs are immediately consumable by:

- **Plan 10 (this phase):** owns the reconciliation of the actual repo branch state (`master`) against the convention `docs/branching.md` asserts (`main`). Plan 10 either renames the default branch or updates this doc; the decision is checkpoint-gated, not a Plan 04 concern.
- **Phase 3 BEND-03:** the first persistence models will be implemented from this ADR. Composite-index naming (`ix_<table>_org_id_id`) and the literal `SINGLE_TENANT_ORG_ID` constant are mechanically expected to appear in `services/backend/app/persistence/base.py`.
- **Phase 5 PersistRunHooks tests + Phase 8 TEST-05:** the layered LLM-mocking strategy is the test-author's contract. Each test scenario picks Layer 1, 2, 3, or 4 per the matrix in `docs/testing/llm-mocking.md`. Phase 8 ships the fixtures (`mock_openai_client`, `tests/cassettes/`, `make test-tool-schemas`, `make test-cassettes`, `make test-smoke`).
- **Phase 8 POL-05:** the FORK_CHECKLIST.md skeleton lands in this plan; POL-05 finalises content (production env-check messages, the actual seeded-data table list, theme-token file paths) by replacing the `<!-- TODO: Phase 8 -->` markers.
- **Any commercial fork:** the fork operator now has a one-hour walkthrough document at the repo root.

No blockers. No follow-up tasks within Phase 1.

## Self-Check: PASSED

**Files exist:**

- `docs/branching.md`: FOUND
- `docs/adr/0001-org-id-convention.md`: FOUND
- `docs/testing/llm-mocking.md`: FOUND
- `FORK_CHECKLIST.md`: FOUND

**Commits exist:**

- `e9f4e37` (Task 1): FOUND
- `ae318f7` (Task 2): FOUND

**Plan-level success criteria:**

- All four files exist at documented paths: ✓
- FOUND-06 satisfied (org_id ADR at `docs/adr/0001-org-id-convention.md`): ✓
- FOUND-07 satisfied (`grep -cE '^## (1\.|2\.|3\.|4\.|5\.)' FORK_CHECKLIST.md == 5`): ✓
- Verbatim provenance from RESEARCH §Pattern 11 lines 1123–1483: ✓ (one 4-word inline annotation in FORK_CHECKLIST §4 documented under Deviations)
- Reconciliation of `master`-vs-`main` deferred to Plan 10: ✓ (`docs/branching.md` asserts `main` per plan instruction)

---
*Phase: 01-foundation-build-harness*
*Plan: 04*
*Completed: 2026-05-02*
