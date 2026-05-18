---
status: partial
phase: 08-observability-tooling-containerisation-demo-hardening
source: [08-VERIFICATION.md]
started: 2026-05-18T00:00:00Z
updated: 2026-05-18T00:00:00Z
---

## Current Test

[awaiting human testing]

## Tests

### 1. make demo cold-start under 30 seconds on target hardware
expected: All 6 services (backend, crm, user-frontend, admin-frontend, prometheus, grafana) become reachable before the 30s ceiling elapses after `make demo` completes.
result: [pending]

### 2. Manual non-builder deviation walkthrough (SC#3)
expected: A presenter who did not build the system walks through the 5 scenarios in `docs/DEMO-DEVIATIONS.md`; none crashes the demo. Specifically, the corrected `/etc/hosts` approach for the OpenAI 5xx scenario must be confirmed to actually trigger `ChatKitErrorFallback` after `docker compose restart backend` reloads DNS resolution.
result: [pending]

### 3. Grafana dashboard shows meaningful panels after make demo + make seed
expected: All 10 non-row panels in the AgentKit Overview dashboard show data or domain-tuned `noValue` messages; no blank panels. Postgres datasource credential pass-through resolved correctly.
result: [pending]

### 4. DEMO.md walkthrough timed to 3-5 minutes
expected: A presenter reading `docs/DEMO.md` aloud while executing the 5 scenes completes within 5 minutes (sales-pacing judgment).
result: [pending]

### 5. make test-user-frontend and make test-admin-frontend pass in current Docker environment
expected: 42 Vitest tests pass (user-FE) and 202 Vitest tests pass (admin-FE). Pre-existing Docker infra fragility — `node:22-alpine` recently stopped shipping `npm` in some image digests. These tests passed during Phase 8 execution (42/42 and 202/202 per 08-08-SUMMARY) but cannot be reproduced today on this machine without image cache verification. Not a Phase 8 code regression.
result: [pending]

## Summary

total: 5
passed: 0
issues: 0
pending: 5
skipped: 0
blocked: 0

## Gaps
