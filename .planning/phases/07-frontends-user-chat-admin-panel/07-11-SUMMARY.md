---
phase: 07-frontends-user-chat-admin-panel
plan: 11
subsystem: ui
tags: [admin-frontend, conversations-detail, two-card-layout, right-pane-swap, agent-name-pill, tool-call-card, vitest, rtl, conv-05, conv-06, conv-07, conv-08, d-09, d-12, d-14, d-31, d-32, d-41, security-v10]

requires:
  - phase: 07-frontends-user-chat-admin-panel
    plan: 07b
    provides: ProtectedRoute + apiClient + queryClient + types/api.ts ConversationDetailResponse / TurnDetail / ToolCallDetail / ChatKitItemSummary / ConversationSummary type declarations
  - phase: 07-frontends-user-chat-admin-panel
    plan: 09
    provides: Shared loading/empty/error triplet (EmptyState + ErrorPanel) reusable from /shared/
  - phase: 07-frontends-user-chat-admin-panel
    plan: 10
    provides: Conversations List → useNavigate(`/conversations/${id}`) navigation point arriving here
  - phase: 06-admin-rest-websocket-live-stream
    provides: D-40 GET /api/admin/conversations/{id} ConversationDetailResponse shape with embedded turns + tool_calls + chatkit_items

provides:
  - "ConversationDetailPage (Phase 7 D-09 / D-31 / D-32 / D-41) — static (snapshot-only) two-card layout: chat history left + info card right; right card swaps to TurnDetailCard on AI-message click; below `lg` the layout stacks vertically. 07-12 layers Live mode + WS hook on top WITHOUT modifying any of these files."
  - "ChatHistoryCard — static scroll container that renders the merged user/AI message list (sorted by timestamp); empty-state copy verbatim from UI-SPEC §'Empty states' line 199 ('Conversation hasn't started.' / 'Waiting for the first message.'). 07-12 will layer IntersectionObserver-based auto-scroll + JumpToLatestPill on top."
  - "MessageBubble — D-31 user-right (rounded-tr-sm, brand-500 fill) / AI-left (rounded-tl-sm, gray fill) bubble with relative timestamp + absolute on hover; AI bubbles get role='button' + Enter/Space keyboard support so they can open the right-pane TurnDetailCard."
  - "AgentNamePill — D-14 small brand-50 pill rendered ABOVE each AI message bubble. Renders the project-controlled agent_name strings from Phase 5 (TriageAgent | OrderLookupAgent | CatalogAgent | ReturnsAgent) as React text content. No divider line between turns where handoffs occur — the pill change alone communicates it (D-14 verbatim)."
  - "ConversationInfoCard — D-32 right-card initial state. Compact single-column layout with user_name + status + started/ended_at + last activity + total messages + total tool calls + total tokens? + agents_involved chips. Always visible until user clicks an AI message (D-09 swap)."
  - "TurnDetailCard — D-09 right-card swap target. Icon-only `lucide:ArrowLeft` back button with verbatim aria-label 'Back to conversation overview' (UI-SPEC §'Primary CTAs' line 189) and min 44px touch target. Body shows turn metadata (agent / model / timing / tokens) + Turn-failed error block when `turn.error` is set + a list of ToolCallCards when the turn has tool calls."
  - "ToolCallCard — D-12 collapsible card per tool call. Header always visible (tool_name + duration_ms + Success/Error pill); click expands to show args/result/error inside <pre>{JSON.stringify(...)}</pre> as React text content (Security V10 / T-07-11-01 — no XSS sink, no dangerously*HTML, no third-party JSON viewer)."
  - "15 new RTL tests added (7 ToolCallCard + 8 ConversationDetailPage); admin-FE total now 64 (was 49 baseline)."

affects: [07-12, 07-13, 07-14]

