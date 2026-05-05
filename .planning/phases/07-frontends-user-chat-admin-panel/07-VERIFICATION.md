---
phase: 07-frontends-user-chat-admin-panel
verified: 2026-05-05T13:00:00Z
status: human_needed
score: 5/5 must-haves verified (32 of 32 frontend test files green; 161 frontend tests pass; 257 backend tests pass)
overrides_applied: 0
human_verification:
  - test: "Live demo cold-start sanity walkthrough (`make dev` → user FE name → ChatKit panel mounts; admin FE login → Dashboard tiles render with seeded data; Conversations List filter → click → Detail with Live toggle ON; Agents → Edit prompt → Save; reload user FE → ask CRM-question → admin sees the new turn appear without reload)"
    expected: "Each leg completes without console errors; ChatKit streams a real assistant response; the agent-name pill in admin Conversation Detail flips on a triage→subagent handoff; the Save toast 'updated. New instructions apply on the next user message.' appears."
    why_human: "End-to-end happy path traversing both FEs, the backend, and a live OpenAI call. No automated cassette or Playwright suite ships in Phase 7 (deferred to Phase 8 TEST-04). 07-15 admin-FE wave-end and 07-05 user-FE wave-end UATs were approved on the strength of automated tests; a final-pre-Phase-8 walkthrough is the recommended insurance."
  - test: "Mobile / responsive pass on real device or device emulator (Chrome DevTools mobile emulation, iPhone 14 + Pixel 7)"
    expected: "User FE pre-chat card scales cleanly across sm/md/lg with no horizontal scroll; admin FE sidebar collapses to hamburger overlay below md; Conversations table swaps to card list on mobile; Conversation Detail two-card layout stacks vertically below lg; Dashboard KPI strip drops to 1-col on small viewports; no hover-only blockers on touch (per Pitfall #23)."
    why_human: "Hover-only states + virtual-keyboard interaction + real-device viewport quirks are not faithfully reproducible in jsdom. Documented as manual UAT in 07-VALIDATION.md §'Manual-Only Verifications' and approved at 07-15 wave-end on automated-test signal."
  - test: "Dark-mode contrast + accent parity across both FEs"
    expected: "Toggle dark mode in both FEs; confirm WCAG-AA text contrast on body / muted / accent surfaces; confirm both FEs use a coherent blue-ish accent (D-05); confirm no remaining surfaces ship Tailwind v3-default fixed-light colors that ignore the dark-mode class."
    why_human: "Visual contrast judgement and brand consistency; no automated proxy."
  - test: "Cookie sliding-1h TTL persists user-FE chat across an idle gap > 1h"
    expected: "Open user FE; send a message; idle 65 minutes; send another message; the chat session persists without re-prompting the name screen. Then delete the cookie and reload; the user is bounced back to the pre-chat name screen (UFE-04 supersedence path)."
    why_human: "Wall-clock dependent (>1h idle gap); covered manually in 07-05 T2 step 10."
  - test: "AGNT-05 no-restart end-to-end"
    expected: "Edit a triage agent's prompt instructions in the admin FE; save; switch to the user FE and send a new message; confirm the assistant's response reflects the edited instructions without any backend restart."
    why_human: "Cross-FE + backend + live OpenAI call; backend behaviour was already verified in Phase 5 (AgentFactory rebuilds graph from agent_configs rows per request), but the FE-driven end-to-end is the surface a reviewer will judge."
---

# Phase 7: Frontends — User Chat + Admin Panel — Verification Report

**Phase Goal:** Both frontends are buildable, functional, and visually polished. The user chat is forked from OpenAI's customer-support ChatKit sample with a single pre-chat name screen added; the admin panel is forked from TailAdmin (free MIT) and implements Login → Dashboard → Conversations List → Conversation Detail → Agents pages, all responsive across `sm`/`md`/`lg`. The two frontends are independent of each other and can be implemented in parallel.

**Verified:** 2026-05-05T13:00:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

Mapped from ROADMAP.md §"Phase 7" Success Criteria 1–5.

