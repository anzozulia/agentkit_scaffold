# Phase 8 — Deferred Items

Out-of-scope discoveries logged during Phase 8 plan execution. Per executor SCOPE BOUNDARY: only the originating plan's files get auto-fixed; pre-existing issues in unrelated files are deferred here for a later quick-task or follow-up plan.

## From plan 08-06

| Item | File | Discovered | Notes |
|------|------|------------|-------|
| ESLint `no-undef` for `process` reference | `services/user-frontend/src/test/__tests__/suite-shape.test.ts:27` | 2026-05-18 | Pre-existing — `npm run lint` fails on `process.cwd()` because ESLint config has no Node globals enabled for this file. Confirmed pre-existing on the clean HEAD baseline (no Phase 8 plan touched this file). Suggested fix: add `globals.node` to the ESLint config's `files: ["**/__tests__/**"]` block, or replace `process.cwd()` with an `import.meta.url`-based path. Out of scope for plan 08-06 (user-FE polish + Playwright E2E). Capture as a quick-task once Phase 8 lands. |