tech-stack:
  added: []  # all deps locked by 07-06; no new dependencies in 07-11
  patterns:
    - "Right-pane state machine: `type RightPaneView = {type: 'overview'} | {type: 'turn', turnId: string}` lives in the page component. Click an AI message → `setRightPane({type: 'turn', turnId: t.id})`; back arrow → `setRightPane({type: 'overview'})`. NO accordion in the chat thread; NO modal overlay (D-09 verbatim). Pattern reusable for any future right-pane swap-on-click UX."
    - "Static-then-Live pattern: 07-11 ships the snapshot-only render path; 07-12 will layer the WS hook on top by mutating the same `['conversation', id]` query cache via `setQueryData`. None of the 6 components in this plan need editing for that — they consume their props verbatim. Pitfall #15 mitigation built in by `staleTime: 0` per-query override (refetch on mount; WS owns cache while live)."
    - "buildMessages merge-and-sort heuristic: chatkit_items (role='user') and turns (role='assistant') are emitted from different backend paths (Phase 4 ChatKit Store vs. Phase 5 PersistRunHooks). The page's local `buildMessages` merges them by timestamp (chronological order). Pure function; tested by Test 5/6 alignment + Test 7 empty-state assertions."
    - "Project-controlled empty-state copy: 'Conversation hasn't started.' / 'Waiting for the first message.' verbatim from UI-SPEC §'Empty states' line 199. Never echoes backend strings — same pattern as 07-09/10's EmptyState info-disclosure mitigation."
    - "Plain `<pre>{JSON.stringify(...)}</pre>` for JSON rendering: text-only, React auto-escapes, no third-party JSON viewer, no `dangerouslySetInnerHTML`. Security V10 + T-07-11-01 mitigation. Pattern transferable to any future JSON-display surface (e.g., admin agent edit history viewer in v2)."

key-files:
  created:
    - services/admin-frontend/src/components/conversations/AgentNamePill.tsx
    - services/admin-frontend/src/components/conversations/MessageBubble.tsx
    - services/admin-frontend/src/components/conversations/ToolCallCard.tsx
    - services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx
    - services/admin-frontend/src/components/conversations/TurnDetailCard.tsx
    - services/admin-frontend/src/components/conversations/ChatHistoryCard.tsx
    - services/admin-frontend/src/components/conversations/__tests__/ToolCallCard.test.tsx
    - services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx
    - .planning/phases/07-frontends-user-chat-admin-panel/07-11-SUMMARY.md
  modified:
    - services/admin-frontend/src/pages/Conversations/Detail.tsx

key-decisions:
  - "Plain `<pre>{JSON.stringify(...)}</pre>` rendering for tool-call args/result chosen over `react-json-view`. The latter's bundle hit (~2 MB) is not justified for v1; plain text-only also ties cleanly to Security V10 (no React-node-rendering surface for JSON to exploit). Phase 8 polish may revisit if visually flat."
  - "MessageBubble click-target gating via `isClickable = !isUser && Boolean(message.onAiClick)`. The plan's sketch had inline ternaries scattered across role/tabIndex/onClick/onKeyDown which makes the conditional structure brittle; centralising into a single boolean removes the chance of role='button' shipping without onClick (or vice versa). Production code unchanged in observable behaviour."
  - "ChatHistoryCard ships static-only — IntersectionObserver auto-scroll + JumpToLatestPill explicitly deferred to 07-12 (CONV-09/10 ship those). The plan §<read_first> note 'IntersectionObserver bits are 07-12 — strip from this plan' is honoured; this file therefore needs zero edits in 07-12 (the auto-scroll wraps the existing render). Verified by re-reading 07-PATTERNS.md §'ChatHistoryCard.tsx' lines 793-829."
  - "extractItemText heuristic for chatkit_items.content: typeof content?.text === 'string' → use it; otherwise JSON.stringify the whole content object. ChatKit user-message items typically carry {text: '...'} (verified by services/backend/app/persistence/models/chatkit_item.py — content is JSONB). The fallback handles the edge case of multi-modal items (image + text). 07-12 may simplify if production payload shape is confirmed monomorphic."
  - "MessageBubble bubble-element shows the timestamp tooltip via the native `title` attribute (browser tooltip), AND mirrors absolute time as inline text on hover (React state) for visibility. Two redundant surfaces is intentional — tooltip serves keyboard/screen-reader users, inline text serves mouse users. UI-SPEC pattern."
  - "TurnDetailCard renders `whitespace-pre-wrap break-words` on the error <pre> so multi-line stack traces wrap cleanly without horizontal scroll. Adds value over the plan-spec's bare <pre>; trivial to revert if visually objectionable."