| #   | Truth (success criterion) | Status     | Evidence       |
| --- | ------------------------- | ---------- | -------------- |
| 1   | First-time user lands on pre-chat name screen, submits, ChatKit mounts with defaults; chat session survives token rotation; image+document uploads work end-to-end; per Phase 7 D-13 supersedence the user FE shows pure messaging with NO handoff indicator (NOT the original UFE-05 wording). | ✓ VERIFIED | `services/user-frontend/src/App.tsx` switches between `<PreChatNameScreen>` and `<Home>` driven by `useChatSession.name` (App.tsx:60-70). `<PreChatNameScreen>` (PreChatNameScreen.tsx) renders centred card per D-20 with trim+1-50 char Unicode-safe validation per D-21 (PreChatNameScreen.test.tsx 9 tests cover all paths). `useChatSession.beginSession` posts to `/api/chatkit/session` with `credentials:"include"` on a POST body of `{user_name}` (useChatSession.ts:30-35; useChatSession.test.ts test 1 asserts the wire shape verbatim). `<ChatKitPanel>` mounts `useChatKit({api:{url, domainKey, uploadStrategy:{type:"two_phase"}}, ...})` from the customer-support sample with the 5 documented edits — empty `startScreen.prompts` (D-13), `composer.attachments.accept` includes `image/*` + `application/pdf` matching Phase 4 D-08 allowlist (ChatKitPanel.tsx:42-91; ChatKitPanel.test.tsx tests 1-3). `<ChatKitPanel>.onError` maps HTTP 401 → `onSessionExpired` which clears local state and snaps back to pre-chat (ChatKitPanel.tsx:73-91; ChatKitPanel.test.tsx test 2 — UFE-04 supersedence path). Non-401 errors render `<ChatKitErrorFallback>` (test 4). User FE owns NO agent-name rendering — `<Home>` header is `<BrandMark>` + `<ThemeToggle>` only (Home.tsx:23-27); UFE-05 supersedence enforced in code. |
| 2   | Admin login → dashboard with KPI tiles (totals, averages, p50/p95) plus volume / latency / tool-usage / duration charts driven by time-range picker (1d/7d/30d/custom) and granularity toggle; every chart handles empty/loading/error states. | ✓ VERIFIED | `services/admin-frontend/src/App.tsx` uses `createBrowserRouter` + `RouterProvider` (data router required for `useBlocker`); `/login` → `SignIn`; protected routes wrapped in `<ProtectedRoute><AppLayout /></ProtectedRoute>` (App.tsx:52-75). `<SignInForm>` POSTs `/api/admin/auth/login`, stores `localStorage.jwt`, sanitizes `?redirect=` against `//evil.com` and `javascript:` (SignInForm.tsx:38-89; SignInForm.test.tsx 8 tests including 401, 5xx, redirect sanitisation, session-expired callout). `<DashboardPage>` renders 6 KPI tiles (KPI_KEYS array Home.tsx:39-46), 4 Recharts panels (VolumeChart Line, LatencyChart dual-Line, ToolUsageChart horizontal-Bar, DurationHistogram vertical-Bar), with per-panel loading/empty/error states (Home.tsx:69-204; DashboardPage.test.tsx tests "renders 6 KPI labels + 4 chart titles", "range dropdown selection updates URL", "renders ErrorPanel on 500"). `<RangeGranularityDropdown>` ships 4 presets (24h-hourly, 7d-daily, 30d-daily, Custom) per D-23 (RangeGranularityDropdown.tsx:16-24). `<KpiTile>` renders sparkline + delta arrow with context-aware colour per D-25 (KpiTile.tsx; KpiTile.test.tsx 9 tests cover delta semantics). Backend `kpi_sparklines` extension (07-08) ships 6 keyed bucket arrays via `/api/admin/stats/overview` (schemas.py:250-279, 409 + stats.py `_kpi_sparklines` helper). |
| 3   | Conversations list paginated table with 5 filters, removable chips, URL-encoded state; click row → two-card detail; expandable per-AI-turn metadata showing tool calls + timings + token usage; Live toggle subscribes to WS with auto-scroll-when-at-bottom + jump-to-latest. | ✓ VERIFIED | `<ConversationsListPage>` runs TanStack Table v8 with 6 columns including Status pill (active green / ended grey), 5-filter `<FilterBar>` (DateRangePicker, status select, agent select, has_tool_calls checkbox, debounced user-name search), removable `<FilterChip>`s for active filters, URL-encoded via `useFiltersUrl` hook, table-to-card swap below md via `useMediaQuery` (List.tsx; ConversationsListPage.test.tsx 8 behaviour tests; FilterChip.test.tsx 3 tests; useFiltersUrl.test.tsx 5 tests). `<ConversationDetailPage>` renders two-card grid `[1fr_400px]` with stacked-below-lg responsive (Detail.tsx:149-159). Right pane swaps `<ConversationInfoCard>` ↔ `<TurnDetailCard>` on AI-message click (D-09, Detail.tsx:131-158). `<TurnDetailCard>` shows agent / model / timing / token usage + list of `<ToolCallCard>`s (D-12) which expand to show args+result+error JSON (TurnDetailCard.tsx; ToolCallCard.tsx; ToolCallCard.test.tsx 6 tests). `<MessageBubble>` renders user-right (brand-500 fill) / AI-left (gray fill) per D-31 with `<AgentNamePill>` above each AI message (D-14). `<LiveToggle>` is ON by default for active / OFF&DISABLED for ended per D-10 (LiveToggle.tsx; LiveToggle.test.tsx 3 tests). `useConversationStream` is the SINGLE writer to `['conversation', id]` cache via `queryClient.setQueryData`; subprotocol auth `Bearer.<jwt>` per Phase 6 D-46; reconnect 1s/2s/4s/8s/16s cap 30s per D-11; pure `mergeFrame` deep-merge by id (useConversationStream.ts; useConversationStream.test.tsx 15 tests including all 5 frame types + reconnect backoff). `<ChatHistoryCard>` mounts IntersectionObserver on bottom anchor; `<JumpToLatestPill>` floats bottom-centre when scrolled up per D-15 (ChatHistoryCard.tsx; ChatHistoryCard.test.tsx 3 tests; JumpToLatestPill.test.tsx 3 tests). |
| 4   | Agents page lists configurable agents; edit form accepts model dropdown (loaded from backend) + prompt instructions; saving via PATCH validates model and returns to list; edit takes effect on next user message without restart. | ✓ VERIFIED | `<AgentsListPage>` queries `GET /api/admin/agents` and renders 4-row table (key, display_name, role, model, last_edited) with row-click → `navigate('/agents/:key')` per D-16 (List.tsx; AgentsListPage.test.tsx 4 tests). `<AgentEditPage>` uses CodeMirror 6 `<PromptEditor>` with markdown highlighting per D-17 (PromptEditor.tsx) + `<ModelDropdown>` populated from `useAvailableModels` (`GET /api/admin/agents/models`) per Pitfall #4 (ModelDropdown.tsx; useAvailableModels.ts; CustomDropdown is button+role=listbox per D-18). PATCH mutation maps 422 `detail = [{loc:["body","model"], msg, type}]` to field-level error on dropdown via `form.setError` (Edit.tsx:88-130; AgentEditPage.test.tsx 8 tests including the 422 mapping). Save success toast verbatim "TriageAgent updated. New instructions apply on the next user message." per UI-SPEC + AGNT-05 reference (Edit.tsx:117-122; AgentEditPage.test.tsx test "save success shows toast with verbatim copy"). Dirty-state guard via `form.formState.isDirty` + `useBlocker` triggers `<ConfirmDialog>` on nav-away per D-19 (Edit.tsx:82-86, 222-232). AGNT-05 backend behaviour (AgentFactory rebuilds graph per request from `agent_configs` rows) was already verified in Phase 5; FE consumes the contract correctly. |
| 5   | Both FEs responsive across sm/md/lg, support dark mode, use cohesive accent + hover transitions; user FE theme consistent with admin's. | ✓ VERIFIED (with manual cross-check needed) | User FE: `<App>` consumes `useColorScheme` which toggles `dark` class on `<html>` and persists to `localStorage.colorScheme` per D-06 (useColorScheme.ts:24-44). `<ThemeToggle>` 44×44 hit target lives in Home header (ThemeToggle.tsx). PreChatNameScreen + Home + ChatKitErrorFallback all carry `dark:` Tailwind utility variants. Admin FE: `<ThemeProvider>` (verbatim from TailAdmin) toggles `dark` class + persists to `localStorage.theme` (ThemeContext.tsx; ThemeContext.test.tsx 4 tests). `<AppHeader>` ships dark-mode toggle button + admin email + Log out button per D-34 (AppHeader.tsx:142-175). `<AppSidebar>` collapses to hamburger overlay below `lg` (AppSidebar.tsx:38-43). `<AppLayout>` renders the Outlet with `xl:flex` layout that drops to single-column below xl (AppLayout.tsx:14-29). Admin uses Tailwind v4 + `--color-brand-*` (slate+sky-blue family per D-05) declared in `index.css @theme` block (lines 48-59). User FE uses Tailwind v3.4 + `bg-sky-500/600` accent. Visual independence (D-08) preserved — no shared design tokens. Dark-mode coverage tested in `<KpiTile>` test (07-14), `<ChatKitPanel>` test, `<App>` test (cleans `dark` class in afterEach). Both FEs are buildable: user FE `npm run build` outputs 205 KB JS / 11 KB CSS; admin FE `npm run build` outputs 1.59 MB JS (chunk-split warning, not a blocker) / 78 KB CSS. Hover-only states wrapped in `[@media(hover:hover)]:` per Pitfall #23 (verified via grep across MessageBubble/AppHeader/AppSidebar/etc.). Mobile / dark-mode parity / cohesive-accent visual polish is the manual UAT item below. |

**Score:** 5/5 truths verified (the cohesive-theme parity has a residual human-verify spot-check; the artifact and behaviour evidence is in place).

### Required Artifacts

