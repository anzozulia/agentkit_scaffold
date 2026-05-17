---
phase: 8
slug: observability-tooling-containerisation-demo-hardening
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-05-18
---

# Phase 8 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution. Populated by gsd-planner from RESEARCH.md `## Validation Architecture` section.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x + pytest-asyncio + pytest-recording (backend); vitest (FE); pytest-playwright 0.7.2 (E2E) |
| **Config file** | `services/backend/pyproject.toml` (pytest), `services/{user,admin}-frontend/vitest.config.ts`, `e2e/playwright.config.ts` (NEW) |
| **Quick run command** | `make test-backend` |
| **Full suite command** | `make test` |
| **Estimated runtime** | ~120 seconds (offline, no external network) |

---

## Sampling Rate

- **After every task commit:** Run plan-scoped pytest (`pytest services/backend/tests/...`)
- **After every plan wave:** Run `make test-backend` (unit) + targeted integration suite
- **Before `/gsd-verify-work`:** `make test` must be green AND `make demo` cold-start smoke test must complete in <30s
- **Max feedback latency:** 120 seconds (full suite)

---

## Per-Task Verification Map

> Populated by gsd-planner during plan generation. Each row maps a plan/task to its automated verify command and Nyquist layer.

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

> Populated by gsd-planner. Wave 0 = probe assumptions (DOM signal, Runner return shape, hook protocol) + install missing test infra (pytest-recording, pytest-playwright if not pinned).

- [ ] Confirm ChatKit-React 1.5 completion-signal DOM/event (probe before Playwright E2E)
- [ ] Confirm `Runner.run_streamed` post-mono-agent return shape (cassette baseline)
- [ ] Confirm PersistRunHooks invocation sequence for seed-time conversation replay
- [ ] Install `pytest-recording`, `vcrpy`, `polyfactory`, `pytest-playwright` (backend dev extras)
- [ ] Create `e2e/playwright.config.ts` + base fixture
- [ ] Create `services/backend/tests/cassettes/` + `vcr_config` autouse fixture (redacts Authorization)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Deviation test — 3-5 deliberate off-path actions | POL-03, SC#3 | Non-builder context required (builder blindspots) | Hand `docs/DEMO-DEVIATIONS.md` to a non-builder; demo must not crash |
| Grafana cold-start visual check | TOOL-04, Pitfall #18 | "Meaningful, not 'No data'" is a human judgment | After `make demo`, open `make grafana`, confirm all panels show data or domain-tuned empty-state messages |
| DEMO.md walkthrough timing | POL-05, SC#5 | Sales-narrative pacing is human-judged | Read DEMO.md aloud while executing the 5 scenes; total <5 min |
| FORK_CHECKLIST completeness audit | POL-05 | Fork-time concern — requires running the checklist mentally | Reviewer reads each section against the locked decisions |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references (DOM signal probe, Runner shape probe, hook protocol probe)
- [ ] No watch-mode flags (`vitest --watch`, `pytest-watch` banned in CI-shape commands)
- [ ] Feedback latency < 120s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