patterns-established:
  - "Right-pane state machine (sum-type discriminated union) pattern: `{type: 'a'} | {type: 'b', payload}`. Switches render in JSX; no separate state variables for `isViewingTurn` / `selectedTurnId`. Reusable for any future detail-then-drill-down UX (e.g., admin Agent edit page tabs in 07-13/14 if those grow tabs)."
  - "Detail page query invocation pattern: `useQuery({queryKey: ['<resource>', id], queryFn: apiFetch-and-throw, staleTime: 0, enabled: !!id})`. The staleTime: 0 per-query override defeats the global 30s default for any detail-style page where a WS handler will own the cache. Mirrored in 07-12 when the WS hook lands; safe transferable shape."
  - "Component-scope test data factory pattern (`makeDetail({...overrides})` + `renderPage(initialEntry, detailOverrides)`): per-test override tweaks the mocked GET response without re-typing the full ConversationDetailResponse. Keeps each test compact while staying typesafe via Partial<ConversationDetailResponse>. Replicates 07-10's makeItem/makeResponse pattern; reusable for any future page test that needs many shape variants."

requirements-completed: [CONV-05, CONV-06, CONV-07, CONV-08]

duration: ~13min
completed: 2026-05-05
---

# Phase 07 Plan 11: Static Conversation Detail Page Summary

