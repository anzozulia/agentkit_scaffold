# Phase 7: Frontends — User Chat + Admin Panel - Context

**Gathered:** 2026-05-05
**Status:** Ready for planning

<domain>
## Phase Boundary

Phase 7 ships both frontends — the user chat (forked from OpenAI's `customer-support` ChatKit sample) and the admin panel (forked from TailAdmin free MIT) — built **sequentially** (user FE first, feature-complete UFE-01..07; then admin FE AFE-01..06 + DASH-01..06 + CONV-01..10 + AGNT-01..05). Both frontends are **visually independent** (no shared styling files); they connect to the backend via the REST + WS contracts Phase 6 locked.

**In scope (34 requirements):**

- **User chat FE** (UFE-01..07) — Vite + React 19.2 + TS + Tailwind 3.4 + `@openai/chatkit-react`. Pre-chat name screen → ChatKit panel mount with defaults (streaming, retry, regenerate, attachment previews, copy, timestamps). Native attachment uploads (image + document, types from Phase 4 D-08 allowlist). Sliding-1h cookie session expiry handled by 401 → re-prompt name. Polished theme (accent + light/dark) consistent with the OpenAI sample's own approach.
- **Admin layout + login** (AFE-01..06) — Vite + React 19 + TS + Tailwind v4 + TailAdmin free MIT. Login (email + password) → JWT in `localStorage` → `Authorization: Bearer` on every fetch. Sidebar layout (Dashboard / Conversations / Agents) with dark-mode toggle. Responsive across `sm`/`md`/`lg`; sidebar collapses to hamburger below `md`. Logout clears JWT and returns to Login.
- **Admin Dashboard** (DASH-01..06) — KPI tiles (totals, averages, p50/p95) with mini-sparklines and context-aware delta colours; Recharts charts for volume (line), latency p50/p95 (dual-line), tool usage (horizontal bars), duration distribution (vertical bar histogram). Single dropdown combining range + granularity presets. Empty/loading/error states per panel.
- **Admin Conversations** (CONV-01..10) — Paginated TanStack-Table list with the 5 filters from Phase 6 D-27 (date range, status, agent, has-tool-calls, user-name search) rendered as removable chips with URL-encoded state. Click row → conversation detail page with two-card layout: chat history (left) + conversation info (right). AI-message metadata expands by **swapping the right info card** with the turn's tool calls + timings + token usage (back arrow returns to overview). Live toggle ON by default for active conversations, disabled for ended; auto-reconnect with backoff is silent (no badge); auto-scroll-when-at-bottom + floating bottom-centre "Jump to latest" pill.
- **Admin Agents management** (AGNT-01..05) — TanStack-Table list of 4 agents (`triage|order|catalog|returns`); click row navigates to `/agents/:key` edit page with model selector (TailAdmin-styled dropdown populated from `GET /api/admin/agents/models`) + CodeMirror 6 markdown-highlighted prompt editor. Explicit Save button with dirty-state guard (disabled until form changes); navigation-away confirm 'Discard changes?'. Save = optimistic update + refetch via TanStack Query mutation. AGNT-05 backend behaviour (no restart) verified end-to-end.

**Out of scope** (covered elsewhere):

- Backend changes — Phase 6 already locked the REST + WS contracts (D-26..D-58). Phase 7 consumes only.
- 50+ realistic seeded conversations to make the dashboard non-empty for screenshots — **Phase 8** (POL-01..02).
- Grafana dashboard provisioning — **Phase 8** (TOOL-01..05).
- Multi-stage Dockerfile FE polish + dev hot-reload override — **Phase 8** (DEPL-01..04). Phase 1 D-04 already shipped a buildable multi-stage Dockerfile per FE; Phase 7 doesn't re-do it.
- Playwright E2E covering the demo happy path — **Phase 8** (TEST-04). Phase 7 ships Vitest + RTL component tests bundled per plan; Phase 8 owns E2E.
- Layered-LLM-mocking strategy formalisation + cassette/MSW shape choice for the FE test layer — **Phase 8** (TEST-05). Phase 7 mocks backend per-test as needed.
- Demo seed walkthrough script `docs/DEMO.md` — **Phase 8** (POL-05).
- Cross-FE shared design system / component library — explicitly NOT done (D-08).

**Spec amendments needed during this phase** (planner: schedule a Wave-N reconciliation plan):

- **REQUIREMENTS.md UFE-05 SUPERSEDED.** Original wording: *"User frontend renders an inline handoff indicator when the AI hands off between agents ('Connecting you with Returns specialist…')"* — D-13 explicitly removes this; user FE shows pure messaging like the OpenAI demo with no agent metadata or handoff indicators. The handoff signal lives admin-side only (D-14: agent-name pill above each AI message). Planner: amend REQUIREMENTS.md UFE-05 wording in a Wave-N doc-only plan, OR delete UFE-05 and renumber. Either way, downstream agents must NOT add a handoff indicator to the user FE.
- **`/api/admin/stats/overview` payload may need extension** for D-24 KPI sparklines and D-22 latency time-series. Phase 6 D-31's response shape carries single p50/p95 latency points and only the volume series is bucketed. Researcher MUST confirm: (a) which sparkline series can be derived from existing data (e.g., total_conversations sparkline = sum the volume buckets); (b) which require backend extension (per-bucket message counts, per-bucket latency percentiles); (c) whether to extend `/stats/overview` (preferred — keeps single endpoint per D-31) or scope sparklines down to derivable metrics only. If a backend extension is needed, it lands as a small Phase 7 backend plan (NOT a Phase 6 retro) so phase boundaries stay clean.

</domain>

<decisions>
## Implementation Decisions

### Phase split & parallelism (user-selected)

- **D-01: Build sequence — user FE first (feature-complete UFE-01..07), THEN admin FE.** Hard checkpoint between the two. User FE is small (single page essentially) so this is bounded; clean fork story; admin work doesn't fight for context with chat work. Trade-off accepted: no maximum-parallelism throughput; the team works on one FE codebase at a time.

- **D-02: Plan granularity — many small focused plans.** Pattern from Phase 6 (6 plans / 12 reqs). Phase 7 lands at ~12-16 plans total. Ballpark plan list for the planner (researcher confirms exact set):
  - **User FE wave (~5-6 plans):** deps + scaffold; pre-chat name screen + binding; ChatKit panel mount + cookie integration; attachment + theme polish; final smoke + Vitest+RTL component tests.
  - **Admin FE wave (~9-10 plans):** deps + scaffold + routing/layout/auth shell; Login screen; Dashboard (KPI tiles + charts); Conversations List + filters/chips; Conversation Detail + Live WS; Agents list + edit page (CodeMirror); shared dark-mode toggle + theme; per-plan Vitest+RTL tests inline.
- **D-03: Test posture — Vitest + RTL bundled per plan.** Each component-shipping plan includes its tests; critical-path components (Login, ChatKit panel mount, Conversation Detail Live mode, Agent edit form) get behaviour tests; presentational components get smoke tests. Phase 8 owns Playwright E2E (TEST-04) and any cassette/MSW formalisation (TEST-05).
- **D-04: User FE feature-complete before admin FE starts.** All UFE-01..07 (pre-chat, ChatKit panel, attachments, sliding-TTL handling, theming) ship with green Vitest before the admin scaffold deps are touched. Hard checkpoint.

### Brand identity & theme (user-selected)

- **D-05: Colour palette — TailAdmin defaults (slate + sky-blue) for admin; ChatKit sample defaults for user FE.** Two slightly different blues; the FEs are visually independent on purpose (D-08). No shared palette config.
- **D-06: Dark mode — light + dark with toggle, default light.** Admin FE adds a toggle in the topbar (TailAdmin pattern). User FE follows the ChatKit sample's own dark-mode handling (sample-driven, not coordinated with admin). Persist admin theme preference to `localStorage`.
- **D-07: Brand mark — generic lucide-react icon + 'AgentKit' wordmark.** Same wordmark string in both FEs (sidebar header in admin; pre-chat title in user FE). Researcher picks the icon (suggested: `MessageSquare`, `Bot`, or `Sparkles`); commercial forks swap both via simple find-replace.
- **D-08: User FE and admin FE are visually independent.** **No shared styling files, no shared design tokens, no shared component library.** User FE = OpenAI ChatKit sample defaults (Tailwind 3.4 config). Admin FE = TailAdmin defaults (Tailwind v4 config). Each FE owns its own theme; consistency between them is intentionally limited to "both blue-ish + same wordmark." This locks Pitfall #24 (no Tailwind v3/v4 mixing risk) by removing any temptation to share. **Researcher MUST NOT propose a shared design system, monorepo packages, or design-token sync.**

### Conversation Detail — Live mode + metadata UX (user-selected)

- **D-09: Per-AI-turn metadata expansion — right-side details pane swaps content.** Click an AI message → the right info card swaps from "Conversation overview" to "Turn details" (tool calls, timings, token usage). A back arrow returns to overview. The two-card layout always renders chat-on-left + info-on-right; only the info card's content changes. No accordion in the chat thread; no modal overlay. Trade-off accepted: only one turn inspectable at a time; user has to switch back to see overview.
- **D-10: Live mode default — ON for active conversations, OFF and DISABLED for ended.** When `Conversation.status = active` (ended_at IS NULL per Phase 6 D-26) → toggle starts ON; WS auto-connects on mount. When `status = ended` → toggle is disabled with tooltip "Conversation ended — no live updates"; no WS connection at all. Clean signal of state.
- **D-11: Reconnect / connection-state UX — auto-reconnect with backoff, silent (no visible badge).** WS handler reconnects with exponential backoff (suggested: 1s → 2s → 4s → 8s → 16s, cap 30s; researcher confirms cap + max attempts at plan-write). Each reconnect triggers a fresh snapshot per Phase 6 D-35; FE merges via `queryClient.setQueryData(['conversation', id], …)` per Pitfall #15. **No 'Live' / 'Reconnecting' / 'Disconnected' status badge in the UI** — the user-facing experience is "data updates seamlessly OR doesn't." Trade-off accepted: if reconnection fails permanently the user sees stale data with no signal; mitigated by auto-retry being aggressive enough that short blips heal silently. (Permanent disconnect after max-retries: researcher's call whether to surface anything — could log to console, could fall back to a tiny indicator. Default: stay silent, log to console.)
- **D-12: Tool-call rendering — collapsible card per tool call.** Each tool call inside the right pane's "Turn details" view = a card. Header always visible: tool name + duration + success/error badge (red border if `error IS NOT NULL`). Click card → expands to show args (JSON, syntax-highlighted) + result (JSON, syntax-highlighted). Multiple tool calls in a turn render as a vertical list of cards.
- **D-13: User FE shows NO handoff indicator and NO agent metadata.** Pure messaging like the OpenAI demo — no "Connecting you with Returns specialist…" banner, no agent names visible to the end user. Implementation: `respond()` already emits text via `chatkit.agents.stream_agent_response` which is agent-agnostic; **no Phase 7 work is required to suppress agent identity from the wire** — the FE simply doesn't render any agent-name annotations. **THIS SUPERSEDES REQUIREMENTS.md UFE-05** (see "Spec amendments needed" in `<domain>` above). Planner: schedule a Wave-N spec-reconciliation plan.
- **D-14: Admin FE shows agent name as a pill above each AI message.** Inside the Conversation Detail chat-history left card, every AI message renders with the agent name (`TriageAgent | OrderLookupAgent | CatalogAgent | ReturnsAgent`) as a small pill/badge above the message bubble. Handoffs are visible because the badge changes between consecutive AI messages. **No explicit divider line** between turns where handoffs occur — the badge change alone communicates it. Researcher confirms exact `agent_name` strings against Phase 5's `build_*_agent` function output at plan-write (already noted in Phase 6 D-27).
- **D-15: Auto-scroll & jump-to-latest — floating pill at bottom-centre.** When user scrolls up from bottom of the chat history, a floating button "↓ Jump to latest" appears centred above the chat input area (or at the bottom of the chat card if no input). Click → scrolls to bottom and re-engages auto-scroll. Standard chat-app pattern. Hides when at bottom + auto-scroll engaged. No "X new messages" counter overlay.

### Agent edit form ergonomics (user-selected)

- **D-16: Edit page at `/agents/:key`** — dedicated full-page route. Click an agent row in the list → React Router navigates to `/agents/triage` (or whichever key). Breadcrumb: `Agents › Triage` in the page header. Back to list via breadcrumb click or browser back. URL is shareable (refresh-stable). Maps to Phase 6 D-41's `{key}` URL pattern.
- **D-17: Prompt editor — CodeMirror 6 with markdown highlighting.** `@codemirror/lang-markdown` + `@codemirror/state` + `@codemirror/view` (~150 KB total). Line numbers ON. Word-wrap ON. No tabs (insert spaces). Reasonable height (e.g. min-h-64, grow with content up to viewport-half). Lighter than Monaco; impressive in demo; valuable when prompts get long.
- **D-18: Model selector — custom styled dropdown matching TailAdmin's design system.** Reuse TailAdmin's existing styled `<select>` component (free MIT template ships one). Populated from `GET /api/admin/agents/models` (returns `{available_models: [str]}` per Phase 6 D-44). Default selection = current agent's model. Validation: client-side check that `model` is in the list before submit (server validates again per Phase 6 D-42). NOT a searchable combobox — overkill for the GPT-5 family allowlist (~5-10 entries).
- **D-19: Save flow — explicit Save button + dirty-state guard.** Save button stays disabled until form is dirty (any field changed from initial value). On click → PATCH via TanStack Query mutation with optimistic update + refetch on success. Toast notification on success: "TriageAgent updated — new instructions will apply on the next user message." (References AGNT-05 / Phase 6 D-42 no-restart guarantee directly.) On API error (e.g. `model not in available_models` 422) → field-level error rendered next to the model dropdown using the structured `detail = [{loc, msg, type}]` shape Phase 6 D-42 returns. **Navigation-away confirm:** if dirty + user clicks back / a sidebar link → confirm dialog "Discard changes?" with Cancel / Discard. React Router 7 `useBlocker` or `unstable_usePrompt` (researcher confirms current API).

### Pre-chat name screen (user-selected)

- **D-20: Layout — centered card on a soft background.** `max-w-md` card, centered vertically + horizontally on a soft slate background. Card content: small lucide icon + "AgentKit" wordmark; one-line tagline (researcher picks the copy — suggested: "Hi! I'm here to help with your order, catalog, and returns questions."); name input; "Continue" button. Mobile-friendly (card adapts to narrow viewport with sane padding). No hero illustration; no full-page split layout.
- **D-21: Name validation — trim whitespace + 1-50 chars; ALWAYS show the screen on every page load.** No `sessionStorage` cache, no auto-skip. Submit button disabled until input has 1-50 chars after trim. Allows Unicode (no ASCII restriction; supports `Ümøräd`-style names). On submit → POST `/api/chatkit/session` with `{user_name}` per Phase 4 D-19 → on 200, mount ChatKit. **UX consequence:** every page reload starts a NEW conversation row (since `/api/chatkit/session` always creates one per Phase 4 D-19). Researcher: this is the locked behaviour but flag if discovery suggests alternate (e.g., FE could call a `/api/chatkit/session/me` to resume an existing cookie-bound conversation if one exists; that would require a new backend endpoint — out of scope for v1 unless a follow-up gray area opens). For demo purposes, "fresh chat per page load" is a feature, not a bug.

### Dashboard — chart + KPI specifics (user-selected)

- **D-22: Chart-type-per-metric.**
  - **Volume:** Recharts `<LineChart>` — one Line series over time (current period only; no overlay of previous period in the chart itself; KPI tile carries the delta).
  - **Latency:** Recharts `<LineChart>` with two Lines — p50 (solid, thicker) + p95 (dashed). Same x-axis time buckets as volume.
  - **Tool usage:** Recharts `<BarChart>` rendered horizontally (`layout="vertical"`); one bar per tool name with success vs error stacked (success = primary colour, error = red). Sorted by total descending.
  - **Duration distribution:** Recharts `<BarChart>` rendered as a vertical histogram — bars across duration buckets (researcher decides bucket strategy at plan-write: equal-width or quantile-based). Y-axis = conversation count.
- **D-23: Time-range + granularity controls — single dropdown of preset combos.** One control in the dashboard header with options like: "Last 24h — hourly", "Last 7d — daily", "Last 30d — daily", "Custom range…". The "Custom range…" option opens a popover with two date pickers + an explicit hour/day toggle for granularity. Default = "Last 24h — hourly" (matches Phase 6 D-31 default). URL-encode current selection so refresh + share preserves view. Maps to `?range=24h|7d|30d|custom&granularity=hour|day&from&to` query (Phase 6 D-31).
- **D-24: KPI tiles WITH mini-sparklines embedded.** Each tile: metric label, big current value, color-coded delta arrow (per D-25), tiny "vs prev: X" subtext, AND a 60-pixel sparkline of the metric over the current period. **Sparkline data sourcing — researcher MUST reconcile against Phase 6 D-31 `/stats/overview` shape:**
  - `total_conversations` sparkline → **derivable** from `volume.buckets[].count` (cumulative or per-bucket count, researcher's call — per-bucket is cleaner for trend visualisation).
  - `total_messages` sparkline → **NOT derivable** — `volume.buckets` only counts conversations, not messages. Needs backend extension OR scope down to "no sparkline for this tile" OR derive from a separate query.
  - `avg_messages_per_conversation` sparkline → **NOT derivable** from current shape.
  - `avg_duration_ms` sparkline → **NOT derivable**.
  - `p50_turn_latency_ms` sparkline → **NOT derivable** — `latency.turn.p50_ms` is a single point, not bucketed.
  - `p95_turn_latency_ms` sparkline → **NOT derivable** for the same reason.
  - **Reconciliation options for the planner:**
    - (a) Extend `/api/admin/stats/overview` to add per-KPI bucketed series (preferred — keeps single endpoint per D-31; small backend amendment plan inside Phase 7).
    - (b) Scope sparklines down to only the metrics where data is derivable (`total_conversations` only; other tiles show no sparkline).
    - (c) Add a parallel `/api/admin/stats/sparklines` endpoint (rejected — splits the contract D-31 explicitly chose to keep singular).
  - **Decision pinned for the user choice (sparklines IN tiles), backend implementation TBD by researcher.** If researcher recommends (a), the planner schedules a small backend plan inside Phase 7's admin-FE wave, BEFORE the Dashboard plan. If (b), the planner notes which tiles render without sparklines.
- **D-25: Delta colour semantics — context-aware per metric.**
  - `total_conversations` ↑ = green (more usage = good).
  - `total_messages` ↑ = green (more engagement = good).
  - `avg_messages_per_conversation` ↑ = neutral grey (could be deeper engagement OR worse first-response quality — don't moralise).
  - `avg_duration_ms` ↑ = neutral grey (same ambiguity).
  - `p50_turn_latency_ms` ↑ = red (slower = bad).
  - `p95_turn_latency_ms` ↑ = red (slower = bad).
  - When `delta_pct` is null (Phase 6 D-33 divide-by-zero case): render "—" with neutral colour.

### Claude's Discretion

These weren't user-selected; researcher and planner pick concrete details aligned with the locked decisions above and prior-phase precedents.

- **D-26 (delegated): Routing — React Router 7 with code-based route config.** `BrowserRouter` + nested routes. Suggested route table:
  ```
  /                              → redirect to /dashboard if authed, /login otherwise
  /login                         → Login screen
  /dashboard                     → Dashboard (DASH-01..06)
  /conversations                 → Conversations List (CONV-01..03)
  /conversations/:id             → Conversation Detail (CONV-04..10)
  /agents                        → Agents List (AGNT-01)
  /agents/:key                   → Agent Edit (AGNT-02..05)
  *                              → 404 page
  ```
  ProtectedRoute wrapper checks `localStorage.getItem('jwt')` + decodes for expiry (no server roundtrip on every navigation — JWT is stateless per Phase 3 D-09). On unauth → redirect to `/login` with `?redirect=<original-path>` (AFE-06).

- **D-27 (delegated): TanStack Query setup — `QueryClient` defaults aligned with the WS merge story.** `staleTime: 30_000` (30s) for list/aggregate queries (Conversations list, Stats overview); `staleTime: 0` (always refetch on mount) for the Conversation Detail query because the WS handler does `queryClient.setQueryData` and we don't want a competing background refetch fight; `staleTime: Infinity` for the agents-models query (`['agents', 'models']`) since `app.state.available_models` is loaded at backend startup and effectively static for the session. `gcTime: 5 * 60_000` everywhere. Default `retry: 2`. Pitfall #15 mitigation: WS handler updates the `['conversation', id]` cache directly via `setQueryData((old) => …)`; no parallel local state.

- **D-28 (delegated): WebSocket hook (`useConversationStream`) — `useRef` for the WS instance, cleanup in `useEffect`, single connection per conversation_id.** Strict-Mode-safe (cleanup closes prior connection before mount runs again). Backoff schedule per D-11. Snapshot frame replaces cache; live event frames append/update via `setQueryData`. The hook accepts `{onSnapshot, onEvent, enabled}` and returns no public state (silent reconnect per D-11). Researcher confirms exact `Sec-WebSocket-Protocol` browser API at plan-write — `new WebSocket(url, [`Bearer.${jwt}`])` per Phase 6 D-46.

- **D-29 (delegated): Conversations list — TanStack Table v8.** Headless table; columns:
  - Started at (`created_at`) — formatted relative ("3h ago") with absolute on hover.
  - User name (`user_name`) — string.
  - Last activity (`last_activity_at`) — relative + absolute on hover; this is the default sort column descending per Phase 6 D-28.
  - Total messages (`total_turns`) — integer.
  - Total tool calls (`total_tool_calls`) — integer.
  - Status — pill: green "Active" or grey "Ended" (derived from `ended_at IS NULL` per Phase 6 D-26).
  - Agents — small badges showing `agents_involved` (Phase 6 D-30).
  Pagination: Phase 6 D-29 `page=1, page_size=50, max=200` — page-size selector in table footer.

- **D-30 (delegated): Filter chip + URL state encoding (CONV-02/03).**
  - Filter inputs sit in a row above the table: date-range picker (one popover with "from" and "to") + status select + agent select + has-tool-calls toggle + user-name search input.
  - Active filters render as removable chips below the filter inputs row (or stacked above the table on narrow viewports).
  - URL state: `?from=2026-04-01&to=2026-04-30&status=active&has_tool_calls=true&agent=TriageAgent&user_name=alice&page=1&page_size=50` — direct passthrough of Phase 6 D-27's filter shape.
  - Date picker library: researcher picks (suggested: `react-day-picker` v9 — small, headless, Tailwind-friendly).
  - User name search debounced 300ms before pushing to URL + refetching.

- **D-31 (delegated): Conversation Detail — left card chat rendering.** User messages from `chatkit_items` (role='user') + AI messages reconstructed from `turns` (role='assistant', joined via conversation_id, ordered by their respective timestamps per Phase 5 D-16). User messages render right-aligned (standard chat convention), AI messages left-aligned with the agent-name pill above per D-14. Timestamps relative + absolute on hover. Empty state copy: "Conversation hasn't started yet — waiting for the first message." Error rendering: turn rows where `error IS NOT NULL` show a red "Turn failed" badge with the error text expandable.

- **D-32 (delegated): Conversation Detail — right card initial state (Conversation Info per CONV-08).** Always visible until user clicks an AI message (D-09). Fields: user name, started at, ended at (or "Active" pill), last activity, total messages, agents involved (badges), total tool calls, total tokens (input + output + reasoning if any). Compact single-column layout; no expand/collapse needed.

- **D-33 (delegated): Login screen — minimal centered form.** Centered card; "Sign in" heading; email + password fields with inline error messages on validation failure (Zod schema via react-hook-form + @hookform/resolvers); single Sign In button with loading state during the POST `/api/admin/auth/login` call. Server-side errors (401 invalid credentials) shown as inline form-level error above the button. No "Remember me" checkbox in v1 (JWT TTL is 12h per Phase 3 D-09; that's enough). No "Forgot password" link (single seeded admin per Phase 3 D-01; rotate via `make seed-admin`). On success: store JWT in `localStorage`, redirect to `?redirect=<path>` if present else `/dashboard`.

- **D-34 (delegated): Layout — TailAdmin's stock sidebar + topbar.** Sidebar (left) with logo + nav (Dashboard / Conversations / Agents); topbar (top) with breadcrumb + dark-mode toggle + admin email display + logout button. Sidebar collapses to hamburger overlay below `md` (Pitfall #23). Mobile: sidebar pushes content out / drawer slides over (TailAdmin's default; researcher picks based on free template's actual implementation). Active route highlighted in sidebar.

- **D-35 (delegated): Loading + empty + error states.**
  - Loading: TailAdmin skeleton loaders (free template ships them) for table rows + chart panels + KPI tiles.
  - Empty: per panel, friendly copy ("No conversations in this range — try extending the date filter.") with a relevant action when one exists.
  - Error: per panel, "Failed to load — try again" with retry button (TanStack Query `refetch`).
  - ChatKit `onError`: catch and render a polished inline notice ("Something went wrong — please try again or refresh.") per Pitfall #16 / POL-04. (POL-04 maps to Phase 8 — Phase 7 lays the groundwork.)

- **D-36 (delegated): Form validation library — react-hook-form v7 + @hookform/resolvers + zod v4.** Per STACK.md. Used by Login and Agent Edit forms. Validation schemas live next to the form components.

- **D-37 (delegated): Build + dev workflow.**
  - Vite dev ports: user FE 5173 (default), admin FE 5174.
  - Both served via nginx in production (nginx.conf already scaffolded per Phase 1).
  - Make targets per FE (`make dev-user-frontend`, `make dev-admin-frontend`, `make build-user-frontend`, `make build-admin-frontend`, `make lint-user-frontend`, `make fmt-user-frontend`, `make test-user-frontend` and the matching admin set) — per-FE READMEs already advertise these as Phase 7 placeholders.
  - Container-as-canonical (Phase 1 D-08): tests run via `docker compose exec -T user-frontend npm run test` etc.
  - Hot-reload override polish (DEPL-04) is Phase 8.

- **D-38 (delegated): `.env.example` additions.** Phase 1 already pre-staged `VITE_BACKEND_URL` and `VITE_CHATKIT_DOMAIN_KEY` in a `[Phase 7]` block (lines 80-84). Phase 7 may add: `VITE_ADMIN_BACKEND_URL` if admin needs a separate origin (likely same as `VITE_BACKEND_URL`); no other Phase 7 env vars expected. CORS allowlist `FRONTEND_ORIGINS` (Phase 4 D-10) already covers both FE origins (`http://localhost:5173` for user; `http://localhost:5174` for admin) — researcher confirms 5174 is added at plan-write.

- **D-39 (delegated): TailAdmin license posture — free MIT only.** Per Pitfall #25 + Phase 1 admin-frontend README. Researcher MUST NOT use TailAdmin Pro components or pull from Pro figma exports. The free repo (`TailAdmin/free-react-tailwind-admin-dashboard`) is the only sanctioned source.

- **D-40 (delegated): User FE base — `openai/openai-chatkit-advanced-samples` `examples/customer-support`.** Per STACK.md. Researcher confirms current main HEAD at plan-write. The fork strategy: copy `services/user-frontend/src/*` from the sample's structure, replace branding, add the pre-chat name screen as the only architectural addition. ChatKit theme prop usage: stick close to the sample's defaults (D-08); minor tweaks allowed but no full theme rewrite.

- **D-41 (delegated): Mobile pass — explicit `sm`/`md`/`lg` audit per page (Pitfall #23).** Each plan that ships a page includes an explicit "test at `sm`/`md`/`lg`" verification step. Hover-only interactions wrapped in `@media (hover: hover)`. Tables become card lists below `md` for the Conversations list (per Pitfall #23). Conversation Detail's two-card layout stacks vertically below `lg` (chat first, info below).

- **D-42 (delegated): Test posture per plan.** Vitest + RTL + MSW (when needed for backend mocking). TanStack Query test wrapper helper (`renderWithQueryClient`) lives in a shared test utility module. Critical-path components covered: Login (auth flow), Pre-chat name screen (validation + submit), Conversations List (filter + pagination), Conversation Detail (snapshot render + Live mode WS merge with mocked WS), Agent edit form (CodeMirror integration, dirty-state guard, save success/error, model validation). Presentational components: smoke tests (renders without crashing).

- **D-43 (delegated): Logout behaviour.** Click logout → POST `/api/admin/auth/logout` (returns 204 per Phase 3) for hygiene → clear `localStorage.getItem('jwt')` → navigate to `/login`. Don't wait for the POST to succeed before clearing (best-effort logout).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Project-level (must-read)
- `.planning/PROJECT.md` — §"Active" (UFE / AFE / DASH / CONV / AGNT requirements); §"Constraints" (REST default + WS only for live chat-history; React + Tailwind admin; TailAdmin reference); §"Key Decisions" (per-agent model selection editable from admin panel; backend DB source of truth for conversations).
- `.planning/REQUIREMENTS.md` — Phase 7 maps to UFE-01..07 + AFE-01..06 + DASH-01..06 + CONV-01..10 + AGNT-01..05 = **34 requirements**. Cross-cutting AUTH-05 + AUTH-06 already satisfied server-side by Phases 3 + 6; Phase 7 satisfies the FE side. **UFE-05 SUPERSEDED by D-13 — schedule a Wave-N spec amendment.**
- `.planning/ROADMAP.md` §"Phase 7: Frontends — User Chat + Admin Panel" — Goal, 5 success criteria, guardrails referencing PITFALLS #15, #23, #24, #25, #11, #4. Research flag (load-bearing): "WS reconnection UX, snapshot-replay merge with live events, sequence-number protocol for resync — pitfall #15 deserves a focused planning pass at the start of admin FE work." → addressed by D-09..D-15 + D-27..D-28.
- `CLAUDE.md` — Convention summary; relevant items:
  - "REST default; WebSocket only for the admin live conversation-detail stream. No WS proliferation." → D-11 / D-28 honour.
  - "Single-worker uvicorn in v1." → admin WS auto-reconnect tolerates server restarts.
  - "Don't wrap ChatKit / Agents SDK primitives." → user FE uses `@openai/chatkit-react`'s `useChatKit` directly; no `IChatService` wrapper.

### Stack & architecture (must-read for researcher and planner)
- `.planning/research/STACK.md`:
  - §"Top-Line Recommendations" — User FE pinned to `customer-support` sample fork (Vite 7 + React 19.2 + `@openai/chatkit-react@^1.5` + Tailwind 3.4); Admin FE pinned to TailAdmin free MIT fork (React 19 + TS + Tailwind v4) + TanStack Query v5 + TanStack Table v8 + Recharts 3 + native `WebSocket` + react-router v7 + react-hook-form v7 + zod v4 + lucide-react.
  - §"Core Technologies — User Frontend" — fork target URL, Tailwind 3.4 lock, `@openai/chatkit-react` API surface (`useChatKit({ api: { url, domainKey, uploadStrategy } })`).
  - §"Core Technologies — Admin Frontend" — TailAdmin free MIT lock, TanStack Query / Table v8 / Recharts 3 / RR v7 / `react-hook-form` + `zod` + `@hookform/resolvers`.
  - §"JWT handling on the admin" — locked to `localStorage` + `Authorization: Bearer` per AFE-05/06.
  - **Note: STACK.md mentions "WS ticket via REST endpoint" for WS auth** — this is **SUPERSEDED by Phase 6 D-46** (use `Sec-WebSocket-Protocol: Bearer.<jwt>` subprotocol). Researcher MUST use Phase 6's pattern, not STACK.md's older guidance.
  - §"Pre-chat name screen pattern" — sketch matching D-21 (sessionStorage gate; D-21 supersedes the sessionStorage cache part — always show the screen).
- `.planning/research/PITFALLS.md`:
  - **#15** TanStack Query cache + WebSocket double-source-of-truth → D-09..D-15, D-27..D-28 (single source via `queryClient.setQueryData`; useRef for WS; useEffect cleanup; snapshot replaces cache).
  - **#23** Mobile responsiveness in TailAdmin defaults → D-41 (per-page sm/md/lg audit; tables → cards below md; @media (hover:hover) wrap; two-card detail stacks vertically below lg).
  - **#24** Tailwind v4 vs v3 mixing → D-08 (visually independent FEs prevent any mixing risk; user FE pinned 3.4, admin pinned 4.x, no shared config).
  - **#25** TailAdmin license posture → D-39 (free MIT only).
  - **#11** session/domain-key auth for ChatKit → user FE consumes `VITE_CHATKIT_DOMAIN_KEY` env (already in `.env.example` Phase 7 block). Production swap is documented in `FORK_CHECKLIST.md`.
  - **#4** hardcoded model IDs → D-18 (model dropdown loads from `/api/admin/agents/models` per Phase 6 D-44).
  - **#16** demo wow features that break on deviation → D-35 (loading + empty + error per panel; ChatKit `onError` polished fallback).
- `.planning/research/ARCHITECTURE.md`:
  - **§4.1** Admin REST surface — partially superseded by Phase 6 CONTEXT (single `/stats/overview`, `min_turns/max_turns` dropped). Phase 7 consumes Phase 6's locked shape, NOT ARCHITECTURE §4.1's older sketch.
  - **§4.2** WebSocket protocol — superseded in places by Phase 6 D-36 (`{seq, server_ts, type, data}` envelope). Phase 7 consumes Phase 6's locked envelope.
  - **§5** User Frontend ↔ Backend Contract — partially superseded by Phase 4 D-19 (no `client_secret`, no `getClientSecret`, self-hosted ChatKit). Phase 7 follows Phase 4's reconciled contract: `POST /api/chatkit/session {user_name}` returns `{conversation_id}`; cookie is the credential.
- `.planning/research/SUMMARY.md` — cross-cutting research synthesis.
- `.planning/research/FEATURES.md` — feature matrix (admin observability rows).

### Phase 1–6 carry-forward (locked — do NOT re-litigate)
- `.planning/phases/01-foundation-build-harness/01-CONTEXT.md` — Phase 7 inherits:
  - **D-04** production-shape Dockerfile (FE images already buildable; Phase 8 owns final polish).
  - **D-08** container-as-canonical-execution.
  - **Per-FE Tailwind major pinning** (user 3.4, admin 4.x — locked in scaffolds + READMEs).
- `.planning/phases/03-backend-foundations-admin-auth/03-CONTEXT.md` — Phase 7 inherits:
  - **D-09** JWT 12h stateless, no refresh, no denylist — admin FE just stores it; no refresh dance needed.
  - **D-10** `/api/admin/auth/{login,logout,me}` — admin FE Login → POST /login; Logout → best-effort POST /logout per D-43.
- `.planning/phases/04-chatkit-integration/04-CONTEXT.md` — Phase 7 inherits:
  - **D-01..D-04** HttpOnly cookie identity model (1h sliding TTL); FE consumes via `credentials: 'include'` on every `/api/chatkit*` request.
  - **D-08** 25MB attachment cap; PNG/JPEG/WEBP/PDF allowlist — UFE-06 native ChatKit attachment uploads honour these (server enforces).
  - **D-10** CORS allowlist `FRONTEND_ORIGINS` env-driven; `allow_credentials=True` — researcher confirms admin FE port (5174) is in the dev allowlist at plan-write.
  - **D-19 LOCKED** self-hosted ChatKit; no `client_secret`, no `getClientSecret`. FE uses `useChatKit({ api: { url: '/api/chatkit', domainKey: VITE_CHATKIT_DOMAIN_KEY } })` per the customer-support sample's self-hosted variant.
- `.planning/phases/05-multi-agent-ai-core-persist-observability/05-CONTEXT.md` — Phase 7 inherits:
  - **D-04** seeded models — admin FE PATCH validates against `/api/admin/agents/models` returning the GPT-5 family allowlist + offline-first fallback `["gpt-5.4", "gpt-5.4-mini"]`.
  - **D-22** 4 agents seeded with keys `triage|order|catalog|returns`; agent_name strings `TriageAgent | OrderLookupAgent | CatalogAgent | ReturnsAgent`. Admin FE D-14 pill renders these strings; Phase 7 D-29 list `agents_involved` badges render them.
  - **D-11** `ConversationBus` event surface = 5 types (`turn_started | turn_completed | tool_call_started | tool_call_completed | handoff`). Admin FE WS handler switches on these per D-28; the FE renders the resulting state changes (no UI for `handoff` events on the user FE per D-13; admin FE pill change reflects them per D-14).
- `.planning/phases/06-admin-rest-websocket-live-stream/06-CONTEXT.md` — Phase 7 PRIMARY upstream contract source. Inherits ALL of:
  - **D-26** Conversation status `active | ended` derived (no `failed` filter). Admin FE D-29 status pill + D-30 status filter only carry these two values.
  - **D-27** Filter set: `from&to&status&has_tool_calls&agent&user_name&page&page_size` — direct passthrough to admin FE D-30 URL state.
  - **D-28** Default sort `last_activity_at DESC` — admin FE D-29 default.
  - **D-29..D-30** Pagination shape `{items, page, page_size, total, has_next}`; defaults page=1, page_size=50, max=200 — admin FE D-29 honours.
  - **D-31..D-34** Stats endpoint single `/stats/overview` with `?range&granularity&from&to`; comparison-period `{current, previous, delta_pct}`; no cache. Admin FE D-23/D-24/D-25 consume; D-24 sparkline reconciliation flagged.
  - **D-35..D-38** WS contract: `{seq, server_ts, type, data}` envelope; snapshot-on-every-connect; 30s server-sent ping (FE no need to reply per D-53). FE merges via `queryClient.setQueryData` per Pitfall #15.
  - **D-36** WS event types literal: `snapshot | turn_started | turn_completed | tool_call_started | tool_call_completed | handoff | ping`. Admin FE D-28 hook switches on these.
  - **D-40** Conversation detail shape: tool_calls embedded under each turn; `chatkit_items` separate. Admin FE D-31 + D-32 consume.
  - **D-41** Agent URL = `/api/admin/agents/{key}`. Admin FE D-16 navigates to `/agents/triage` etc.
  - **D-42** PATCH body `{model?, instructions?}`; server returns full updated row + structured 422 detail on model-not-allowed. Admin FE D-19 consumes.
  - **D-43** Agent list response shape `{key, display_name, role, model, instructions, updated_at, updated_by_admin_id}`. Admin FE D-29-equivalent agents-list table.
  - **D-44** `GET /api/admin/agents/models` returns `{available_models: [str]}`. Admin FE D-18 consumes.
  - **D-46** WS auth `Sec-WebSocket-Protocol: Bearer.<jwt>` subprotocol — admin FE D-28 hook uses `new WebSocket(url, [`Bearer.${jwt}`])`. SUPERSEDES STACK.md's older "WS ticket via REST" pattern.

### Conventions and operational context
- `docs/adr/0001-org-id-convention.md` — single-tenant default; admin FE doesn't need to think about it (server applies).
- `FORK_CHECKLIST.md` §1–§3 — Phase 7 adds NO new fork concerns beyond:
  - Replacing the lucide icon + "AgentKit" wordmark in both FEs (per D-07).
  - Replacing the user FE pre-chat tagline copy.
  - Replacing TailAdmin's stock palette if a fork wants its own brand (per D-05).
  - Setting `VITE_BACKEND_URL` + `VITE_CHATKIT_DOMAIN_KEY` to per-fork production values.
- `docs/branching.md` — Phase 1 trunk policy; Phase 7 work follows.
- `docs/testing/llm-mocking.md` — Phase 1 layered LLM-mocking strategy; Phase 7 FE tests don't hit OpenAI (admin FE never; user FE Vitest tests mock the ChatKit panel boundary).

### Reference material (read-only — do not modify)
- `PROJECT_KICKOFF.md` (repo root) — kickoff doc; relevant only for tone/visual-direction sanity check.
- **External (not in this repo):**
  - `openai/openai-chatkit-advanced-samples/examples/customer-support` — fork target for user FE (D-40).
  - `TailAdmin/free-react-tailwind-admin-dashboard` — fork target for admin FE (D-39).
  - `@openai/chatkit-react` docs — `useChatKit` API + theme prop + onError handling.
  - TanStack Query v5 + TanStack Table v8 + Recharts 3 + React Router 7 + CodeMirror 6 + react-day-picker 9 docs — researcher confirms current API at plan-write.

### Operational state files
- `.env.example` — `[Phase 7]` block already pre-staged at lines 80-84 with `VITE_BACKEND_URL` + `VITE_CHATKIT_DOMAIN_KEY`. Researcher: confirm whether `FRONTEND_ORIGINS` needs `http://localhost:5174` added for the admin FE dev port (Phase 4 D-10 + D-15 added 5173 only).
- `services/user-frontend/` — Phase 1 stub (App.tsx + main.tsx + index.css + vite.config.ts + tailwind.config.js + Dockerfile + nginx.conf). Phase 7 OVERWRITES `src/*` with the customer-support fork structure + adds the pre-chat name screen.
- `services/admin-frontend/` — Phase 1 stub (App.tsx + main.tsx + index.css + vite.config.ts + Dockerfile + nginx.conf). Phase 7 OVERWRITES `src/*` with the TailAdmin fork structure + adds Login + Dashboard / Conversations / Agents pages.
- `docker-compose.yml` + `docker-compose.override.yml` — Phase 1 D-04 already wired both FE services. Phase 7 adds NO compose changes (per-FE deps + nginx already in place).

### Locked decisions (carrying forward — do NOT re-litigate during planning)
- WS-04 hard cap: `/api/admin/ws/conversations/{id}` is the ONLY WS endpoint admin FE consumes; conversations list refreshes via TanStack Query polling, NOT WS.
- Single-worker uvicorn pinned (BEND-07) — admin FE auto-reconnect (D-11) tolerates the resulting tiny restart windows transparently.
- Per-FE Tailwind major pinning (Pitfall #24) — user FE 3.4, admin FE 4.x, NO shared config (D-08).
- TailAdmin free MIT only (Pitfall #25 / D-39).
- JWT in `localStorage` for admin FE (STACK.md §"JWT handling on the admin"); `Authorization: Bearer` on every fetch.
- WS auth via `Sec-WebSocket-Protocol: Bearer.<jwt>` subprotocol (Phase 6 D-46) — supersedes STACK.md's older "WS ticket via REST" sketch.
- Self-hosted ChatKit; no `client_secret`, no `getClientSecret` (Phase 4 D-19).
- HttpOnly cookie credential for user FE; sliding 1h TTL (Phase 4 D-04).
- 25MB attachment cap; PNG/JPEG/WEBP/PDF allowlist (Phase 4 D-08).
- 4 agents seeded `triage|order|catalog|returns` with per-key admin URL `/api/admin/agents/{key}` (Phase 5 D-22 + Phase 6 D-41).
- Models loaded from `/api/admin/agents/models` (no hardcoded model IDs — Phase 5 D-14 + Pitfall #4).
- Conversation status binary `active | ended` derived from `ended_at IS NULL` (Phase 6 D-26).
- Pagination offset/limit `{items, page, page_size, total, has_next}`; default 50, max 200 (Phase 6 D-29 + D-30).
- Stats single `/stats/overview` endpoint with comparison-period `{current, previous, delta_pct}` (Phase 6 D-31 + D-33).
- WS frame envelope `{seq, server_ts, type, data}`; snapshot-on-every-connect; 30s ping (Phase 6 D-35..D-38).
- Tool_calls embedded under each turn in conversation detail (Phase 6 D-40).
- pydantic-settings + `.env` only for backend config (FOUND-04); FE uses `import.meta.env.VITE_*` Vite convention.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets (Phase 1 scaffolds + Phase 3-6 backend contracts)

- **`services/user-frontend/`** — Phase 1 stub. Production-shape multi-stage Dockerfile (node:22-alpine build → nginx:1.27-alpine serve). `vite.config.ts` (default React + SWC), `tailwind.config.js` (Tailwind 3.4 with default content globs), `eslint.config.js` (modern flat config), `postcss.config.js`. `src/main.tsx` is the React entry; `src/App.tsx` is the placeholder. Phase 7 OVERWRITES `src/*` entirely with the `customer-support` sample structure + pre-chat name screen.
- **`services/admin-frontend/`** — Phase 1 stub. Production-shape multi-stage Dockerfile. `vite.config.ts` (default React + SWC), `postcss.config.js` with `@tailwindcss/postcss` plugin (Tailwind v4 native), no `tailwind.config.js` (v4 prefers CSS-first config via `@theme`). `eslint.config.js` (modern flat config). Phase 7 OVERWRITES `src/*` entirely with the TailAdmin fork structure.
- **`.env.example`** lines 80-84 — `[Phase 7]` block pre-staged with `VITE_BACKEND_URL=http://localhost:8000` + `VITE_CHATKIT_DOMAIN_KEY=${CHATKIT_DOMAIN_KEY}`. Phase 7 may add `VITE_ADMIN_BACKEND_URL` if discovery requires; otherwise reuses `VITE_BACKEND_URL`.
- **Backend contract surface (Phase 3-6 — locked):**
  - `POST /api/admin/auth/login {email, password}` → `{access_token: string}` on 200; 401 on invalid (Phase 3 D-10).
  - `POST /api/admin/auth/logout` → 204 (Phase 3 D-10).
  - `GET /api/admin/auth/me` → `{id, email, ...}` on 200 (Phase 3 D-10) — useful for verifying token validity at app boot.
  - `GET /api/admin/conversations?from&to&status&has_tool_calls&agent&user_name&page&page_size` → paginated `{items, page, page_size, total, has_next}` (Phase 6 D-27..D-30).
  - `GET /api/admin/conversations/{id}` → `ConversationDetailResponse` with embedded turns + tool_calls + chatkit_items (Phase 6 D-40).
  - `GET /api/admin/agents` → `[AgentConfigResponse {key, display_name, role, model, instructions, updated_at, updated_by_admin_id}]` (Phase 6 D-43).
  - `GET /api/admin/agents/models` → `{available_models: [str]}` (Phase 6 D-44).
  - `PATCH /api/admin/agents/{key} {model?, instructions?}` → updated `AgentConfigResponse` on 200; 422 with `detail = [{loc, msg, type}]` on model-not-allowed (Phase 6 D-42).
  - `GET /api/admin/stats/overview?range&granularity&from&to` → `StatsOverviewResponse` with kpis + volume + latency + tool_usage + durations + comparison_period (Phase 6 D-31).
  - `WS /api/admin/ws/conversations/{id}` (subprotocol `Bearer.<jwt>`) → snapshot frame then live event stream (Phase 6 D-35..D-46).
  - `POST /api/chatkit/session {user_name}` → `{conversation_id}` + Set-Cookie sliding-1h (Phase 4 D-19).
  - `POST /api/chatkit` → ChatKit transport endpoint (Phase 4 D-19).
  - `POST /api/chatkit/attachments/{id}/upload` + `GET /api/chatkit/attachments/{id}/content` → ChatKit native attachment endpoints (Phase 4 D-04).

### Established Patterns
- **Mobile-first Tailwind conventions** (Pitfall #23) — write `flex flex-col md:flex-row` not `md:flex-row` after a presumed-row default. Phase 7 D-41 enforces.
- **Container-as-canonical** (Phase 1 D-08) — `docker compose exec -T user-frontend npm run test` for Vitest runs.
- **Per-FE Tailwind major pinning** (Pitfall #24 + Phase 1 READMEs) — never mix v3 and v4 components in one app.
- **Defense-in-depth JWT** (Phase 3 + 03-11 gap closure) — backend already enforces; FE just stores + sends. FE may also decode the JWT (no signature verification needed; just parse `exp`) to redirect to `/login` proactively before the next 401.
- **Org_id discipline** (ADR 0001) — backend handles; FE never sends or sees `org_id` (single-tenant default).

### Integration Points
- **`backend:8000` (internal compose) / `localhost:8000` (host)** — both FEs target this for REST + WS. Vite dev proxy (`vite.config.ts`) can route `/api/*` to the backend if needed; alternatively use `VITE_BACKEND_URL` env directly.
- **CORS** — backend `FRONTEND_ORIGINS` env (Phase 4 D-10) + `allow_credentials=True` already cover user FE port 5173. Researcher: confirm 5174 (admin FE) needs adding.
- **`infra/postgres/init.sql`** — NO Phase 7 changes (FE doesn't touch DB).
- **Pre-commit hooks** — ESLint + Prettier (Phase 1 D-05) apply to all new TS/TSX files; researcher confirms TanStack/Recharts/CodeMirror types resolve cleanly.
- **Phase 6 hand-off (consumed):** all REST + WS contracts above are stable; Phase 7 is a pure consumer.
- **Phase 8 hand-off (produced):**
  - Both FEs are Vitest-test-covered per plan (D-03); Phase 8 TEST-04 builds Playwright E2E on top.
  - Both FEs are buildable + deployable via existing Phase 1 Dockerfiles; Phase 8 DEPL-* polishes (hot-reload override, image size optimisation, demo-vs-dev compose profile differentiation).
  - Dashboard charts are populated by whatever real data exists; Phase 8 POL-01..02 seeds 50+ realistic conversations so the dashboard isn't empty in screenshots.
  - Theme + accent + ChatKit `onError` polished (D-35) — Phase 8 POL-03..04 layers final demo polish.

</code_context>

<specifics>
## Specific Ideas

- **User explicitly chose User FE first, then admin FE** (D-01) — declined parallel waves and admin-first. **Researcher MUST plan user FE plans 1-N to land before any admin FE plan starts.**
- **User explicitly chose many small focused plans** (D-02) — declined medium and large grouping. Phase 7 lands at ~12-16 plans total.
- **User explicitly chose tests bundled per plan** (D-03) — declined end-of-FE test wave and Phase 8 deferral. Each component-shipping plan ships tests.
- **User explicitly chose feature-complete user FE before admin starts** (D-04) — declined the foundation-only-then-parallel variant.
- **User explicitly chose TailAdmin defaults for admin colours, ChatKit sample defaults for user FE** (D-05) — declined custom palette and shared accent.
- **User explicitly chose light + dark with toggle, default light** (D-06) — declined light-only and system-preference-no-toggle.
- **User explicitly chose generic lucide icon + 'AgentKit' wordmark** (D-07) — declined text-only and custom SVG logo.
- **User explicitly chose visually independent FEs — NO shared styling files at all** (D-08, free-text answer) — declined the lighter "same accent + native shells" option AND the strict-shared-component-package option. **Researcher MUST NOT propose monorepo packages, shared design tokens, or any cross-FE styling sync. Each FE owns its own theme entirely.**
- **User explicitly chose right-side details pane that swaps content for AI-turn metadata** (D-09) — declined inline accordion under message and modal overlay. **Researcher MUST NOT use accordion or modal patterns for turn detail.**
- **User explicitly chose Live ON for active, OFF and DISABLED for ended** (D-10) — declined always-OFF and always-ON.
- **User explicitly chose silent auto-reconnect, NO badge** (D-11) — declined badge-with-status and manual-reconnect-button. **Researcher MUST NOT add a 'Live'/'Reconnecting'/'Disconnected' badge to the UI. Console log is fine; no UI surface.**
- **User explicitly chose collapsible card per tool call** (D-12) — declined flat-with-always-visible-JSON and tabbed.
- **User explicitly chose user FE has NO handoff indicator and NO agent metadata** (D-13, free-text answer) — declined the inline divider option AND the dual-divider+badge variant. **THIS SUPERSEDES REQUIREMENTS.md UFE-05; planner schedules Wave-N spec amendment.**
- **User explicitly chose admin FE shows agent name as a pill above each AI message** (D-14, half of free-text answer) — declined the dual-divider+badge variant. **Researcher MUST NOT add a divider line between turns where handoffs occur — pill change alone communicates it.**
- **User explicitly chose floating pill at bottom-centre for jump-to-latest** (D-15) — declined bottom-right FAB and inline-banner variants.
- **User explicitly chose dedicated edit page at `/agents/:key`** (D-16) — declined modal, drawer, and inline-row-expand. **Researcher MUST use full-page route, NOT modal or drawer.**
- **User explicitly chose CodeMirror 6 with markdown highlighting** (D-17) — declined plain textarea and Monaco. **Researcher MUST use CodeMirror 6 specifically (not Monaco, not a plain textarea).**
- **User explicitly chose TailAdmin-styled custom dropdown for model selector** (D-18) — declined searchable combobox and native `<select>`. Reuse TailAdmin's free-template select component.
- **User explicitly chose explicit Save button + dirty-state guard + navigation confirm** (D-19) — declined instant-debounced-autosave and explicit-confirm-dialog-on-save.
- **User explicitly chose centered card on soft background for pre-chat** (D-20) — declined hero-split and minimal-no-card.
- **User explicitly chose trim + 1-50 chars + always show the screen (no sessionStorage cache)** (D-21) — declined the auto-skip-from-cache options. **Consequence: each page reload starts a fresh `/api/chatkit/session` POST and a new Conversation row.** Researcher: this is intended; if discovery suggests a "resume existing cookie" backend endpoint, that's a follow-up gray area, not a Phase 7 commitment.
- **User explicitly chose Line + dual-Line + horizontal-Bar + vertical-Bar histogram chart types** (D-22) — declined the area+donut variant and the bar-for-volume variant.
- **User explicitly chose single dropdown of preset combos for time range + granularity** (D-23) — declined dual pill-button groups and range-pills-only.
- **User explicitly chose KPI tiles WITH mini-sparklines** (D-24) — declined the no-sparkline horizontal-row variant and the 3-hero-3-secondary tier variant. **Backend reconciliation flagged: `/api/admin/stats/overview` shape may need extension; researcher options (a)/(b)/(c) outlined in D-24.**
- **User explicitly chose context-aware delta colours per metric** (D-25) — declined neutral-grey-always and naive-up-is-green. **Researcher MUST apply: green ↑ for volume metrics, red ↑ for latency metrics, neutral grey for ambiguous (avg messages/conv, avg duration), "—" for null delta.**

</specifics>

<deferred>
## Deferred Ideas

### From this discussion
- **Admin FE 'Live' / 'Reconnecting' / 'Disconnected' connection-state badge** — D-11 explicitly declined. v2 if real demand emerges from demo runs (e.g., a presenter wants the signal during a deliberate-disconnect demo).
- **Resume-existing-conversation backend endpoint (`/api/chatkit/session/me` or similar)** — D-21 always-show-screen UX consequence. v2 if "fresh chat per page load" turns out to be friction in demos.
- **Searchable model combobox** (e.g. headlessui Combobox) — D-18 chose TailAdmin styled `<select>`. v2 if `/v1/models` returns >20 models and scrolling becomes painful.
- **Monaco-style code editor for prompt** — D-17 chose CodeMirror 6. v2 if prompts grow to multi-hundred-line scripts requiring find/replace + multi-cursor.
- **Custom SVG logo** — D-07 chose generic lucide icon. v2 / per-fork concern.
- **Single shared accent colour across both FEs** — D-05 declined; D-08 strengthens. v2 / per-fork brand customisation.
- **Strict component sharing across FEs (monorepo packages, shared design tokens)** — D-08 explicitly declined. NEVER for this scaffold (per-fork choice if a fork wants it).
- **Inline accordion under AI message for turn metadata** — D-09 declined. v2 if right-pane swap turns out to be friction.
- **Modal overlay for turn metadata** — D-09 declined. NEVER (modals fight with chat-flow context).
- **Inline divider line between turns where handoffs occur (admin FE)** — D-14 declined. v2 if pill change alone proves too subtle.
- **User FE inline handoff indicator ('Connecting you with Returns specialist…')** — D-13 explicitly removed; SUPERSEDES UFE-05. NEVER for v1 (user FE is pure messaging like the OpenAI demo).
- **Bottom-right FAB for jump-to-latest** — D-15 declined. v2 if bottom-centre pill looks awkward at certain viewport sizes.
- **'X new messages' counter inline banner for jump-to-latest** — D-15 declined. v2.
- **Side drawer for agent edit** — D-16 declined. v2 if full-page navigation feels heavy for tweaks.
- **Modal dialog for agent edit** — D-16 declined.
- **Inline row expand for agent edit** — D-16 declined.
- **Plain textarea prompt editor** — D-17 declined.
- **Native `<select>` model selector** — D-18 declined.
- **Instant debounced autosave for agent edit** — D-19 declined. NEVER for production-shaped flows.
- **Explicit confirm dialog on Save click** — D-19 declined. v2 if accidental-save becomes a pattern.
- **'Use a different name' link on pre-chat (cached-name shortcut)** — D-21 always-show-screen declines this. v2.
- **Hero illustration on pre-chat** — D-20 chose minimal centered card. v2 / per-fork brand customisation.
- **Area + donut + density chart variants** — D-22 declined. v2 if Recharts area/donut compose better with TailAdmin's panel cards.
- **Dual pill-button groups for range + granularity** — D-23 declined. v2 if combined dropdown turns out to be inflexible.
- **Sparkline-less KPI tiles** — D-24 declined. NEVER (sparklines are a locked aesthetic choice).
- **3-hero-3-secondary KPI tier hierarchy** — D-24 declined.
- **Always-grey delta arrows** — D-25 declined.
- **Naive 'up = always green' delta colour** — D-25 declined.
- **Visible Live / Reconnecting badge during WS reconnect** — D-11 declined. (Repeated for emphasis — researcher MUST NOT slip this in.)
- **Per-metric `/api/admin/stats/sparklines` parallel endpoint** — D-24 reconciliation option (c), explicitly rejected. Research must use option (a) backend extension OR (b) scope-down, not (c).

### Implicit deferrals (mapped to other phases per ROADMAP.md)
- **Playwright E2E covering the demo happy path** — Phase 8 (TEST-04).
- **Layered-LLM-mocking strategy + cassette/MSW formalisation for FE tests** — Phase 8 (TEST-05).
- **50+ realistic seeded conversations to populate dashboards** — Phase 8 (POL-01..02).
- **Grafana dashboard provisioning that mirrors `/stats/overview`** — Phase 8 (TOOL-01..05).
- **FE multi-stage Dockerfile production polish + dev hot-reload override** — Phase 8 (DEPL-01..04). Phase 1 D-04 already shipped buildable images.
- **Demo walkthrough script (`docs/DEMO.md`)** — Phase 8 (POL-05).
- **Loading + empty + error state polish across every async surface** — Phase 8 (POL-03). Phase 7 D-35 lays the groundwork.
- **ChatKit `onError` polished UI fallback** — Phase 8 (POL-04). Phase 7 D-35 lays the groundwork.
- **Audit log of admin agent edits** — v2 (FUT-03).
- **Per-prompt version history / diff viewer** — v2 (FUT-08).
- **A/B testing framework for prompts/models** — v2 (FUT-09).
- **AI cost / token-spend dashboard widgets** — v2 (COST-01..03).
- **CSAT / NPS rating after each conversation** — v2 (FUT-02).
- **End-user authentication beyond a name input** — v2 (FUT-01).
- **Conversation summary / cross-conversation memory** — v2 (FUT-07).
- **Voice / audio input modalities** — v2 (FUT-04).

### Reviewed Todos (not folded)
None — `gsd-sdk query todo.match-phase 7` returned `todo_count: 0`. Researcher confirms no pending todos at plan-write.

</deferred>

---

*Phase: 07-frontends-user-chat-admin-panel*
*Context gathered: 2026-05-05*
