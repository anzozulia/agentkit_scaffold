---
phase: 7
slug: frontends-user-chat-admin-panel
status: draft
nyquist_compliant: true
wave_0_complete: true
created: 2026-05-05
---

# Phase 7 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | Vitest 4.1.5 + React Testing Library 16.3.2 + jest-dom 6.9.1 + jsdom 29.1.1 (per FE) |
| **Config file** | `services/{user,admin}-frontend/vitest.config.ts` (NEW — Wave 0 of each FE) |
| **Quick run command** | `docker compose exec -T {service} npm run test -- {file}` |
| **Full suite command** | `docker compose exec -T {service} npm run test` |
| **Estimated runtime** | ~30s per FE full suite (~30 test files at green) |

---

## Sampling Rate

- **After every task commit:** Run `docker compose exec -T {service} npm run test -- {changed_file}.test.tsx` (single file, ≤ 5s)
- **After every plan wave:** Run `docker compose exec -T {service} npm run test` (full FE suite, ~30s) and `make test` backend regression if `.env.example` was touched
- **Before `/gsd-verify-work 7`:** Both FE suites must be green
- **Max feedback latency:** 30 seconds per FE

---

## Per-Task Verification Map

> Plan/task IDs reflect the 17 plans authored for Phase 7 (07-01..07-07a..07-07b..07-08..07-16). The 07-07a/b split was performed during the revision-iteration-1 pass (warning #6 — original plan 07-07 modified 20 files; split into layout shell 07-07a + auth shell 07-07b).

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 07-01-T1 | 07-01 | 0 | UFE-01 | T-07-01-02 | User FE builds + boots | smoke | `docker compose exec -T user-frontend npm run build` | ✅ Created in 07-01 T1 | ⬜ pending |
| 07-02-T2 | 07-02 | 1 | UFE-02 | T-07-02-01 (XSS-name) | Pre-chat name 1-50 char trim + Unicode-safe | unit (RTL) | `docker compose exec -T user-frontend npm run test -- src/components/__tests__/PreChatNameScreen.test.tsx` | ✅ Created in 07-02 T2 | ⬜ pending |
| 07-02-T1 | 07-02 | 1 | UFE-02 | T-07-02-03 | Pre-chat submit posts `/api/chatkit/session` w/ `credentials:'include'` | behaviour | `docker compose exec -T user-frontend npm run test -- src/hooks/__tests__/useChatSession.test.ts` | ✅ Created in 07-02 T1 | ⬜ pending |
| 07-03-T1 | 07-03 | 1 | UFE-03 | T-07-03-03 | ChatKit panel mounts after name submit | behaviour | `docker compose exec -T user-frontend npm run test -- src/components/__tests__/ChatKitPanel.test.tsx` | ✅ Created in 07-03 T1 | ⬜ pending |
| 07-03-T2 | 07-03 | 1 | UFE-04 | T-07-03-01 (Sess-fix) | 401 on `/api/chatkit*` returns to pre-chat | behaviour (mock fetch) | `docker compose exec -T user-frontend npm run test -- src/components/__tests__/App.test.tsx` | ✅ Created in 07-03 T2 | ⬜ pending |
| 07-04-T1 | 07-04 | 1 | UFE-06 | T-07-03-03 (File-up) | Attachment composer accepts allowed types (PNG/JPEG/WEBP/PDF) | smoke | extended ChatKitPanel test in `src/components/__tests__/ChatKitPanel.test.tsx` | ✅ Extended in 07-04 T1 | ⬜ pending |
| 07-03-T1 | 07-03 | 1 | UFE-07 | — | Theme toggle (light/dark; useColorScheme) | behaviour | covered by ChatKitPanel mount test 07-03-T1 | ✅ Covered in 07-03 T1 | ⬜ pending |
| 07-06-T1 | 07-06 | 0 | AFE-01 | T-07-06-01 | Admin FE builds + boots | smoke | `docker compose exec -T admin-frontend npm run build` | ✅ Created in 07-06 T1 | ⬜ pending |
| 07-07b-T2 | 07-07b | 1 | AFE-02 | T-07-07-01 (Open-redir) | Login validation + 401 + 200 + sanitized redirect | behaviour | `docker compose exec -T admin-frontend npm run test -- src/components/auth/__tests__/SignInForm.test.tsx` | ✅ Created in 07-07b T2 | ⬜ pending |
| 07-07a-T1 | 07-07a | 1 | AFE-03/AFE-04 | — | Sidebar nav links + responsive collapse | behaviour | `docker compose exec -T admin-frontend npm run test -- src/layout/__tests__/AppLayout.test.tsx` | ✅ Created in 07-07a T1 | ⬜ pending |
| 07-14-T2 | 07-14 | 1 | AFE-05 | — | ThemeContext toggle flips `dark` class on `<html>` + dark Tailwind class renders | behaviour | `docker compose exec -T admin-frontend npm run test -- src/context/__tests__/ThemeContext.test.tsx` AND `src/components/dashboard/__tests__/KpiTile.test.tsx` | ✅ Created in 07-14 T2 | ⬜ pending |
| 07-15-T2 | 07-15 | 1 | AFE-06 | T-07-07-05 (JWT-clear) | Logout clears localStorage + navigates to `/login` | manual | UAT step 14 in 07-15 T2 | manual UAT | ⬜ manual |
| 07-10-T2 | 07-10 | 2 | DASH-01 | — | KPI tile delta colour semantics (D-25) | unit | `docker compose exec -T admin-frontend npm run test -- src/components/dashboard/__tests__/KpiTile.test.tsx` | ✅ Created in 07-10 T2 | ⬜ pending |
| 07-10-T2 | 07-10 | 2 | DASH-02..05 | — | Charts render (Volume Line / Latency dual-Line / Tool usage horizontal Bar / Duration Histogram) | smoke | covered by KpiTile + DashboardPage tests; dedicated chart RTL tests deferred to Phase 8 POL-04 | ✅ Covered in 07-10 T2 | ⬜ pending |
| 07-10-T3 | 07-10 | 2 | DASH-06 | — | Loading/empty/error states per panel | behaviour | `docker compose exec -T admin-frontend npm run test -- src/pages/Dashboard/__tests__/DashboardPage.test.tsx` | ✅ Created in 07-10 T3 | ⬜ pending |
| 07-11-T2 | 07-11 | 2 | CONV-01..03 | T-07-10-02 | List filter + chip + URL state + pagination | behaviour | `docker compose exec -T admin-frontend npm run test -- src/pages/Conversations/__tests__/ConversationsListPage.test.tsx` | ✅ Created in 07-11 T2 | ⬜ pending |
| 07-12-T2 | 07-12 | 2 | CONV-04..08 | T-07-11-01 (XSS-tool) | Detail two-card layout + right-pane swap + tool-call card (`<pre>` text) | behaviour | `docker compose exec -T admin-frontend npm run test -- src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx` | ✅ Created in 07-12 T2 | ⬜ pending |
| 07-13-T1 | 07-13 | 2 | CONV-09..10 | T-07-12-04 (WS-no-jwt) | Live toggle + WS hook + auto-scroll + jump-to-latest | behaviour | `docker compose exec -T admin-frontend npm run test -- src/hooks/__tests__/useConversationStream.test.ts` + same detail file | ✅ Created in 07-13 T1+T2 | ⬜ pending |
| 07-13-T3 | 07-13 | 2 | AGNT-01..02 | — | Agents list + click → edit | smoke | `docker compose exec -T admin-frontend npm run test -- src/pages/Agents/__tests__/AgentsListPage.test.tsx` | ✅ Created in 07-13 T3 | ⬜ pending |
| 07-13-T3 | 07-13 | 2 | AGNT-03..04 | T-07-13-01 (XSS-prompt) | Edit form: dropdown + CodeMirror + dirty + save + 422 + nav-away guard | behaviour | `docker compose exec -T admin-frontend npm run test -- src/pages/Agents/__tests__/AgentEditPage.test.tsx` | ✅ Created in 07-13 T3 | ⬜ pending |
| 07-15-T2 | 07-15 | 2 | AGNT-05 | — | Edit takes effect on next user message (backend already verified Phase 5) | manual | UAT step 11 in 07-15 T2 | manual UAT | ⬜ manual |
| 07-13-T1 | 07-13 | 2 | Pitfall #15 | T-07-12-06 (WS-merge) | WS merge frame de-dup + snapshot-replace on reconnect | unit | `docker compose exec -T admin-frontend npm run test -- src/hooks/__tests__/useConversationStream.test.ts` (mergeFrame pure-function) | ✅ Created in 07-13 T1 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

Cross-cutting unit tests (`mergeFrame`) live alongside the hook they test. Manual UAT items are tracked here for completeness; per-step verification copy lives in 07-15 T2 (admin wave-end checkpoint) and 07-05 T2 (user wave-end checkpoint).

---

## Wave 0 Requirements

User FE Wave 0 (delivered by 07-01):
- [x] `services/user-frontend/vitest.config.ts` — NEW (depends on `vitest@^4.1.5` install) — created in 07-01 T1
- [x] `services/user-frontend/src/test/setup.ts` — NEW (jest-dom import + cleanup) — created in 07-01 T1
- [x] `services/user-frontend/package.json` — devDeps for `vitest@^4.1.5 @testing-library/react@^16.3.2 @testing-library/jest-dom@^6.9.1 @testing-library/user-event@^14.6.1 jsdom@^29.1.1` — extended in 07-01 T1
- [x] `make test-user-frontend` Makefile target (delegate to `docker compose exec -T user-frontend npm run test`) — wired in 07-01 T1

Admin FE Wave 0 (delivered by 07-06):
- [x] `services/admin-frontend/vitest.config.ts` — NEW — created in 07-06 T1
- [x] `services/admin-frontend/src/test/setup.ts` — NEW — created in 07-06 T1
- [x] `services/admin-frontend/src/test/mockWebSocket.ts` — NEW (class with `dispatchEvent` + capture of `new WebSocket` calls for testing `useConversationStream`) — created in 07-06 T1
- [x] `services/admin-frontend/src/test/renderWithQueryClient.tsx` — NEW — created in 07-06 T1
- [x] `services/admin-frontend/package.json` — devDeps as above — extended in 07-06 T1
- [x] `make test-admin-frontend` + aggregate `make test-frontends` Makefile targets — wired in 07-06 T1; aggregate added in 07-16 T3

All Wave 0 files are scheduled in 07-01 (user FE) and 07-06 (admin FE) — `wave_0_complete: true`.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions | Owner Plan |
|----------|-------------|------------|-------------------|------------|
| Edit takes effect on next user message | AGNT-05 | Cross-FE/backend behaviour; backend already verified in Phase 5 | Edit prompt in admin → send a new user message in user FE → confirm new behaviour reflects edited prompt without restart | 07-15 T2 step 11 |
| Mobile responsive (real device or device emulator) | AFE-04, UFE-07 (Pitfall #23) | Hover-only states + virtual keyboard behaviour are real-device sensitive | Open both FE in Chrome DevTools mobile emulation (iPhone 14, Pixel 7); confirm sidebar collapses, tables become card lists or scroll, no hover-only blockers | 07-15 T2 step 15 + 07-05 T2 step 8 |
| Dark mode contrast across both FE | AFE-05, UFE-07 | Visual accent + colour theme parity needs human eye | Toggle dark mode in both FE; confirm accent colour matches; confirm WCAG AA contrast on text | 07-15 T2 step 16 + 07-05 T2 step 7 |
| Token rotation survives in user FE | UFE-03, UFE-04 | Cookie sliding-1h is wall-clock dependent | Open user FE; chat for >1h with idle gaps; confirm session persists without re-prompt; deletion of cookie returns to pre-chat name screen (UFE-04) | 07-05 T2 step 10 |
| Logout clears JWT + redirects to /login | AFE-06 | End-to-end browser-state assertion | Click "Log out" in topbar → assert localStorage.jwt cleared → assert URL `/login` | 07-15 T2 step 14 |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies — every row has either an automated command or a manual UAT pointer
- [x] Sampling continuity: no 3 consecutive tasks without automated verify — each plan ships its own tests; manual UAT items are isolated end-of-wave checkpoints
- [x] Wave 0 covers all MISSING references — user FE Wave 0 (07-01) and admin FE Wave 0 (07-06) cover every dependency
- [x] No watch-mode flags (Vitest run mode by default; never `vitest watch`) — `package.json` `"test": "vitest run"` (07-01 T1 + 07-06 T1)
- [x] Feedback latency < 30s per FE — both suites budgeted at ~30s full run
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** approved (revision iteration 1 + plan 07-16 regression gate green, 2026-05-05)