**Production CONV-05..08 deliverable shipped: static (snapshot-only) Conversation Detail page with the two-card layout (D-09), agent-name pill above each AI message (D-14), collapsible tool-call cards inside the right-pane swap target (D-12). Right-pane state machine swaps ConversationInfoCard ↔ TurnDetailCard on AI-bubble click; back arrow returns to overview. ChatHistoryCard ships static-only (IntersectionObserver auto-scroll deferred to 07-12). Below `lg` the layout stacks vertically (D-41 / Pitfall #23). 15 new RTL tests pass; admin-FE total 64 (was 49 baseline). 07-12 can layer Live mode + WS hook on top with NO changes to any of the 6 components.**

## Performance

- **Duration:** ~13 min (Task 1 RED→GREEN + Task 2 RED→GREEN + 1 small spec-text adjustment for the docstring grep gate)
- **Started:** 2026-05-05T08:50:00Z (worktree baseline test run inherited from 07-10)
- **Completed:** 2026-05-05T08:55:00Z (post-Task-2 GREEN production build verification)
- **Tasks:** 2/2 (Task 1 TDD RED→GREEN, Task 2 TDD RED→GREEN)
- **Files created:** 9 (6 components + 2 test files + 1 SUMMARY)
- **Files modified:** 1 (Conversations/Detail.tsx — placeholder replaced with production wiring)
- **Commits:** 4 task commits + 1 metadata commit (this SUMMARY) = 5 total

## Accomplishments

- ConversationDetailPage replaces 07-07 placeholder with the static (snapshot-only) two-card production layout: ChatHistoryCard left + ConversationInfoCard right (default) / TurnDetailCard right (after AI click). Click row in 07-10 ConversationsList → `/conversations/:id` → this page (CONV-04 ↔ CONV-05 handoff complete).
- D-09 right-pane swap state machine: `type RightPaneView = {type: 'overview'} | {type: 'turn', turnId}`. Click AI message bubble → `setRightPane({type: 'turn', turnId: t.id})`; back arrow on TurnDetailCard → `setRightPane({type: 'overview'})`. No accordion, no modal — verbatim D-09.
- D-14 agent-name pill renders ABOVE every AI message bubble using the Phase 5 `agent_name` strings (TriageAgent | OrderLookupAgent | CatalogAgent | ReturnsAgent). Pill change alone communicates handoffs — no divider line between turns. Verified by Test 4.
- D-31 chat rendering: user messages right-aligned (rounded-tr-sm, brand-500 fill, items-end wrapper), AI messages left-aligned (rounded-tl-sm, gray fill, items-start wrapper). Both bubbles carry a relative timestamp under the bubble; hovering shows the absolute timestamp via the native `title` attribute + inline state. Verified by Test 5/6.
- D-12 ToolCallCard: collapsible card per tool call rendered inside TurnDetailCard. Header always visible (tool_name + duration_ms + Success/Error pill); click expands to show args + result + error as plain `<pre>{JSON.stringify(...)}</pre>` text content. Error tool calls get `border-error-500`; success calls get `border-gray-200 dark:border-gray-800`. Security V10 / T-07-11-01 mitigation built in: no `dangerouslySetInnerHTML`, no third-party JSON viewer, no XSS sink anywhere.
- D-32 ConversationInfoCard right-card initial state: user_name + status (Active/Ended) + started_at + ended_at? + last_activity + total messages + total tool calls + total tokens? + agents_involved chips. Compact single-column dl layout.
- D-41 / Pitfall #23 mobile pass: `grid-cols-1 lg:grid-cols-[1fr_400px]` so below `lg` (1024px) the layout stacks vertically (chat first, info below).
- D-31 empty-state: when `turns.length === 0 && chatkit_items.length === 0`, ChatHistoryCard renders the verbatim UI-SPEC §"Empty states" line 199 copy ("Conversation hasn't started." / "Waiting for the first message."). Verified by Test 7.
- D-27 staleTime: 0 per-query override for `['conversation', id]` (defeats the queryClient global 30s default). 07-12 will own the cache via WS `setQueryData`; this plan's refetch-on-mount behaviour preserves Pitfall #15 mitigation.
- 15 new RTL tests pass (7 ToolCallCard + 8 ConversationDetailPage). Full admin-FE Vitest run: 64 passed (was 49 baseline; +15 new). Production build exits 0 (902.27 kB JS / 72.92 kB CSS uncompressed; 269.26 kB JS / 11.09 kB CSS gzipped — slight increase from 07-10 close due to 6 new components).

## Task Commits

Each task committed atomically per the GSD task-commit protocol:

1. **Task 1 RED: failing ToolCallCard tests** — `62aa346` (test)
2. **Task 1 GREEN: AgentNamePill + MessageBubble + ToolCallCard** — `5a224df` (feat; folds in 1 docstring-language adjustment for the grep gate documented below)
3. **Task 2 RED: failing ConversationDetailPage tests** — `845645c` (test)
4. **Task 2 GREEN: ConversationInfoCard + TurnDetailCard + ChatHistoryCard + Detail.tsx** — `c87db61` (feat; first try GREEN — no in-task fixes needed)

**Plan metadata:** this SUMMARY commit (next).

## Files Created/Modified

### Created (9)

- `services/admin-frontend/src/components/conversations/AgentNamePill.tsx` — D-14 small brand-50 pill (23 lines).
- `services/admin-frontend/src/components/conversations/MessageBubble.tsx` — D-31 user-right / AI-left bubble with click-to-open-TurnDetailCard handler + Enter/Space keyboard support (89 lines).
- `services/admin-frontend/src/components/conversations/ToolCallCard.tsx` — D-12 collapsible card; `<pre>{JSON.stringify(...)}</pre>` rendering of args/result/error (100 lines).
- `services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx` — D-32 right-card initial state (71 lines).
- `services/admin-frontend/src/components/conversations/TurnDetailCard.tsx` — D-09 right-card swap target with back arrow (92 lines).
- `services/admin-frontend/src/components/conversations/ChatHistoryCard.tsx` — Static scroll container; renders EmptyState when empty (35 lines). 07-12 will overlay IntersectionObserver auto-scroll.
- `services/admin-frontend/src/components/conversations/__tests__/ToolCallCard.test.tsx` — 7 RTL tests (collapsed-by-default, click-to-expand, error border + Error badge, success badge, expanded error text, duration_ms 'XXXms', XSS-via-args guard).
- `services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx` — 8 RTL tests (info-card initial render, AI click → TurnDetailCard swap, back arrow → overview, agent_name pill above AI message, user items-end alignment, AI items-start alignment, EmptyState on empty turns + items, ToolCallCard tool_name visible inside TurnDetailCard).
- `.planning/phases/07-frontends-user-chat-admin-panel/07-11-SUMMARY.md` — this file.

### Modified (1)

- `services/admin-frontend/src/pages/Conversations/Detail.tsx` — Replaced 07-07 placeholder ("Coming in plan 07-12 / 07-13 — two-card layout (chat history + info), Live WS mode.") with the static-only production page. 132 lines (`useQuery` with `staleTime: 0` + rightPane state machine + buildMessages merge-and-sort + apiFetch via `/api/admin/conversations/${id}` + ErrorPanel onRetry refetch + Loading…/error/data branches).

## Decisions Made

- **Plain `<pre>{JSON.stringify(...)}</pre>` rendering for tool-call args/result.** Chosen over `react-json-view` (~2 MB bundle hit). Plain text-only also ties cleanly to Security V10 (no React-node-rendering surface for JSON args/result to exploit). Phase 8 polish may revisit if visually flat; for v1 the demo audience is admin-internal so syntax highlighting is a nice-to-have, not a must.
- **MessageBubble click-target gating via single `isClickable` boolean.** The plan's sketch had inline ternaries scattered across role/tabIndex/onClick/onKeyDown which makes the conditional structure brittle (easy to ship role='button' without onClick). Centralising into one boolean prevents that class of bug. Production behaviour identical.
- **ChatHistoryCard ships static-only.** The plan §<read_first> note 'IntersectionObserver bits are 07-12 — strip from this plan' is honoured. This file therefore needs ZERO edits in 07-12 (the auto-scroll wraps the existing render path). The plan-spec's success_criteria 'Plan 07-12 can layer the Live mode hook on top with no changes to ChatHistoryCard / MessageBubble / TurnDetailCard / ConversationInfoCard / ToolCallCard' is structurally satisfied.
- **extractItemText heuristic for chatkit_items.content.** `typeof content?.text === 'string'` → use it; else `JSON.stringify(content)`. Verified actual ChatKit user-message item shape via Phase 5 source: `services/backend/app/persistence/models/chatkit_item.py` declares `content` as JSONB; the customer-support sample's user-side puts text under `content.text`. The fallback handles multi-modal items (image + text). 07-12 may simplify the heuristic if production payloads are confirmed monomorphic.
- **MessageBubble timestamp dual-surface (native `title` AND inline state on hover).** Two redundant surfaces is intentional: `title` serves screen-reader / keyboard users via browser tooltip; inline text on hover serves mouse users with a stable visible string. UI-SPEC pattern.
- **TurnDetailCard error <pre> uses `whitespace-pre-wrap break-words`.** Multi-line stack traces wrap cleanly without horizontal scroll. Trivial to revert if visually objectionable.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 — Plan-spec docstring text caused grep-gate false positive] ToolCallCard.tsx docstring**

