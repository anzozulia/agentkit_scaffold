---
phase: 7
slug: frontends-user-chat-admin-panel
status: draft
nyquist_compliant: false
wave_0_complete: false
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

> Filled in by the planner per plan/task. Skeleton derived from `07-RESEARCH.md §Validation Architecture / Phase Requirements → Test Map`.

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 7-XX-01 | XX | 0 | UFE-01 | — | User FE builds + boots | smoke | `docker compose exec -T user-frontend npm run build` | ❌ W0 | ⬜ pending |
| 7-XX-02 | XX | 1 | UFE-02 | XSS-name | Pre-chat name 1-50 char trim + Unicode-safe | unit (RTL) | `npm run test src/components/__tests__/PreChatNameScreen.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-03 | XX | 1 | UFE-02 | — | Pre-chat submit posts `/api/chatkit/session` w/ `credentials:'include'` | behaviour | same file | ❌ W0 | ⬜ pending |
| 7-XX-04 | XX | 1 | UFE-03 | — | ChatKit panel mounts after name submit | behaviour | `src/components/__tests__/ChatKitPanel.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-05 | XX | 1 | UFE-04 | Sess-fix | 401 on `/api/chatkit*` returns to pre-chat | behaviour (mock fetch) | `src/__tests__/App.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-06 | XX | 1 | UFE-06 | File-up | Attachment composer accepts allowed types | smoke | covered by ChatKitPanel mount test | ❌ W0 | ⬜ pending |
| 7-XX-07 | XX | 1 | UFE-07 | — | Theme toggle (light/dark) | behaviour | `src/components/__tests__/ThemeToggle.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-08 | XX | 0 | AFE-01 | — | Admin FE builds + boots | smoke | `docker compose exec -T admin-frontend npm run build` | ❌ W0 | ⬜ pending |
| 7-XX-09 | XX | 1 | AFE-02 | Open-redir | Login validation + 401 + 200 + sanitized redirect | behaviour | `src/components/auth/__tests__/SignInForm.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-10 | XX | 1 | AFE-03/AFE-04 | — | Sidebar nav links + responsive collapse | behaviour | `src/layout/__tests__/AppLayout.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-11 | XX | 1 | AFE-05 | — | Dark mode toggle | behaviour | `src/layout/__tests__/AppHeader.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-12 | XX | 1 | AFE-06 | JWT-clear | Logout clears localStorage + navigates to `/login` | behaviour | same file | ❌ W0 | ⬜ pending |
| 7-XX-13 | XX | 2 | DASH-01 | — | KPI tile delta colour semantics | unit | `src/components/dashboard/__tests__/KpiTile.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-14 | XX | 2 | DASH-02..05 | — | Charts render data | smoke | per-chart test files in `src/components/dashboard/__tests__/` | ❌ W0 | ⬜ pending |
| 7-XX-15 | XX | 2 | DASH-06 | — | Loading/empty/error states | behaviour | `src/pages/Dashboard/__tests__/DashboardPage.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-16 | XX | 2 | CONV-01..03 | — | List filter + chip + URL state + pagination | behaviour | `src/pages/Conversations/__tests__/ConversationsListPage.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-17 | XX | 2 | CONV-04..08 | XSS-tool | Detail two-card layout + right-pane swap + tool-call card (`<pre>` text) | behaviour | `src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-18 | XX | 2 | CONV-09..10 | WS-no-jwt | Live toggle + WS hook + auto-scroll + jump-to-latest | behaviour | `src/hooks/__tests__/useConversationStream.test.ts` + same detail file | ❌ W0 | ⬜ pending |
| 7-XX-19 | XX | 2 | AGNT-01..02 | — | Agents list + click → edit | smoke | `src/pages/Agents/__tests__/AgentsListPage.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-20 | XX | 2 | AGNT-03..04 | XSS-prompt | Edit form: dropdown + CodeMirror + dirty + save + 422 + nav-away guard | behaviour | `src/pages/Agents/__tests__/AgentEditPage.test.tsx` | ❌ W0 | ⬜ pending |
| 7-XX-21 | XX | 2 | AGNT-05 | — | Edit takes effect on next user message (backend already verified Phase 5) | manual | n/a | n/a | ⬜ manual |
| 7-XX-22 | XX | 2 | Pitfall #15 | WS-merge | WS merge frame de-dup + snapshot-replace on reconnect | unit | `src/hooks/__tests__/useConversationStream.test.ts` (mergeFrame pure-function) | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

The planner replaces `7-XX-NN` with the actual plan/task IDs once the plan files are written. Cross-cutting unit tests (`mergeFrame`) live alongside the hook they test.

---

## Wave 0 Requirements

User FE Wave 0:
- [ ] `services/user-frontend/vitest.config.ts` — NEW (depends on `vitest@^4.1.5` install)
- [ ] `services/user-frontend/src/test/setup.ts` — NEW (jest-dom import + cleanup)
- [ ] `services/user-frontend/package.json` — devDeps for `vitest@^4.1.5 @testing-library/react@^16.3.2 @testing-library/jest-dom@^6.9.1 @testing-library/user-event@^14.6.1 jsdom@^29.1.1`
- [ ] `make test-user-frontend` Makefile target (delegate to `docker compose exec -T user-frontend npm run test`)

Admin FE Wave 0:
- [ ] `services/admin-frontend/vitest.config.ts` — NEW
- [ ] `services/admin-frontend/src/test/setup.ts` — NEW
- [ ] `services/admin-frontend/src/test/mockWebSocket.ts` — NEW (class with `dispatchEvent` + capture of `new WebSocket` calls for testing `useConversationStream`)
- [ ] `services/admin-frontend/src/test/renderWithQueryClient.tsx` — NEW
- [ ] `services/admin-frontend/package.json` — devDeps as above
- [ ] `make test-admin-frontend` + aggregate `make test-frontends` Makefile targets

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Edit takes effect on next user message | AGNT-05 | Cross-FE/backend behaviour; backend already verified in Phase 5 | Edit prompt in admin → send a new user message in user FE → confirm new behaviour reflects edited prompt without restart |
| Mobile responsive (real device or device emulator) | AFE-04, UFE-07 (Pitfall #23) | Hover-only states + virtual keyboard behaviour are real-device sensitive | Open both FE in Chrome DevTools mobile emulation (iPhone 14, Pixel 7); confirm sidebar collapses, tables become card lists or scroll, no hover-only blockers |
| Dark mode contrast across both FE | AFE-05, UFE-07 | Visual accent + colour theme parity needs human eye | Toggle dark mode in both FE; confirm accent colour matches; confirm WCAG AA contrast on text |
| Token rotation survives in user FE | UFE-03 | Cookie sliding-1h is wall-clock dependent | Open user FE; chat for >1h with idle gaps; confirm session persists without re-prompt |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags (Vitest run mode by default; never `vitest watch`)
- [ ] Feedback latency < 30s per FE
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