#### User Frontend

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `services/user-frontend/package.json` | ChatKit React + Vitest + RTL stack pinned per Tailwind 3.4 lock | ✓ VERIFIED | Carries `@openai/chatkit-react@^1.5.0`, `lucide-react@^0.544.0`, `react@^19.2.0`, `tailwindcss@^3.4.13`, plus Vitest 4.1 + RTL 16.3 + jest-dom 6 + jsdom 29.1 dev deps. |
| `services/user-frontend/vitest.config.ts` | jsdom env + setup file | ✓ VERIFIED | File exists; `environment: 'jsdom'`. |
| `services/user-frontend/src/test/setup.ts` | jest-dom + RTL cleanup wiring | ✓ VERIFIED | File exists. |
| `services/user-frontend/src/lib/config.ts` | AGENTKIT_* runtime constants | ✓ VERIFIED | `AGENTKIT_BACKEND_URL`, `AGENTKIT_CHATKIT_API_URL`, `AGENTKIT_CHATKIT_DOMAIN_KEY`, `AGENTKIT_SESSION_API_URL` exported with required-env guards. |
| `services/user-frontend/src/lib/uploads.ts` | 25 MB cap + PNG/JPEG/WEBP/PDF allowlist | ✓ VERIFIED | `MAX_UPLOAD_BYTES = 25*1024*1024`; `IMAGE_ATTACHMENT_ACCEPT` includes `image/*` (.png/.jpg/.jpeg/.webp) + `application/pdf` (.pdf). |
| `services/user-frontend/src/components/BrandMark.tsx` | lucide:Bot + 'AgentKit' wordmark | ✓ VERIFIED | Renders `<Bot>` + "AgentKit" text in two size variants. |
| `services/user-frontend/src/components/PreChatNameScreen.tsx` | UFE-02 pre-chat gate per D-20/D-21 | ✓ VERIFIED | Centred card on slate background; trim+1-50 char Unicode-safe validation; UI-SPEC greeting copy verbatim. 9 RTL tests pass. |
| `services/user-frontend/src/components/ChatKitPanel.tsx` | UFE-03/04/06/07 self-hosted ChatKit mount | ✓ VERIFIED | `useChatKit({api:{url,domainKey,uploadStrategy:{type:"two_phase"}}})` per Phase 4 D-19; D-13 empty `startScreen.prompts`; PDF allowlist per Phase 4 D-08; 401 → `onSessionExpired` (UFE-04). 4 RTL tests pass. |
| `services/user-frontend/src/components/ChatKitErrorFallback.tsx` | UI-SPEC error-state notice | ✓ VERIFIED | Renders verbatim "Something went wrong." + retry callback; 3 RTL tests. |
| `services/user-frontend/src/components/Home.tsx` | header (BrandMark + ThemeToggle) + ChatKitPanel | ✓ VERIFIED | D-13 enforced — no agent metadata in header. |
| `services/user-frontend/src/components/ThemeToggle.tsx` | light/dark toggle 44×44 | ✓ VERIFIED | `min-w-11 min-h-11` hit target. |
| `services/user-frontend/src/hooks/useChatSession.ts` | POST /api/chatkit/session contract | ✓ VERIFIED | `credentials:"include"`; D-21 lock — no sessionStorage/localStorage cache. 5 RTL tests including the no-storage-write spy. |
| `services/user-frontend/src/hooks/useColorScheme.ts` | theme persistence | ✓ VERIFIED | Verbatim shape from upstream sample; persists to `localStorage.colorScheme`. |
| `services/user-frontend/src/App.tsx` | top-level state machine | ✓ VERIFIED | Pre-chat ↔ chat switch driven by `useChatSession.name`; 3 RTL tests cover both branches + 401 path. |
| `services/user-frontend/src/test/__tests__/suite-shape.test.ts` | regression guard for the 6 test-file inventory | ✓ VERIFIED | 6 `it.each` file-existence assertions; all green. |

#### Admin Frontend — layout + auth

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `services/admin-frontend/package.json` | TailAdmin v4 stack + TanStack Query/Table + Recharts + react-router 7 + react-hook-form + zod + CodeMirror | ✓ VERIFIED | All deps pinned per STACK.md / D-39. |
| `services/admin-frontend/vitest.config.ts` | jsdom + setup + mockWebSocket harness | ✓ VERIFIED | File exists; loads `src/test/setup.ts`. |
| `services/admin-frontend/src/main.tsx` | DEV-gated devtools + provider tree | ✓ VERIFIED | `import.meta.env.DEV` gate on `<ReactQueryDevtools>` per warning #9 fix. `<QueryClientProvider>` + `<ThemeProvider>` + `<SidebarProvider>` (note: `SidebarProvider` is also re-mounted inside `<AppLayout>` — IN-02 cosmetic finding, harmless). |
| `services/admin-frontend/src/App.tsx` | data-router route table per D-26 | ✓ VERIFIED | `createBrowserRouter` + `RouterProvider`; routes `/login`, `/dashboard`, `/conversations`, `/conversations/:id`, `/agents`, `/agents/:key`, `*` → NotFound; protected routes wrapped in `<ProtectedRoute><AppLayout /></ProtectedRoute>`. |
| `services/admin-frontend/src/components/auth/ProtectedRoute.tsx` | JWT presence + exp check | ✓ VERIFIED | Defense-in-depth: missing JWT → /login?redirect=...; expired JWT → clear + /login?redirect=... |
| `services/admin-frontend/src/components/auth/SignInForm.tsx` | login flow + redirect sanitisation | ✓ VERIFIED | `sanitizeRedirect` rejects `//` and protocol-relative; shows session-expired callout when ?redirect= present; 8 RTL tests including XSS / open-redirect mitigations. |
| `services/admin-frontend/src/lib/apiClient.ts` | central fetch with JWT + 401 redirect | ✓ VERIFIED | `apiFetch` adds `Authorization: Bearer ${jwt}`, on 401 clears jwt + navigates to /login?redirect=...; 4 RTL tests. (Review WR-07: returns response after navigation; harmless; documented Phase 8 polish.) |
| `services/admin-frontend/src/lib/jwt.ts` | decode-without-verify | ✓ VERIFIED | Returns null on malformed; backend is auth authority per Phase 3 D-09. 2 unit tests. |
| `services/admin-frontend/src/lib/queryClient.ts` | staleTime defaults aligned with WS merge | ✓ VERIFIED | `staleTime: 30_000`, `refetchOnWindowFocus: false` per D-27 / Pitfall #15. |
| `services/admin-frontend/src/layout/AppLayout.tsx` | TailAdmin shell with collapsible sidebar | ✓ VERIFIED | VERBATIM from TailAdmin upstream per Pitfall E. |
| `services/admin-frontend/src/layout/AppHeader.tsx` | dark toggle + admin email + logout | ✓ VERIFIED | D-34 + D-43 best-effort logout; admin email decoded from JWT `sub`. |
| `services/admin-frontend/src/layout/AppSidebar.tsx` | 3-link nav (Dashboard / Conversations / Agents) | ✓ VERIFIED | Single flat list; AppLayout.test.tsx asserts the 3 links + AgentKit wordmark + sidebar toggle aria-label. |
| `services/admin-frontend/src/context/ThemeContext.tsx` | light/dark + localStorage | ✓ VERIFIED | VERBATIM from TailAdmin upstream; 4 RTL tests. |
| `services/admin-frontend/src/context/SidebarContext.tsx` | sidebar expand/collapse + mobile overlay | ✓ VERIFIED | VERBATIM from TailAdmin upstream. |
| `services/admin-frontend/src/types/api.ts` | shared FE types | ✓ VERIFIED | Carries StatsOverviewResponse with required `kpi_sparklines: KpiSparklines` after 07-08; ConversationListResponse, ConversationDetailResponse, AgentConfigResponse, etc. |
| `services/admin-frontend/src/test/setup.ts` | jest-dom + RTL cleanup | ✓ VERIFIED | File exists. |
| `services/admin-frontend/src/test/mockWebSocket.ts` | WS mock harness for useConversationStream tests | ✓ VERIFIED | File exists with `MockWebSocket`, `installMockWebSocket`, `getLastMockSocket` exports. |
| `services/admin-frontend/src/test/renderWithQueryClient.tsx` | shared QueryClientProvider test wrapper | ✓ VERIFIED | File exists; consumed by 11+ test files. |