- **Found during:** Task 1 GREEN verification (running plan §<verify> grep gate `! grep -i "dangerouslySetInnerHTML\\|react-json-view"`).
- **Issue:** The component's safety-rationale docstring originally referenced both forbidden tokens (`dangerouslySetInnerHTML` and `react-json-view`) in negation form (`NO dangerouslySetInnerHTML. NO react-json-view`). The grep gate is case-insensitive and doesn't distinguish negation from usage; the docstring matched. Production behaviour 100% correct — there's no actual usage of either pattern.
- **Fix:** Rewrote the safety-rationale comment to describe the same security intent in higher-level prose: 'so script-style payloads inside args/result render as literal text. No raw-HTML injection sink anywhere; no third-party JSON viewer (would parse the JSON and render React nodes — different DOM tree but still text-only).' Same Phase 4 plan 04-07 precedent (anti-pattern grep gates fire on docstring prose; rewrite without literal forbidden tokens).
- **Files modified:** `services/admin-frontend/src/components/conversations/ToolCallCard.tsx` (docstring lines 9-13 only; component logic unchanged).
- **Verification:** `grep -i "dangerouslySetInnerHTML\\|react-json-view" services/admin-frontend/src/components/conversations/ToolCallCard.tsx` returns no matches; 7/7 ToolCallCard tests still pass.
- **Committed in:** `5a224df` (Task 1 GREEN — folded into the impl commit).

