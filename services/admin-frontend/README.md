# services/admin-frontend

Phase 1 stub — blank Vite + React 19 + TypeScript + **Tailwind 4** shell with a single
placeholder page. Real admin panel (fork of TailAdmin free MIT React 19 + Tailwind v4
template; Login → Dashboard / Conversations / Agents pages) lands in Phase 7
(AFE-01..AFE-06, DASH-*, CONV-*, AGNT-*).

- Tailwind major version pinned to **v4** (Pitfall #24 — user-frontend uses v3.4; do not mix).
- TailAdmin Pro components are NOT permitted in v1 (Pitfall #25 — only the free MIT template will be forked in Phase 7).
- See repo root `README.md` for `make demo` / `make dev` quick-start.
- Per-service Make targets: `make dev-admin-frontend`, `make lint-admin-frontend`, `make fmt-admin-frontend`, `make test-admin-frontend` (Phase 7 placeholder).