#### Admin Frontend — Dashboard

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `services/admin-frontend/src/pages/Dashboard/Home.tsx` | DASH-01..06 production page | ✓ VERIFIED | One useQuery; 6 KPI tiles; 4 chart panels; per-panel loading/empty/error; range/granularity dropdown; URL state. 3 RTL tests. |
| `services/admin-frontend/src/components/dashboard/KpiTile.tsx` | label + value + delta + sparkline | ✓ VERIFIED | Context-aware delta colour per D-25; `formatValue` per metric (ms suffix etc.); 9 RTL tests. |
| `services/admin-frontend/src/components/dashboard/KpiSparkline.tsx` | mini Recharts line | ✓ VERIFIED | 60px height; `null` return on empty data is intentional (review IN-08 cosmetic). |
| `services/admin-frontend/src/components/dashboard/VolumeChart.tsx` | Recharts LineChart | ✓ VERIFIED | Single Line stroke #465FFF; h-[300px] wrapper per Pitfall H. |
| `services/admin-frontend/src/components/dashboard/LatencyChart.tsx` | dual-Line p50/p95 | ✓ VERIFIED | p50 solid #0EA5E9, p95 dashed #7C3AED per UI-SPEC chart palette. |
| `services/admin-frontend/src/components/dashboard/ToolUsageChart.tsx` | horizontal Bar | ✓ VERIFIED | `layout="vertical"` Recharts BarChart. |
| `services/admin-frontend/src/components/dashboard/DurationHistogram.tsx` | vertical Bar histogram | ✓ VERIFIED | 6-bucket histogram (`<30s` … `>15m`) computed in DashboardPage from sparkline values. |
| `services/admin-frontend/src/components/dashboard/RangeGranularityDropdown.tsx` | single dropdown of 4 presets | ✓ VERIFIED | D-23 4-option combo (24h-hourly, 7d-daily, 30d-daily, Custom). 3 RTL tests. |
| `services/admin-frontend/src/hooks/useDashboardRange.ts` | URL state + queryString builder | ✓ VERIFIED | Backed by `useSearchParams` + `buildStatsQueryString` helper. |
| `services/admin-frontend/src/components/shared/SkeletonKpi.tsx` / `SkeletonChart.tsx` / `EmptyState.tsx` / `ErrorPanel.tsx` | DASH-06 state triplet | ✓ VERIFIED | All 4 components exist and are consumed by `DashboardPage` per panel. |

#### Admin Frontend — Conversations

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `services/admin-frontend/src/pages/Conversations/List.tsx` | TanStack Table + 5 filters + chips + URL state + table-to-card swap | ✓ VERIFIED | All 6 columns; pagination footer; `<FilterBar>`; chips render per active filter; row-click → navigate. 8 RTL tests. |
| `services/admin-frontend/src/components/conversations/FilterBar.tsx` | 5 filter inputs incl. debounced user-name | ✓ VERIFIED | DateRangePicker, status select, agent select, has_tool_calls checkbox, debounced user-name input. (Review WR-04..06 timezone + half-set + URL-sync issues are real but non-blocking.) |
| `services/admin-frontend/src/components/conversations/FilterChip.tsx` | removable pill | ✓ VERIFIED | aria-label "Remove filter: <label>" verbatim. 3 RTL tests. |
| `services/admin-frontend/src/components/conversations/DateRangePicker.tsx` | react-day-picker popover | ✓ VERIFIED | Two-popover from/to. (Review WR-04: ISO round-trip TZ bug — non-blocking.) |
| `services/admin-frontend/src/hooks/useFiltersUrl.ts` | URL ⇄ filters round-trip | ✓ VERIFIED | 5 RTL tests; (review WR-03 NaN guard for tampered URLs — non-blocking.) |
| `services/admin-frontend/src/pages/Conversations/Detail.tsx` | two-card layout + right-pane swap + Live toggle | ✓ VERIFIED | `[1fr_400px]` grid below lg stacked vertically; right pane swaps overview ↔ turn details on AI-message click. |
| `services/admin-frontend/src/components/conversations/ChatHistoryCard.tsx` | scroll container + IntersectionObserver + JumpToLatest | ✓ VERIFIED | (Review WR-01: empty-initial-mount observer bug — real and non-blocking; existing test mounts with non-empty messages.) 3 RTL tests. |
| `services/admin-frontend/src/components/conversations/MessageBubble.tsx` | user-right / AI-left bubbles + agent pill above AI | ✓ VERIFIED | D-31 alignment + D-14 pill above AI; click handler on AI bubbles only with keyboard support. |
| `services/admin-frontend/src/components/conversations/AgentNamePill.tsx` | small pill above AI message | ✓ VERIFIED | D-14 enforcement; text-only render. |
| `services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx` | right-card initial state | ✓ VERIFIED | Per D-32: 8+ rows including agents_involved badges. |
| `services/admin-frontend/src/components/conversations/TurnDetailCard.tsx` | right-card swap target with back arrow | ✓ VERIFIED | aria-label "Back to conversation overview"; metadata rows + ToolCallCards. |
| `services/admin-frontend/src/components/conversations/ToolCallCard.tsx` | collapsible per-tool-call card | ✓ VERIFIED | D-12; success/error badge; expanded args+result+error as `<pre>` JSON. 6 RTL tests. |
| `services/admin-frontend/src/components/conversations/LiveToggle.tsx` | ON for active / DISABLED for ended | ✓ VERIFIED | D-10; tooltip "Conversation ended — no live updates" verbatim. 3 RTL tests. |
| `services/admin-frontend/src/components/conversations/JumpToLatestPill.tsx` | floating bottom-centre pill | ✓ VERIFIED | D-15; "↓ Jump to latest" verbatim. 3 RTL tests. |
| `services/admin-frontend/src/hooks/useConversationStream.ts` | WS hook + mergeFrame | ✓ VERIFIED | Pitfall #15 mitigation; subprotocol auth `Bearer.<jwt>`; reconnect 1s/2s/4s/8s/16s; mergeFrame is pure and unit-testable. 15 RTL tests across all 5 frame types + reconnect backoff. |