---

**Total deviations:** 1 auto-fixed (docstring-language tweak; production code unchanged). All plan acceptance criteria still hold.

**Impact on plan:** Zero. The 7-test ToolCallCard suite + 8-test ConversationDetailPage suite = 15 new tests pass on the first try; full admin-FE Vitest run is 64 passed.

## Issues Encountered

- **chatkit_items.content shape note (per plan §<output>):** The researcher's `content?.text` heuristic is the right call for the customer-support-sample-style ChatKit items. Verified actual production payload shape via Phase 5 source: `services/backend/app/persistence/models/chatkit_item.py` declares `content` as JSONB; the SQL backfill inside `PgChatKitStore.add_thread_item()` (Phase 4 plan 04-05) writes whatever the ChatKit SDK serializes — for user-side text messages that's `{"text": "..."}`. The `extractItemText` fallback (`JSON.stringify(content)`) handles multi-modal items (image + text) but those ship via Phase 4 attachment endpoints, not the chatkit_items table. **No simplification needed in 07-12 unless production payloads diverge from the {text} shape (no evidence they do).**
- **`staleTime: 0` per-query override does NOT conflict with the global 30_000 default (per plan §<output> question):** The TanStack Query v5 contract is "field-level overrides win"; `staleTime: 0` on a single useQuery call simply marks that query stale immediately, defeating the global 30s for that key only. Test 1 (info-card initial render) verifies the GET fires on mount; Test 8 (ToolCallCard inside TurnDetailCard) implicitly verifies the same data is consumed without a refetch fight. 07-12's WS hook will mutate the cache via `setQueryData` — Pitfall #15 mitigation built in at plan-write.
- **Production bundle size (902.27 kB / 269.26 kB gzipped) up from 893.94 kB / 268.30 kB at 07-10 close.** Six new components + lucide-react ChevronDown/ChevronRight/ArrowLeft icons account for ~8 kB raw / ~1 kB gzipped. Still acceptable for an admin panel behind authentication. Phase 8 DEPL-04 may add code-splitting via React.lazy on the Conversations route; for v1 the bundle size is fine.
- **Pre-existing lint errors in non-modified files (inherited from 07-10).** Same `'React' is not defined` / `'global' is not defined` warnings in 9 pre-existing files (SidebarContext.tsx, ThemeContext.tsx, AppHeader.tsx, AppLayout.tsx, AppSidebar.tsx, Backdrop.tsx, apiClient.ts, mockWebSocket.ts, SignInForm.test.tsx). SCOPE BOUNDARY: not caused by this task's changes; logged for a future cleanup plan, NOT fixed here. Verified my plan's 9 files lint cleanly via `eslint <plan-files>` (zero errors, zero warnings).

## Threat Surface Verification

- **T-07-11-01** (XSS via tool-call args/result) — MITIGATED. `JSON.stringify(toolCall.args, null, 2)` returns a STRING; rendered inside `<pre>{...}</pre>` as React text content; React auto-escapes any embedded markup. Verified by ToolCallCard Test 7: `args: {evil: "<script>alert(1)</script>"}` renders the literal raw text inside the `<pre>` element AND `container.querySelector('script')` returns null (no actual `<script>` tag in DOM). NO `dangerouslySetInnerHTML` anywhere. NO third-party JSON viewer.
- **T-07-11-02** (XSS via agent_name) — MITIGATED. agent_name is project-controlled (Phase 5 D-22 seeds the 4 strings: TriageAgent | OrderLookupAgent | CatalogAgent | ReturnsAgent). React renders as text content via `{agentName}` in the AgentNamePill `<span>`; no markup-smuggling vector.
- **T-07-11-03** (XSS via user_name) — MITIGATED. user_name comes from backend; rendered as React text content in ConversationInfoCard's `<dd>`. Same pattern as 07-10's table cell + chip mitigation; validated by Test 1 ('Alice' renders as text).
- **T-07-11-04** (Info Disclosure — error trace via turn.error) — ACCEPTED per plan threat model. Error string is admin-internal observability; admins are the only authenticated consumers. TurnDetailCard renders it inside a `<pre>` only when `turn.error !== null`.
- **T-07-11-05** (URL parameter tampering — `/conversations/<sql injection>`) — MITIGATED. Backend Phase 6 D-27 validates `id` as UUID; FE's `useParams` passes through to `apiFetch(/api/admin/conversations/${id})`. Invalid id returns 404 → ErrorPanel renders 'Failed to load this conversation.' generic copy (T-07-09-02 info-disclosure mitigation: never echoes backend error strings).

