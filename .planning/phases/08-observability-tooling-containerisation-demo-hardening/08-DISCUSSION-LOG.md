# Phase 8: Observability Tooling, Containerisation & Demo Hardening - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in `08-CONTEXT.md` — this log preserves the alternatives considered.

**Date:** 2026-05-18
**Phase:** 8-Observability Tooling, Containerisation & Demo Hardening
**Areas discussed:** Grafana scope + demo cold-start posture

---

## Gray Area Selection

| Area | Description | Selected |
|------|-------------|----------|
| Demo seed strategy | How 50+ realistic conversations get generated (INSERT vs MOCK_LLM agent-run vs real-OpenAI cassette); faker locale; outlier conversations to plant | |
| Grafana scope + demo cold-start posture | Panel set; default time range + `noValue`; per-agent dimension; docker papercut resolution; `--workers 1` and image-size posture | ✓ |
| Layered test + deviation strategy | Cassette layer yes/no; `MOCK_LLM=1` for Playwright; deviations to codify vs document; user-FE loading/error coverage | |
| FORK_CHECKLIST + DEMO.md narrative | Specific Phase-8 TODO replacements; DEMO.md shape + length + target viewer; mono-agent fork-time callout | |

**User's choice:** Discuss Grafana scope + demo cold-start posture only; delegate the other three to Claude.
**Notes:** The user accepted Claude-discretion defaults for demo seed, test/deviation strategy, and FORK_CHECKLIST/DEMO.md — captured in `08-CONTEXT.md` "Claude's Discretion" section.

---

## Grafana scope + demo cold-start posture

### Q1: Grafana panel set

| Option | Description | Selected |
|--------|-------------|----------|
| Mirror admin 1:1 + ops layer (Recommended) | 5 admin charts + ops row (uptime, request rate, 4xx/5xx, DB pool, AI-turn histogram) — ~9-11 panels | ✓ |
| Ops-side only | System metrics only; skip admin mirror; ~5-6 panels | |
| Admin mirror only (minimal Grafana) | 5 admin charts only; forks add ops layer | |
| Demo-tuned story dashboard | Curated for visual punch; highest design effort | |

**User's choice:** Mirror admin 1:1 + ops layer.
**Notes:** TOOL-03 already requires the superset; kickoff frames Grafana as a sales artifact. Decision aligns with the requirements baseline.

---

### Q2: Default time range + empty-state strategy

| Option | Description | Selected |
|--------|-------------|----------|
| Last 7d default + custom noValue per panel (Recommended) | 7d dashboard window; per-panel `noValue` config + custom empty-state text; no synthetic Prom pre-population | ✓ |
| Last 30d default + noValue only | Match seed window exactly; sparse line charts on width-1200 | |
| Last 7d + synthetic Prom pre-population on seed | Best cold-start visuals; most engineering effort | |
| Last 24h default (live-demo posture) | Recent-activity framing; seed richness hidden behind time-range click | |

**User's choice:** Last 7d default + custom noValue per panel.
**Notes:** 7d gives denser visuals on a screenshot; Postgres-backed panels populate immediately from seed; Prometheus-backed panels fill within ~60s of activity — acceptable inside SC#1 30s envelope because they're the ops row, not hero KPIs.

---

### Q3: Docker papercuts (alembic-versions sync + macOS overlay-fs pyproject inode race)

| Option | Description | Selected |
|--------|-------------|----------|
| Fix both in a DEPL-04 plan + document workarounds (Recommended) | Bind-mount fix for alembic; investigate macOS race + `make sync-deps` wrapper if needed; `docs/DOCKER-TROUBLESHOOTING.md` for workarounds | ✓ |
| Fix alembic-sync only; document the macOS race as a known issue | 1-line override edit; document the macOS quirk | |
| Document both with workarounds, no code fixes | Cheapest; trades fork-day-one papercut for doc readability | |
| Defer entirely to a v1.1 / post-fork concern | Out-of-scope; document in extract-learnings only | |

