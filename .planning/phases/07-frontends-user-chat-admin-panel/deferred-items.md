# Phase 7 — Deferred Items

Items discovered during plan execution that are out-of-scope for the
specific plan but should be addressed elsewhere (next plan, Phase 8 polish,
follow-up issue).

## DEF-07-06-01 (lint config gap exposed by 07-06)

**Discovered during:** plan 07-06 execution

**What:** `make lint-admin-frontend` fails with 3 errors after 07-06's
admin-FE scaffolding lands:

| File | Line | Rule | Message |
|------|------|------|---------|
| `src/context/SidebarContext.tsx` | 29 | `no-undef` | `'React' is not defined` |
| `src/context/ThemeContext.tsx`   | 55 | `react-refresh/only-export-components` | warning (verbatim TailAdmin pattern) |
| `src/lib/apiClient.ts` | 15 | `no-undef` | `'RequestInit' is not defined` |
| `src/test/mockWebSocket.ts` | 29 | `@typescript-eslint/no-unused-vars` | `'_data' is defined but never used` |

**Why deferred:** plan 07-06's `files_modified` list does NOT include
`services/admin-frontend/eslint.config.js`. The errors are eslint
configuration gaps (TypeScript-level globals like `React.FC`,
`RequestInit`, and the `^_` ignore pattern for intentionally unused
parameters), not bugs in the lifted code itself. The same gap exists
in `services/user-frontend/eslint.config.js` (1 pre-existing error
already present on `master`).

**Fix scope:** edit both `services/{admin,user}-frontend/eslint.config.js`
to:

1. Disable `no-undef` for TS files — `@typescript-eslint` handles this
   correctly via the type system; the eslint built-in `no-undef` is
   advisory-only and noisy on DOM lib types (`RequestInit`, `Response`,
   `WebSocket`, etc.) and React globals.
2. Add `argsIgnorePattern: '^_'` to `@typescript-eslint/no-unused-vars`
   to honour the `_data` / `_unused` convention.
3. Optionally bump `react-refresh/only-export-components` to `'off'` for
   verbatim-from-upstream `context/*` files (a per-file override).

**Routed to:** Phase 8 polish (`POL-03`) OR a small Phase 7 lint-fix plan
inserted before 07-15. Plan 07-06 does NOT block on these errors;
`docker compose exec -T admin-frontend npm run build` and `npm run test`
both exit 0, satisfying AFE-01 SC1.

**Date filed:** 2026-05-05