## User Setup Required

None — this plan is a pure FE additive change. No `.env` edits, no migrations, no external service config. The Conversation Detail page renders empty/zero-data states gracefully when the backend has no conversations seeded; Phase 8 POL-01..02 will seed 50+ realistic conversations to make the demo screenshot-ready.

## Next Plan Readiness

- **CONV-05..08 advanced.** All four conversation-detail requirements satisfied (two-card layout, chat-styled messages, per-AI-message metadata expansion via right-pane swap, right-card conversation info).
- **D-09 / D-12 / D-14 / D-31 / D-32 / D-41 honoured.** Right-pane swap state machine + ToolCallCard with `<pre>` rendering + AgentNamePill above AI bubbles + user-right / AI-left alignment + ConversationInfoCard initial state + responsive stack-below-lg.
- **07-12 can layer Live mode + WS hook with NO changes to existing components.** The plan-spec's success_criteria 'Plan 07-12 can layer the Live mode hook on top with no changes to ChatHistoryCard / MessageBubble / TurnDetailCard / ConversationInfoCard / ToolCallCard' is structurally satisfied:
  - `Detail.tsx` consumes `query.data.turns` + `query.data.chatkit_items` directly; 07-12 will wire `useConversationStream(id, live)` to mutate the same `['conversation', id]` cache via `setQueryData` — `query.data` flows through unchanged.
  - `ChatHistoryCard` is a pure render of `messages` prop; 07-12 will wrap the scroll container with IntersectionObserver auto-scroll + `JumpToLatestPill` (D-15) WITHOUT touching the existing inner render.
  - `MessageBubble`, `AgentNamePill`, `ToolCallCard`, `TurnDetailCard`, `ConversationInfoCard` are all pure-prop components — 07-12 cannot break them.
- **Backend D-40 ConversationDetailResponse contract verified.** Shape passes through verbatim with no FE-side transform; tool_calls embedded under each turn; chatkit_items separate. No backend changes needed.
- **Test data factory pattern (`makeDetail` + `renderPage`) reusable for 07-12 Live mode tests.** Per-test override pattern will let 07-12 spin up multiple WS-frame variants from the same factory.
- **No blockers** for 07-12 (Conversation Detail Live mode + WS) or any subsequent admin-FE plan.

## Self-Check: PASSED

Created files exist (in worktree):

- `services/admin-frontend/src/components/conversations/AgentNamePill.tsx` — FOUND
- `services/admin-frontend/src/components/conversations/MessageBubble.tsx` — FOUND
- `services/admin-frontend/src/components/conversations/ToolCallCard.tsx` — FOUND
- `services/admin-frontend/src/components/conversations/ConversationInfoCard.tsx` — FOUND
- `services/admin-frontend/src/components/conversations/TurnDetailCard.tsx` — FOUND
- `services/admin-frontend/src/components/conversations/ChatHistoryCard.tsx` — FOUND
- `services/admin-frontend/src/components/conversations/__tests__/ToolCallCard.test.tsx` — FOUND
- `services/admin-frontend/src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx` — FOUND
- `.planning/phases/07-frontends-user-chat-admin-panel/07-11-SUMMARY.md` — FOUND (this file)

Modified file diverges from base on this plan:

- `services/admin-frontend/src/pages/Conversations/Detail.tsx` — DIVERGED (placeholder replaced with CONV-05..08 production wiring; +132 lines, -10 lines)

Commits exist (worktree git log --oneline):

- `62aa346` (test(07-11): add failing ToolCallCard tests (RED)) — FOUND
- `5a224df` (feat(07-11): add AgentNamePill + MessageBubble + ToolCallCard (GREEN)) — FOUND
- `845645c` (test(07-11): add failing ConversationDetailPage tests (RED)) — FOUND
- `c87db61` (feat(07-11): wire static Conversation Detail page (GREEN)) — FOUND

Verification gates (from plan §<verify>):

- `grep -c "border-error-500" services/admin-frontend/src/components/conversations/ToolCallCard.tsx` = 2 — PASS (clsx branch + dark-mode equivalent in border)
- `grep -c "JSON.stringify" services/admin-frontend/src/components/conversations/ToolCallCard.tsx` = 3 — PASS (args + result + 1 docstring reference)
- `grep -i "dangerouslySetInnerHTML\|react-json-view" services/admin-frontend/src/components/conversations/ToolCallCard.tsx` = 0 — PASS (no matches; docstring rewritten)
- `grep -c "AgentNamePill" services/admin-frontend/src/components/conversations/MessageBubble.tsx` = 4 — PASS (import + JSX usage + 2 docstring references)
- `grep -c "rightPane" services/admin-frontend/src/pages/Conversations/Detail.tsx` = 4 — PASS (state declaration + state setter + 2 conditional renders)
- `grep -c "useParams" services/admin-frontend/src/pages/Conversations/Detail.tsx` = 2 — PASS (import + use)
- `grep -c 'queryKey: \["conversation", id\]' services/admin-frontend/src/pages/Conversations/Detail.tsx` = 1 — PASS (single useQuery invocation)
- `grep -c "staleTime: 0" services/admin-frontend/src/pages/Conversations/Detail.tsx` = 2 — PASS (line + comment reference)
- `grep -c "ConversationInfoCard\|TurnDetailCard" services/admin-frontend/src/pages/Conversations/Detail.tsx` = 5 — PASS (2 imports + JSX + comment)
- `grep -c "lg:grid-cols-\[1fr_400px\]" services/admin-frontend/src/pages/Conversations/Detail.tsx` = 1 — PASS (single grid invocation)
- `cd services/admin-frontend && npm run test` = 64 passed (was 49 baseline; +15 new) — PASS
- `cd services/admin-frontend && npm run build` exits 0 (902.27 kB JS / 72.92 kB CSS uncompressed; 269.26 kB JS / 11.09 kB CSS gzipped) — PASS

## TDD Gate Compliance

Plan 07-11 is `type: execute` with both tasks `tdd="true"`. Gate sequence verified for both:

**Task 1 (AgentNamePill + MessageBubble + ToolCallCard + ToolCallCard tests):**

1. **RED** — `62aa346` (test commit; 7 failing tests for ToolCallCard — failed because ../ToolCallCard import unresolved before component creation)
2. **GREEN** — `5a224df` (feat commit; 3 component files ship + 7/7 tests pass on first run; folds in 1 docstring rewrite for the grep gate)
3. **REFACTOR** — not applied; impls match the plan-spec sketch and don't need cleanup beyond the one docstring tweak folded into GREEN.

**Task 2 (ConversationInfoCard + TurnDetailCard + ChatHistoryCard + Detail page wiring + behaviour test):**

1. **RED** — `845645c` (test commit; 8 failing tests for ConversationDetailPage — failed because Detail.tsx still rendered the 07-12/07-13 placeholder)
2. **GREEN** — `c87db61` (feat commit; 4 files ship — 3 new components + Detail.tsx replaced — and 8/8 tests pass first try; no in-task fixes needed)
3. **REFACTOR** — not applied; impl matches the plan-spec sketch verbatim.

---
*Phase: 07-frontends-user-chat-admin-panel*
*Plan: 11*
*Completed: 2026-05-05*
