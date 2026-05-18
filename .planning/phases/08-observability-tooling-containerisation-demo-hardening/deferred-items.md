# Phase 8 — Deferred Items

Out-of-scope discoveries logged during Phase 8 plan execution. Per executor SCOPE BOUNDARY: only the originating plan's files get auto-fixed; pre-existing issues in unrelated files are deferred here for a later quick-task or follow-up plan.

## From plan 08-06

| Item | File | Discovered | Notes |
|------|------|------------|-------|
| ESLint `no-undef` for `process` reference | `services/user-frontend/src/test/__tests__/suite-shape.test.ts:27` | 2026-05-18 | Pre-existing — `npm run lint` fails on `process.cwd()` because ESLint config has no Node globals enabled for this file. Confirmed pre-existing on the clean HEAD baseline (no Phase 8 plan touched this file). Suggested fix: add `globals.node` to the ESLint config's `files: ["**/__tests__/**"]` block, or replace `process.cwd()` with an `import.meta.url`-based path. Out of scope for plan 08-06 (user-FE polish + Playwright E2E). Capture as a quick-task once Phase 8 lands. |

## From plan 08-08

| Item | File / Component | Discovered | Notes |
|------|------------------|------------|-------|
| `pg_terminate_backend` cleanup hook for dirty pytest interruption | `services/backend/tests/conftest.py` | 2026-05-18 | When a `make test` run is killed mid-stream (SIGTERM/SIGKILL), the conftest's TRUNCATE pattern can leave `idle in transaction` sessions on the `agentkit_test` DB. Subsequent pytest runs hang on the TRUNCATE waiting for the lock. Manual workaround: `docker compose exec -T postgres psql -U agentkit -d agentkit_test -tA -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state='idle in transaction'"`. Suggested fix: add a session-scope autouse fixture that runs the `pg_terminate_backend` SELECT at session start (idempotent; no-op when DB is clean). Out of scope for plan 08-08 (the `make test` aggregate is the surface; the underlying pytest-asyncio test isolation is from Phase 3/6). |
| Docker Desktop userland-proxy port-binding freeze for prometheus / crm post-`make clean` | `docs/DOCKER-TROUBLESHOOTING.md` | 2026-05-18 | On M-series macOS, after `make clean → make demo`, the prometheus and crm host port bindings can hang at the HTTP layer (TCP accepts; HTTP request times out) for 30-60s before stabilising. Container `(healthy)` per docker; `wget` inside container returns OK; only host-side curl hangs. Cause is Docker Desktop's port forwarder (see docker/for-mac#7458). Smoke script T_demo_cold_start.sh correctly reports the SC#1 30s violation. Suggested fix: extend DOCKER-TROUBLESHOOTING.md with an "SC#1 smoke fails immediately after clean" section pointing operators to recreate the affected service container (`docker compose stop <svc> && docker compose rm -f <svc> && docker compose up -d <svc>`) before re-running the smoke. NOT a code defect — runtime quirk. |
| `node:22-alpine` image-cache corruption guidance | `docs/DOCKER-TROUBLESHOOTING.md` | 2026-05-18 | A previously-pulled `node:22-alpine` digest (78.3MB instead of 150MB+) was missing `/usr/local/bin/{node,npm}`. Symptom: `sh: npm: not found` from compose dev-mode FE containers. Fix: `docker rmi node:22-alpine -f && docker pull node:22-alpine`. Suggested fix: add a one-liner to DOCKER-TROUBLESHOOTING.md "If your dev FE containers crash with `sh: npm: not found`, re-pull node:22-alpine — likely image-cache corruption." NOT a code defect. |