**User's choice:** Fix both in a DEPL-04 plan + document workarounds.
**Notes:** Both papercuts are documented across plans 04-04, 04-06, 06-01, 06-03. Bind-mount fix is trivial; macOS overlay-fs race may need a `make sync-deps` wrapper if root cause is structurally unfixable (Docker Desktop quirk). Forks inherit a clean dev experience.

---

### Q4: Per-agent dimension on Grafana panels (mono-agent cutover impact)

| Option | Description | Selected |
|--------|-------------|----------|
| Skip the dimension entirely (Recommended) | Today's demo is mono-agent; flatter panels; forks add by-agent panels in their own pass | |
| Keep dimension everywhere | Latency-by-agent + Tool-usage-by-agent + Volume-by-agent panels in dashboard JSON; mono-agent shows single stripes today | ✓ |
| Template variable $agent (drill-in) | Per-agent panels gated behind Grafana template variable defaulting to `All` | |

**User's choice:** Keep dimension everywhere.
**Notes:** Fork-readiness preserved at no extra cost today (single stripe is intentional, not broken). `docs/DEMO.md` will carry a one-line callout that commercial forks re-enable multi-agent handoff via seeded `agent_configs`.

---

### Q5: Continue or move on?

| Option | Description | Selected |
|--------|-------------|----------|
| Move on — write CONTEXT.md (Recommended) | Capture decisions + Claude-discretion notes for unasked sub-questions | ✓ |
| Ask 1-2 more questions in this area | Default-include obs in `make demo`?; image-size ceilings same as Phase 1? | |
| Discuss a second area now | Pick one of the other three gray areas | |

**User's choice:** Move on — write CONTEXT.md.
**Notes:** Defaults captured in `08-CONTEXT.md` "Other Claude-handled Phase 8 specifics" — obs default-on in `make demo` per SC#1, `--workers 1` stays per BEND-07, image ceilings = Phase 1 baseline.

---

## Claude's Discretion

The user explicitly delegated three of the four presented gray areas to Claude / research / planner:

1. **Demo seed strategy (POL-01/02)** — Sensible default captured in `08-CONTEXT.md`: run conversations through the agent at seed time with `MOCK_LLM=1` (Pitfall #17 recommendation); locale = uk_UA; planted outliers (slow-tool, attachment, cancelled, returns, very-long, weekend cluster); idempotent + deterministic via faker seed.
2. **Layered test + deviation strategy (TEST-05, POL-03/04)** — Sensible default: 3-layer (unit-mocks + surgical cassettes + `MOCK_LLM=1` Playwright); codify 2 high-frequency deviations as Playwright tests, document the rest in `docs/DEMO-DEVIATIONS.md`.
3. **FORK_CHECKLIST + DEMO.md narrative (POL-05)** — Sensible default: replace the 4 Phase-8 TODOs with explicit env-var map + tables-to-truncate list + theme-token paths + Grafana ops callout; `docs/DEMO.md` is a 3-5 minute sales-engineer-targeted script following buy → status → cancel-deviation → admin watch → Grafana → FORK_CHECKLIST callout.

Other Claude-handled specifics (not gray, just clarified for downstream): CRM gets `/metrics` via prometheus-fastapi-instrumentator (TOOL-01); obs stack is default-on in `make demo` per SC#1; `--workers 1` stays in demo (BEND-07); image ceilings = Phase 1 baseline; compose stays as two-file pattern (D-05 LOCKED Phase 1).

## Deferred Ideas

See `08-CONTEXT.md` `<deferred>` section — synthetic Prom pre-population at seed time; Loki for log aggregation; Postgres LISTEN/NOTIFY or Redis pub/sub swap; CI pipeline; per-tenant rate limits; CRM custom Prometheus collectors; Compose `profiles:` migration; pre-populating multi-agent at seed time.