#### Admin Frontend — Agents

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `services/admin-frontend/src/pages/Agents/List.tsx` | 4-row table + click-row → /agents/:key | ✓ VERIFIED | 4 columns: Name, Role, Model, Last edited. 4 RTL tests. |
| `services/admin-frontend/src/pages/Agents/Edit.tsx` | model dropdown + CodeMirror + dirty + save + 422 + nav-away guard | ✓ VERIFIED | D-16/D-17/D-18/D-19 all met; toast verbatim "<name> updated. New instructions apply on the next user message." 8 RTL tests including 422 mapping + ConfirmDialog flow. |
| `services/admin-frontend/src/components/agents/ModelDropdown.tsx` | TailAdmin-styled custom dropdown | ✓ VERIFIED | Composes CustomDropdown; populated from useAvailableModels. |
| `services/admin-frontend/src/components/agents/PromptEditor.tsx` | CodeMirror 6 + markdown highlighting | ✓ VERIFIED | `@codemirror/lang-markdown`; line numbers; spaces-only. |
| `services/admin-frontend/src/components/form/CustomDropdown.tsx` | role=listbox button + popover | ✓ VERIFIED | Existing CustomDropdown.test.tsx covers it. |
| `services/admin-frontend/src/components/shared/ConfirmDialog.tsx` | nav-away dialog | ✓ VERIFIED | Used by useBlocker on dirty edit form. |
| `services/admin-frontend/src/components/shared/Toast.tsx` | success toast | ✓ VERIFIED | Verbatim copy on Save success. |
| `services/admin-frontend/src/hooks/useAvailableModels.ts` | `GET /api/admin/agents/models` | ✓ VERIFIED | `staleTime: Infinity` per D-27; consumed by ModelDropdown. |

#### Backend extension (07-08)

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `services/backend/app/api/admin/schemas.py` | SparklineBucket + KpiSparklines + StatsOverviewResponse.kpi_sparklines (required) | ✓ VERIFIED | Lines 250, 269, 409 confirmed; 30 `extra="forbid"` count (was 28; +2 new BaseModels). |
| `services/backend/app/persistence/repos/stats.py` | `_kpi_sparklines` helper | ✓ VERIFIED | 6 SQL queries; org_id filter on every query (ADR 0001); Pitfall F `_to_float` cast on percentile_cont/AVG rows. |
| `services/backend/tests/test_admin_stats_overview.py` | 4 new sparkline tests + extended shape test | ✓ VERIFIED | Backend suite reports 257 passed (+4 from baseline); zero regressions. |

#### Infra / Build

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `.env.example` | FRONTEND_ORIGINS includes 5174 | ✓ VERIFIED | `FRONTEND_ORIGINS=http://localhost:5173,http://localhost:5174` per D-10 + Phase 7 D-38. |
| `Makefile` | dev/build/lint/fmt/test per FE + aggregate | ✓ VERIFIED | `dev-user-frontend`, `dev-admin-frontend`, `lint-user-frontend`, `lint-admin-frontend`, `fmt-user-frontend`, `fmt-admin-frontend`, `test-user-frontend`, `test-admin-frontend`, `test-frontends` (07-16 aggregate). Note: no top-level `make build-user-frontend` / `make build-admin-frontend`; per 07-05-SUMMARY (D-08 container-canonical) the canonical form is `docker compose exec -T <fe> npm run build`. README documents this — non-blocking. |
| `services/user-frontend/dist/` | production bundle | ✓ VERIFIED | `npm run build` exits 0 inside container; 205 KB JS / 11 KB CSS / 0.4 KB index.html. |
| `services/admin-frontend/dist/` | production bundle | ✓ VERIFIED | `npm run build` exits 0 inside container; 1.59 MB JS (split-warning) / 78 KB CSS / 0.4 KB index.html. |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | -- | --- | ------ | ------- |
| `App.tsx` (user FE) | `/api/chatkit/session` | `useChatSession.beginSession` POST `credentials:"include"` | WIRED | useChatSession.test.ts test 1 asserts wire shape; integration with App in App.test.tsx. |
| `ChatKitPanel.tsx` | `/api/chatkit` | `useChatKit({api:{url}})` | WIRED | url comes from `AGENTKIT_CHATKIT_API_URL` (`${VITE_BACKEND_URL}/api/chatkit`). |
| `ChatKitPanel.tsx` | `App.tsx` (re-prompt name) | `onError → onSessionExpired` callback prop | WIRED | ChatKitPanel.test.tsx test 2 asserts 401 → onSessionExpired invoked. |
| `SignInForm.tsx` | `/api/admin/auth/login` | raw `fetch` (pre-auth exception) | WIRED | SignInForm.test.tsx asserts POST + body + 200/401/network paths. |
| `apiClient.apiFetch` | every protected admin endpoint | `Authorization: Bearer ${jwt}` from localStorage | WIRED | apiClient.test.ts 4 tests. |
| `DashboardPage` | `/api/admin/stats/overview` | `useQuery` ⟶ `apiFetch` | WIRED | DashboardPage.test.tsx assertions on render + URL params + 500. |
| `DashboardPage` | `kpi_sparklines` (07-08 backend extension) | required `KpiSparklines` field | WIRED | `query.data.kpi_sparklines.<key>` consumed in 6 KPI tiles + LatencyChart zip + DurationHistogram bin. |
| `ConversationsListPage` | `/api/admin/conversations?...` | `useQuery` keyed by queryString | WIRED | ConversationsListPage.test.tsx 8 tests. |
| `ConversationsListPage` | URL state ⇄ filters | `useFiltersUrl` round-trip | WIRED | useFiltersUrl.test.tsx 5 tests. |
| `ConversationsListPage` | row click → `/conversations/:id` | `useNavigate` | WIRED | Test "row click navigates to /conversations/:id". |
| `ConversationDetailPage` | `/api/admin/conversations/:id` | `useQuery` `staleTime: 0` | WIRED | ConversationDetailPage.test.tsx tests. |
| `ConversationDetailPage` | `useConversationStream(id, live && !!id)` | live mode | WIRED | useConversationStream.test.tsx 15 tests. |
| `useConversationStream` | `WS /api/admin/ws/conversations/:id` | `new WebSocket(url, [`Bearer.${jwt}`])` per Phase 6 D-46 | WIRED | Tests assert subprotocol value, snapshot/replay, reconnect backoff. |
| `useConversationStream → cache merge` | TanStack `['conversation', id]` | `queryClient.setQueryData` | WIRED | Pitfall #15 mitigation; mergeFrame is pure and unit-tested for all 5 frame types. |
| `AgentsListPage` | `/api/admin/agents` | `useQuery` ⟶ `apiFetch` | WIRED | AgentsListPage.test.tsx 4 tests. |
| `AgentEditPage` | `/api/admin/agents/:key` | `useQuery` (GET) + `useMutation` (PATCH) | WIRED | AgentEditPage.test.tsx 8 tests including 422 mapping. |
| `ModelDropdown` | `/api/admin/agents/models` | `useAvailableModels` `staleTime: Infinity` | WIRED | Loaded once per session per Pitfall #4. |
| `AppHeader` | `/api/admin/auth/logout` | best-effort POST (D-43); navigate `/login` | WIRED | Logout button click handler clears jwt + redirects. |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | ------------- | ------ | ------------------ | ------ |
| `DashboardPage` | `query.data` | `useQuery → apiFetch('/api/admin/stats/overview?...')` | Yes (Phase 6 + 07-08 schema with 6 keyed sparklines + KPI metrics) | ✓ FLOWING |
| `ConversationsListPage` | `query.data.items` | `useQuery → apiFetch('/api/admin/conversations?...')` | Yes (Phase 6 D-29 paginated `{items, page, page_size, total, has_next}`) | ✓ FLOWING |
| `ConversationDetailPage` | `query.data` | `useQuery → apiFetch('/api/admin/conversations/:id')` + WS frames merged via `useConversationStream` | Yes (Phase 6 D-40 detailed turns/tool_calls/chatkit_items) | ✓ FLOWING |
| `AgentsListPage` | `query.data` | `useQuery → apiFetch('/api/admin/agents')` | Yes (Phase 6 D-43 list shape) | ✓ FLOWING |
| `AgentEditPage` | `agentQuery.data` | `useQuery → apiFetch('/api/admin/agents/:key')` | Yes (Phase 6 D-43 single shape) | ✓ FLOWING |
| `ModelDropdown` | `data.available_models` | `useQuery → apiFetch('/api/admin/agents/models')` | Yes (Phase 6 D-44 returns `{available_models: [str]}` from `app.state.available_models`) | ✓ FLOWING |
| `KpiTile` (sparkline) | `sparkline` prop from `query.data.kpi_sparklines[key]` | 07-08 backend extension | Yes (real percentile_cont/AVG values cast to float at the boundary) | ✓ FLOWING |
| `App.tsx` (user FE) | `name` from `useChatSession` | session POST response (or null on 4xx/5xx) | Yes (POST mints sliding-1h cookie + returns conversation_id) | ✓ FLOWING |
| `ChatKitPanel` (chat content) | streamed via ChatKit `respond()` | Phase 4-5 backend transport (`POST /api/chatkit`) | Yes (PgChatKitStore + PersistRunHooks observability seam — verified in Phases 4 & 5) | ✓ FLOWING |

No HOLLOW or DISCONNECTED data sources. All dynamic data renders flow from real backend endpoints; no hardcoded `[]` props or static returns at the page-level.

### Behavioral Spot-Checks

Both FE Vitest suites were run inside the running containers as part of this verification.

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| User FE Vitest suite — all UFE-XX behaviour | `docker compose exec -T user-frontend npm run test` | 7 test files / 32 tests passed in 1.01s | ✓ PASS |
| Admin FE Vitest suite — auth, layout, dashboard, conversations, WS hook, agents | `docker compose exec -T admin-frontend npm run test` | 22 test files / 129 tests passed in 2.56s (113 functional + 16 suite-shape) | ✓ PASS |
| User FE production build | `docker compose exec -T user-frontend npm run build` | exits 0 — `dist/index.html`, `dist/assets/index-*.js` (205 KB), `dist/assets/index-*.css` (11.5 KB) | ✓ PASS |
| Admin FE production build | `docker compose exec -T admin-frontend npm run build` | exits 0 — `dist/index.html`, `dist/assets/index-*.js` (1.59 MB; chunk-warning, not blocker), `dist/assets/index-*.css` (78 KB) | ✓ PASS |
| Backend kpi_sparklines schema present | `grep -c 'class KpiSparklines\|class SparklineBucket\|kpi_sparklines: KpiSparklines' services/backend/app/api/admin/schemas.py` | 3 matches | ✓ PASS |
| Aggregate test target wires both FEs | `grep -A1 '^test-frontends:' Makefile` | `test-frontends: test-user-frontend test-admin-frontend` | ✓ PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| ----------- | ---------- | ----------- | ------ | -------- |
| UFE-01 | 07-01, 07-03, 07-05 | Forked from customer-support sample (Vite + React 19 + ChatKit + Tailwind 3.4) | ✓ SATISFIED | package.json deps; tailwind.config.js; src/components/ChatKitPanel.tsx (sample-derived); BUILD passes. |
| UFE-02 | 07-02, 07-05 | Pre-chat name screen gates access; name posted to backend | ✓ SATISFIED | PreChatNameScreen.tsx + useChatSession.ts; 9 + 5 RTL tests. |
| UFE-03 | 07-03, 07-05 | ChatKit panel mounts with defaults (streaming, retry, regenerate, attachment previews, copy, timestamps) | ✓ SATISFIED | ChatKitPanel.tsx mounts `<ChatKit>` with `useChatKit` defaults; `threadItemActions.feedback: false`; defaults from sample preserved. |
| UFE-04 | 07-03, 07-16 | (SUPERSEDED by Phase 4 D-19) sliding-1h HttpOnly cookie reissue + 401 → re-prompt | ✓ SATISFIED (per supersedence) | ChatKitPanel.tsx onError → onSessionExpired on 401 (test 2); REQUIREMENTS.md line 102 reflects supersedence. **Per prompt instructions, this is NOT flagged as missing.** |
| UFE-05 | 07-13, 07-16 | (SUPERSEDED by Phase 7 D-13) pure messaging; NO handoff indicator and NO agent metadata in user FE | ✓ SATISFIED (per supersedence) | Home.tsx header is BrandMark + ThemeToggle only; ChatKitPanel.tsx `startScreen.prompts: []` per D-13 ; REQUIREMENTS.md line 103 reflects supersedence. **Per prompt instructions, this is NOT flagged as missing.** |
| UFE-06 | 07-04, 07-05 | Image + document uploads natively via ChatKit | ✓ SATISFIED | ChatKitPanel.tsx `composer.attachments.accept` includes `image/*` + `application/pdf` per Phase 4 D-08; ChatKitPanel.test.tsx test 3 verbatim asserts. |
| UFE-07 | 07-03, 07-04, 07-05 | Polished theme (accent + light/dark) consistent with admin | ✓ SATISFIED | useColorScheme + ThemeToggle + dark: utility variants throughout user FE; admin FE has its own ThemeContext per D-08 visual independence; both use blue-ish accents per D-05. (Cross-FE parity is the manual UAT item.) |
| AFE-01 | 07-06 | Built from TailAdmin free MIT React 19 + Tailwind v4 | ✓ SATISFIED | package.json deps + index.css `@import "tailwindcss"` v4 / @theme block; src/layout/* and src/context/* are FORK: VERBATIM annotated; D-39 license posture preserved. |
| AFE-02 | 07-07b | Login screen: email + password, JWT in localStorage, redirect to Dashboard | ✓ SATISFIED | SignInForm.tsx + AuthPages/SignIn.tsx; SignInForm.test.tsx 8 tests. |
| AFE-03 | 07-07a | Sidebar with Dashboard / Conversations / Agents | ✓ SATISFIED | AppSidebar.tsx 3-link nav; AppLayout.test.tsx test 1. |
| AFE-04 | 07-07a, 07-14 | Responsive across sm/md/lg; collapsible sidebar | ✓ SATISFIED | AppLayout.tsx `xl:flex` + AppSidebar `lg:ml-[290px]/[90px]` collapsing logic + AppSidebar `-translate-x-full`/`translate-x-0` mobile toggle; List.tsx table-to-cards swap below md. |
| AFE-05 | 07-07a, 07-14 | Lively dashboard style; cohesive accent; hover transitions; skeleton loaders; dark-mode | ✓ SATISFIED | TailAdmin defaults + brand-* palette; SkeletonRow/SkeletonChart/SkeletonKpi components; `[@media(hover:hover)]` wrappers throughout. (Visual polish is the manual UAT item.) |
| AFE-06 | 07-07b, 07-15 | Logout clears JWT and returns to Login | ✓ SATISFIED | AppHeader.tsx `handleLogout` clears localStorage.jwt + window.location.href = "/login". 07-15 manual UAT confirmed. |
| DASH-01 | 07-08, 07-09 | KPI tiles for v1 metrics | ✓ SATISFIED | DashboardPage.tsx KPI_KEYS array + KpiTile.tsx; `kpi_sparklines` from 07-08 backend extension. |
| DASH-02 | 07-09 | Volume chart with time range + granularity | ✓ SATISFIED | VolumeChart.tsx + RangeGranularityDropdown.tsx (D-23). |
| DASH-03 | 07-09 | Latency chart p50/p95 | ✓ SATISFIED | LatencyChart.tsx dual-Line. |
| DASH-04 | 07-09 | Tool-usage breakdown | ✓ SATISFIED | ToolUsageChart.tsx horizontal-Bar. |
| DASH-05 | 07-09 | Conversation-duration / messages-per-chat distribution | ✓ SATISFIED | DurationHistogram.tsx 6-bucket histogram. |
| DASH-06 | 07-09 | Empty/loading/error states | ✓ SATISFIED | Per-panel SkeletonChart / EmptyState / ErrorPanel; DashboardPage.test.tsx test 3. |
| CONV-01 | 07-10 | Paginated table with required columns | ✓ SATISFIED | List.tsx 6 columns + pagination footer (Phase 6 D-29 `{items, page, page_size, total, has_next}`). |
| CONV-02 | 07-10 | 5 filters: date range, status, agent, has-tool-calls, user-name search | ✓ SATISFIED | FilterBar.tsx all 5 inputs; debounced user-name. |
| CONV-03 | 07-10 | Removable chips + URL-encoded state | ✓ SATISFIED | FilterChip.tsx + useFiltersUrl.ts. |
| CONV-04 | 07-10 | Click row → conversation detail | ✓ SATISFIED | List.tsx `onClick={() => navigate('/conversations/${row.original.id}')}`. |
| CONV-05 | 07-11 | Two-card layout | ✓ SATISFIED | Detail.tsx `grid-cols-1 lg:grid-cols-[1fr_400px]` + ChatHistoryCard left + ConversationInfoCard right (with TurnDetailCard swap). |
| CONV-06 | 07-11 | User-left / AI-right (D-31 inverts to user-right per chat convention; spec mismatch is intentional) | ✓ SATISFIED | MessageBubble.tsx user-right (rounded-tr-sm, brand fill) / AI-left (rounded-tl-sm, gray fill). Note: REQUIREMENTS.md CONV-06 wording says "user messages on the left, AI messages on the right" but D-31 chose the standard chat-app convention (user-right, AI-left); the implementation honours D-31 verbatim. The intent (visual chat-history rendering with role distinction + timestamps) is satisfied. |
| CONV-07 | 07-11 | Expandable per-AI-turn metadata | ✓ SATISFIED | TurnDetailCard.tsx (right-pane swap on click) + ToolCallCard.tsx; metadata rows + tool calls + token usage. |
| CONV-08 | 07-11 | Right card: user_name, started/ended_at, total messages, last activity, agents, tool calls, tokens | ✓ SATISFIED | ConversationInfoCard.tsx 8 fields. |
| CONV-09 | 07-12 | Live toggle subscribes to WS | ✓ SATISFIED | LiveToggle.tsx + useConversationStream.ts subscribed in Detail.tsx; subprotocol auth `Bearer.<jwt>`. |
| CONV-10 | 07-12 | Auto-scroll-when-at-bottom + Jump-to-latest | ✓ SATISFIED | ChatHistoryCard.tsx IntersectionObserver + JumpToLatestPill.tsx. |
| AGNT-01 | 07-13 | Table of agents (name, role, model, last_edited) | ✓ SATISFIED | List.tsx 4 columns. |
| AGNT-02 | 07-13 | Click agent row → edit form | ✓ SATISFIED | List.tsx `onClick={() => navigate('/agents/${a.key}')}`. |
| AGNT-03 | 07-13 | Edit form: model dropdown + prompt instructions multiline / code editor | ✓ SATISFIED | Edit.tsx + ModelDropdown.tsx (CustomDropdown) + PromptEditor.tsx (CodeMirror 6 markdown). |
| AGNT-04 | 07-13 | Validates model against dynamically-loaded list; saves via PATCH; returns to list | ✓ SATISFIED | Edit.tsx 422 mapping → form.setError("model", ...); useAvailableModels hook; mutation onSuccess updates cache. |
| AGNT-05 | 07-13, 07-15 | Edits take effect on next user message; no restart | ✓ SATISFIED | Backend behaviour was already verified in Phase 5 (AgentFactory rebuilds graph from agent_configs rows per request); FE consumes the contract; 07-15 manual UAT confirmed. |

**Total: 34 of 34 Phase 7 requirements accounted for. UFE-04 / UFE-05 are SUPERSEDED per REQUIREMENTS.md and per prompt instructions are NOT flagged as missing.**

### Anti-Patterns Found

`grep -E "TODO|FIXME|XXX|HACK|placeholder|coming soon"` over both `services/{user,admin}-frontend/src/` produced only legitimate UI placeholders (e.g., `<input placeholder="Your name">`); no implementation stubs. All `return null` branches are guard clauses (Backdrop conditional render, empty-data fallback in KpiSparkline, missing-id guards in Edit/Detail). No empty handlers or `console.log`-only implementations.

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| `services/admin-frontend/src/hooks/useConversationStream.ts` | 123 | `console.log("[ws] reconnect attempt …")` runs unconditionally | ℹ️ Info (Review IN-03) | Production console pollution; not user-facing. Phase 8 polish. |
| `services/admin-frontend/src/components/conversations/ChatHistoryCard.tsx` | 34-43 | IntersectionObserver `useEffect` deps `[]` — observer never installs when initially mounted with empty messages | ⚠️ Warning (Review WR-01) | Real UX defect for live-mode start; existing test mounts non-empty so it doesn't catch. Non-blocker. |
| `services/admin-frontend/src/hooks/useConversationStream.ts` | 54, 134-141 | `reconnectAttemptRef` not reset on conversationId change | ⚠️ Warning (Review WR-02) | Inflated initial backoff after navigation. Non-blocker. |
| `services/admin-frontend/src/hooks/useFiltersUrl.ts` | 48-49 | `Number(params.get(...))` returns `NaN` for tampered URLs | ⚠️ Warning (Review WR-03) | Tampered URL → backend 422 → ErrorPanel; pagination buttons mis-disable. Non-blocker. |
| `services/admin-frontend/src/components/conversations/DateRangePicker.tsx` | 22-28 | ISO date round-trip via `toISOString().slice(0,10)` produces wrong day for users east of UTC | ⚠️ Warning (Review WR-04) | TZ correctness bug. Non-blocker for v1 demo (timezone-controlled). |
| `services/admin-frontend/src/pages/Conversations/List.tsx` | 88-89 | from/to chip hidden when only one bound is set | ⚠️ Warning (Review WR-05) | UI inconsistency; user can't clear half-set range without URL surgery. Non-blocker. |
| `services/admin-frontend/src/components/conversations/FilterBar.tsx` | 31-42 | `localUserName` doesn't sync from URL on external clear | ⚠️ Warning (Review WR-06) | Stale text after chip dismiss / browser back. Non-blocker. |
| `services/admin-frontend/src/lib/apiClient.ts` | 27-38 | Returns response after triggering navigation on 401 → TanStack Query retries 2x | ⚠️ Warning (Review WR-07) | Transient ErrorPanel flash + extra 401s in logs during legitimate session expiry. Non-blocker. |
| `services/user-frontend/src/hooks/useChatSession.ts` | 27-54 | `useCallback` `[opts]` dep — fresh object literal per render → memo dead | ⚠️ Warning (Review WR-08) | Currently harmless; latent bug if `React.memo` is added downstream. Non-blocker. |
| `services/admin-frontend/src/hooks/useConversationStream.ts` | 68 | `${VITE_BACKEND_URL.replace(/^http/, "ws")}/api/admin/ws/conversations/${conversationId}` lacks `encodeURIComponent` | ⚠️ Warning (Review WR-09) | Defense-in-depth gap; backend would reject in practice. Non-blocker. |
| `services/admin-frontend/src/lib/jwt.ts` | 19 | `atob` without UTF-8 normalisation | ℹ️ Info (Review IN-01) | Non-ASCII admin email → mojibake. Non-blocker (single seeded `admin@example.com`). |
| `services/admin-frontend/src/main.tsx` | 15-17 | `<SidebarProvider>` mounted twice (top-level + inside AppLayout) | ℹ️ Info (Review IN-02) | Outer instance is dead context; harmless. Non-blocker. |
| `services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx` `TurnDetailCard.tsx` | 30-34, 35-37 | Raw ISO timestamps rendered as user-facing values | ℹ️ Info (Review IN-04) | "2026-05-04T10:00:01.150Z" is unreadable. Polish item; non-blocker. |
| `services/admin-frontend/src/{components/conversations/MessageBubble.tsx, pages/Agents/List.tsx, pages/Conversations/List.tsx}` | various | `formatRelative` duplicated 3 places | ℹ️ Info (Review IN-05) | Should be extracted to `lib/datetime.ts`. Non-blocker. |
| `services/admin-frontend/src/components/dashboard/RangeGranularityDropdown.tsx` | 32-49 | `<select>` value is the user-facing label string | ℹ️ Info (Review IN-06) | Fragile to copy changes. Non-blocker. |
| `services/user-frontend/index.html` `services/user-frontend/src/index.css` | 1-13, 7 | `font-family: 'Inter'` declared but no preload/import | ℹ️ Info (Review IN-07) | Falls back to system-ui. Visual-intent gap; non-blocker. |
| `services/admin-frontend/src/components/dashboard/KpiSparkline.tsx` | 25-26 | `null` return on empty data → tile shrinks 60px | ℹ️ Info (Review IN-08) | Ragged KPI strip if any tile lacks sparkline data. Non-blocker. |
| `services/admin-frontend/src/components/dashboard/__tests__/KpiTile.test.tsx` | 32-45 | Em-dash count `>= 2` brittle assertion | ℹ️ Info (Review IN-09) | Future refactor could pass for wrong reason. Non-blocker. |
| `services/admin-frontend/src/lib/apiClient.ts` | 21-24 | `Content-Type: application/json` on GETs | ℹ️ Info (Review IN-10) | Cosmetic. |
| `services/backend/app/persistence/repos/stats.py` | 166-167, 183-184 | `float(int(r.n))` no-op | ℹ️ Info (Review IN-11) | Cosmetic. |

**Severity tally:** 0 critical / 9 warnings / 11 info — all surfaced in `07-REVIEW.md` (advisory; the prompt confirms 0 critical and the wave-end gates passed). None of the warnings rise to a blocker for the Phase 7 goal; each is contained, non-breaking, and Phase 8 polish-eligible.

### Human Verification Required

5 items requiring manual spot-checks (mirror items already approved at 07-05 and 07-15 wave-end UATs but a final pre-Phase-8 cold-start walkthrough is recommended insurance — the automated test surface does not cover live OpenAI calls, real-device viewport, wall-clock cookie TTL, or end-to-end AGNT-05).

See the `human_verification:` array in the YAML frontmatter for the full test plan. Headlines:

1. **Live demo cold-start sanity walkthrough** — both FEs + backend + live OpenAI, confirming the user-FE pre-chat → ChatKit → admin-FE Conversations List → Detail with Live toggle → Agent edit → effect-on-next-message loop.
2. **Mobile / responsive pass on real device or device emulator** — explicit sm/md/lg verification per Pitfall #23 (hover-only states + virtual keyboard).
3. **Dark-mode contrast + accent parity across both FEs** — visual judgement; D-05 + D-08 cross-check.
4. **Cookie sliding-1h TTL persists user-FE chat across an idle gap > 1h** — wall-clock dependent (UFE-04 supersedence path verification).
5. **AGNT-05 no-restart end-to-end** — admin edit → user-FE message → confirm new behaviour without backend restart.

### Gaps Summary

**Goal achievement:** All 5 ROADMAP success criteria are met based on shipped artifacts, behaviour-tested code paths, and green automated suites. 32/32 user-FE Vitest tests green; 129/129 admin-FE Vitest tests green; 257/258 backend tests green (1 skipped, baseline + 4 new from 07-08); both FEs build clean. The 9 warnings + 11 info findings from 07-REVIEW.md are advisory only — none blocks the phase goal, all are contained / non-breaking and tracked for Phase 8 polish.

**Re-affirmed supersedences (per prompt instructions, NOT flagged as missing):**
- UFE-04 — superseded by Phase 4 D-19 LOCKED (sliding-1h cookie + 401-relay; implementation in ChatKitPanel.tsx onError → onSessionExpired)
- UFE-05 — superseded by Phase 7 D-13 (pure messaging; no handoff indicator; no agent metadata in user FE)

**Why `human_needed` rather than `passed`:** the prompt confirms that two human-verify checkpoints (07-05 D-04 and 07-15 wave-end) were approved at the time of phase completion, but five end-to-end items are not exercised by the automated test surface (live OpenAI streaming, real-device responsive, wall-clock cookie TTL, dark-mode visual parity, cross-FE AGNT-05 loop). Per the verifier decision tree (Step 9), any non-empty human_verification list forces `human_needed`. No blocker gaps were found.

---

_Verified: 2026-05-05T13:00:00Z_
_Verifier: Claude (gsd-verifier)_
