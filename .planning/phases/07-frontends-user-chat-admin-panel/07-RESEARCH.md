# Phase 7 — Frontends Research

**Researched:** 2026-05-05
**Domain:** Vite + React 19 + TypeScript frontends — User FE (`@openai/chatkit-react` self-hosted fork of `customer-support` sample, Tailwind 3.4) + Admin FE (TailAdmin free MIT fork, Tailwind v4, TanStack Query/Table v5/v8, Recharts 3, native WebSocket, CodeMirror 6)
**Confidence:** HIGH (every npm version verified against the registry, every backend contract verified against the actual Phase 4/6 code already shipped, every locked decision lifted verbatim from `07-CONTEXT.md` and `07-UI-SPEC.md`).

---

## Executive Summary

1. **The user FE is a 1-file fork.** `@openai/chatkit-react`'s `useChatKit({ api: { url, domainKey, uploadStrategy: { type: "two_phase" } } })` is the entire AI surface. The customer-support sample's `ChatKitPanel.tsx` (verbatim from upstream HEAD) is the canonical mounting pattern; Phase 7 keeps it intact, drops the `customer_profile/update` widget effect (we don't have a customer-context panel in v1), and swaps `IMAGE_ATTACHMENT_ACCEPT` to also include PDF (Phase 4 D-08 allowlist). The pre-chat name screen is a **separate `<App>`-level conditional render** before `<ChatKitPanel>` mounts — exactly as STACK.md sketched, with a single change from the sketch (D-21 supersedes the `sessionStorage` cache: ALWAYS show the screen).

2. **TailAdmin ships ApexCharts, not Recharts — and the project's locked decision (D-22) is Recharts.** This is a real divergence. The planner has two options: (a) install Recharts alongside (no conflict — they don't share runtime), keep TailAdmin's ApexCharts deps so other parts of the template don't break; OR (b) strip TailAdmin's ApexCharts and chart components entirely, install only Recharts. **Recommendation: option (a)** — keep TailAdmin's ApexCharts in the lockfile (it's a transitive concern, doesn't affect bundle size of pages we don't ship), and use Recharts 3.8.1 for the four Phase 7 charts. This costs ~120KB of unused JS in the lockfile but eliminates a TailAdmin upstream-merge conflict surface for forks. **The five Recharts charts (volume Line, latency dual-Line, tool-usage horizontal Bar, duration vertical Bar, KPI sparkline minicharts) are all Recharts 3 — no library mixing inside any single component.**

3. **The Pitfall #15 mitigation is a single hook.** `useConversationStream(conversationId, queryClient)` opens a `WebSocket(url, [\`Bearer.${jwt}\`])`, on every received frame calls `queryClient.setQueryData(['conversation', id], merger(frame))`, and on disconnect schedules a backoff reconnect. The hook returns NO state (D-11: silent reconnect, no UI badge). Frame `seq` is per-connection (Phase 6 D-36); on reconnect the FE relies on the snapshot frame replacing the cache entirely (D-35), so duplicate-event suppression is not needed (the snapshot is the new truth, and any in-flight events that were also in the snapshot get overwritten by their snapshot equivalents). **The merge function ignores `seq` for ordering** because turns and tool_calls already carry `started_at` timestamps — `seq` is only used for client-side debug logging.

4. **D-24 KPI sparkline data sourcing requires a backend extension.** Verified against `services/backend/app/api/admin/schemas.py` lines 336-365 — `StatsKpis.total_conversations` is a single `KpiMetric{current, previous, delta_pct}`, not bucketed. Volume is bucketed but only counts conversations, not messages. **Recommendation: pursue CONTEXT.md option (a)** — extend `/stats/overview` with a `kpi_sparklines: {total_conversations: VolumeBucket[], p50_turn_latency_ms: VolumeBucket[], …}` field. This is one additive plan in the admin-FE wave, BEFORE the Dashboard plan, and can land as a small backend amendment WITHOUT a Phase 6 retro because Phase 6's contract was a single endpoint that didn't ship the sparklines (it shipped what it had). The exact backend change: `StatsRepo.overview()` adds 6 `kpi_sparklines` queries (3 are derivable from existing volume series — `total_conversations` is the volume.buckets count itself; the other 3 need new SQL).

5. **The four agent name strings are already in the codebase.** Verified by `grep -n 'name="'` in `services/backend/app/agents/`: `TriageAgent` (triage.py:25), `OrderLookupAgent` (subagents/order_lookup.py:29), `CatalogAgent` (subagents/catalog.py:21), `ReturnsAgent` (subagents/returns.py:27). The admin FE's D-14 agent-name pill renders these strings verbatim. The `agent_name` filter in CONV-02 also uses these strings (no display-name translation layer needed in v1; commercial forks add one).

**Primary recommendation:** Plan the user FE wave as 5 small plans (deps + scaffold; pre-chat screen + binding; ChatKit panel mount + cookie; attachment + theme polish; smoke + Vitest). Plan the admin FE wave as 11 small plans (deps + scaffold; routing + auth shell; Login; sparkline backend extension; Dashboard; Conversations List; Conversation Detail snapshot card layout; useConversationStream hook + Live mode + jump-to-latest; Agents List + Edit + CodeMirror; dark mode + a11y polish; final smoke + Vitest). Total 16 plans — at the upper end of D-02's 12-16 ballpark.

---

<user_constraints>
## User Constraints (from CONTEXT.md)

> Verbatim copy of all locked decisions, discretion areas, and deferred ideas. The planner MUST honor these. Researcher choices below are confined to D-26..D-43 + 07-UI-SPEC.md, never override D-01..D-25.

### Locked Decisions

**Phase split & parallelism:**
- **D-01:** Build sequence — user FE first (feature-complete UFE-01..07), THEN admin FE. Hard checkpoint between the two.
- **D-02:** Plan granularity — many small focused plans (~12-16 total).
- **D-03:** Test posture — Vitest + RTL bundled per plan.
- **D-04:** User FE feature-complete before admin FE starts.

**Brand identity & theme:**
- **D-05:** TailAdmin defaults (slate + sky-blue) for admin; ChatKit sample defaults for user FE.
- **D-06:** Light + dark with toggle, default light. Persist to `localStorage`.
- **D-07:** Generic lucide-react icon + 'AgentKit' wordmark (icon = `Bot` per UI-SPEC).
- **D-08:** User FE and admin FE are visually independent. NO shared styling files, NO shared design tokens, NO shared component library.

**Conversation Detail — Live mode + metadata UX:**
- **D-09:** Per-AI-turn metadata expansion — right-side details pane swaps content. Click AI message → right info card swaps from "Conversation overview" to "Turn details". No accordion. No modal.
- **D-10:** Live mode default — ON for active conversations, OFF and DISABLED for ended.
- **D-11:** Reconnect / connection-state UX — auto-reconnect with backoff, silent (no visible badge). Console log only on permanent disconnect.
- **D-12:** Tool-call rendering — collapsible card per tool call. Header always visible (tool name + duration + success/error badge). Click → expand args + result JSON.
- **D-13:** User FE shows NO handoff indicator and NO agent metadata. Pure messaging like the OpenAI demo. **THIS SUPERSEDES REQUIREMENTS.md UFE-05** — planner schedules a Wave-N spec amendment.
- **D-14:** Admin FE shows agent name as a pill above each AI message. No explicit divider line between turns where handoffs occur — pill change alone communicates it.
- **D-15:** Auto-scroll & jump-to-latest — floating pill at bottom-centre.

**Agent edit form ergonomics:**
- **D-16:** Edit page at `/agents/:key` — dedicated full-page route. NOT modal, drawer, or inline-row-expand.
- **D-17:** Prompt editor — CodeMirror 6 with markdown highlighting. NOT plain textarea, NOT Monaco.
- **D-18:** Model selector — custom styled dropdown matching TailAdmin's design system. NOT searchable combobox, NOT native `<select>`.
- **D-19:** Save flow — explicit Save button + dirty-state guard + navigation-away confirm 'Discard changes?'. NOT instant autosave, NOT confirm-on-save dialog.

**Pre-chat name screen:**
- **D-20:** Layout — centered card on a soft background.
- **D-21:** Trim + 1-50 chars; ALWAYS show the screen (no `sessionStorage` cache). Each page reload starts a NEW conversation row.

**Dashboard:**
- **D-22:** Chart-type-per-metric — Volume LineChart; Latency dual LineChart (p50 solid + p95 dashed); Tool usage horizontal BarChart with success/error stacked; Duration vertical BarChart histogram.
- **D-23:** Time-range + granularity — single dropdown of preset combos. URL-encoded selection.
- **D-24:** KPI tiles WITH mini-sparklines embedded. **Backend reconciliation flagged — researcher recommends option (a) extend `/stats/overview`.**
- **D-25:** Delta colour semantics — context-aware per metric. Green ↑ for volume; red ↑ for latency; neutral grey for ambiguous; "—" for null delta.

### Claude's Discretion (D-26..D-43, all delegated)

D-26 routing (React Router 7 BrowserRouter); D-27 TanStack Query setup; D-28 useConversationStream hook shape; D-29 Conversations List columns; D-30 filter chip + URL state; D-31 Conversation Detail left-card chat rendering; D-32 right-card initial state; D-33 Login screen shape; D-34 layout shell; D-35 loading + empty + error states; D-36 form lib (react-hook-form + zod); D-37 build + dev workflow; D-38 .env additions; D-39 TailAdmin license posture (free MIT only); D-40 user FE base (customer-support sample); D-41 mobile pass per page; D-42 test posture per plan; D-43 logout behaviour.

### Deferred Ideas (OUT OF SCOPE — researcher MUST NOT propose)

- 'Live'/'Reconnecting'/'Disconnected' badge during WS reconnect (D-11 explicitly declined; repeated for emphasis).
- User FE handoff indicator or any agent metadata (D-13 supersedes UFE-05).
- Inline divider line between turns where handoffs occur in admin FE (D-14).
- Modal/drawer/inline-row-expand for agent edit (D-16).
- Plain textarea or Monaco for prompt editor (D-17).
- Searchable combobox or native `<select>` for model selector (D-18).
- Instant debounced autosave for agent edit (D-19).
- Sparkline-less KPI tiles (D-24); 3-hero-3-secondary KPI tier hierarchy (D-24).
- Naive 'up = always green' delta colour (D-25); always-grey delta arrows (D-25).
- Shared design system / monorepo packages between FEs (D-08).
- Parallel `/api/admin/stats/sparklines` endpoint (D-24 reconciliation option (c) explicitly rejected).
- 'Use a different name' link on pre-chat (D-21 always-show declines this).
- Hero illustration on pre-chat (D-20).
- Bottom-right FAB for jump-to-latest (D-15); 'X new messages' counter banner (D-15).
- Modal overlay or inline accordion for turn metadata (D-09).
- Resume-existing-cookie backend endpoint (D-21 v2 grey area).
- Phase 8 items: Playwright E2E (TEST-04); MSW/cassette formalisation (TEST-05); 50+ seeded conversations (POL-01..02); Grafana dashboard (TOOL-01..05); FE Dockerfile polish + hot-reload override (DEPL-01..04); ChatKit `onError` polish (POL-04); demo walkthrough (POL-05); cross-FE shared design system (NEVER).

</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| **UFE-01** | User FE forked from `openai/openai-chatkit-advanced-samples/examples/customer-support` | §1 ChatKit React Fork — verified upstream HEAD package.json + verbatim ChatKitPanel.tsx |
| **UFE-02** | Pre-chat name input screen — name bound to backend conversation | §1 + Phase 4 contract `POST /api/chatkit/session {user_name}` (already shipped, lines 04-08-PLAN done) |
| **UFE-03** | Chat panel mounts with ChatKit defaults (streaming, retry, regenerate, attachments, copy, timestamps) | §1 — `<ChatKit control={chatkit.control} />` all six come from the panel; FE ships ZERO logic for them |
| **UFE-04** | Token rotation — chat session survives expiry | §1 — sliding-1h cookie auto-reissues on every `/api/chatkit*` request (Phase 4 D-04); FE handles via `credentials: 'include'`; 401 → re-prompt name |
| **UFE-05** | ~~Inline handoff indicator~~ | **SUPERSEDED by D-13** — user FE renders no agent metadata. Wave-N doc-only plan amends spec. |
| **UFE-06** | Image + document uploads native via ChatKit | §1 — `composer.attachments.enabled: true` + Phase 4 D-08 allowlist (PNG/JPEG/WEBP/PDF, 25MB cap) |
| **UFE-07** | Polished theme (accent + light/dark) consistent with overall demo | §1 + 07-UI-SPEC §"Color" — ChatKit panel `theme` prop following sample's pattern; user FE follows ChatKit sample's own dark-mode handling |
| **AFE-01** | Admin FE built from TailAdmin free MIT React 19 + Tailwind v4 + TS template | §2 TailAdmin Scaffold — verified upstream HEAD package.json + AppLayout/SidebarContext patterns |
| **AFE-02** | Login screen → backend → JWT in `localStorage` → redirect to Dashboard | §9 Admin Auth Flow — react-hook-form + zod + Phase 3 `POST /api/admin/auth/login` |
| **AFE-03** | Sidebar with Dashboard / Conversations / Agents links | §2 + §7 — TailAdmin AppLayout/AppSidebar/AppHeader; React Router 7 nested routes |
| **AFE-04** | Responsive across `sm`/`md`/`lg`; mobile sidebar collapses to hamburger | §7 + Pitfall #23; TailAdmin's SidebarContext handles `<768px` collapse natively |
| **AFE-05** | Dashboard-like + lively (accent + hover transitions + skeleton loaders + dark mode) | 07-UI-SPEC + TailAdmin's stock skeleton loaders |
| **AFE-06** | Logout clears JWT + returns to Login | §9 + Phase 3 `POST /api/admin/auth/logout` (best-effort) |
| **DASH-01** | KPI tiles for v1 metrics | §5 Recharts; §1 backend stats response shape (verified from schemas.py) |
| **DASH-02** | Volume chart with selectable range/granularity | §5 + §6 — Recharts `<LineChart>` + URL-encoded range/granularity |
| **DASH-03** | Latency p50/p95 chart | §5 — Recharts dual-`<Line>` |
| **DASH-04** | Tool-usage breakdown chart | §5 — Recharts horizontal `<BarChart>` stacked |
| **DASH-05** | Conversation duration distribution | §5 — Recharts vertical `<BarChart>` histogram |
| **DASH-06** | Empty/loading/error states per chart + KPI | §5 + 07-UI-SPEC empty-state + error-state copy |
| **CONV-01** | Conversations list table — pagination + standard columns | §6 + Phase 6 D-29 paginated response shape |
| **CONV-02** | Filters at top — date range, status, agent, has-tool-calls, user-name search | §6 — Phase 6 D-27 verbatim |
| **CONV-03** | Active filters as removable chips with URL-encoded state | §6 — `useSearchParams` pattern |
| **CONV-04** | Click row → conversation detail | §4 + React Router 7 `<Link to>` |
| **CONV-05** | Two-card layout (chat history left, conversation info right) | §4 + 07-UI-SPEC `<ChatHistoryCard>`+ `<ConversationInfoCard>` |
| **CONV-06** | Messages chat-styled (user left/right, AI left/right per D-31; timestamps) | §4 — Phase 6 D-40 detail response shape |
| **CONV-07** | Per-AI-message metadata expansion (tool calls + timings + tokens) | §4 — D-09 right-pane swap; Phase 6 D-40 turns + tool_calls embedded |
| **CONV-08** | Right card conversation info | §4 — `<ConversationInfoCard>` from `ConversationSummary` schema |
| **CONV-09** | "Live" toggle subscribes to WS endpoint | §3 + §4 — `useConversationStream` hook; Phase 6 D-46 subprotocol auth |
| **CONV-10** | Auto-scroll-when-at-bottom + jump-to-latest button | §4 — IntersectionObserver pattern; D-15 floating pill |
| **AGNT-01** | Agents list table — name/role/model/last-edited | §10 — TanStack Table v8; Phase 6 `GET /api/admin/agents` |
| **AGNT-02** | Click agent row → edit form | §10 + D-16 `/agents/:key` route |
| **AGNT-03** | Edit form: model dropdown (loaded from backend) + prompt editor | §10 — D-17 CodeMirror 6 + D-18 styled select; Phase 6 `GET /api/admin/agents/models` |
| **AGNT-04** | Validates model against dynamic list before save; PATCH; returns to list | §10 + Phase 6 D-42 422 detail shape |
| **AGNT-05** | Edit takes effect on next user message — no restart | §10 — backend already implemented (Phase 5 D-05); FE only verifies at smoke |

</phase_requirements>

## Project Constraints (from CLAUDE.md)

- **No CI in v1** — Phase 7 ships local `make test-user-frontend` / `make test-admin-frontend` only.
- **`.env` is the only config source** — Phase 7 adds at most one new var (`FRONTEND_ORIGINS` may need 5174 added; no other Phase 7 env vars expected).
- **`org_id` is server-side only** — admin FE never sends or reads `org_id`.
- **Don't wrap ChatKit / Agents SDK primitives** — user FE uses `useChatKit` directly. No `IChatService` wrapper. No `BaseAgent`. (Honored — only ChatKitPanel.tsx talks to `useChatKit`.)
- **Backend Postgres is source of truth for conversations** — admin FE reads from REST endpoints; ChatKit JSONB is transport for the user FE only.
- **Tool input models with `extra='forbid'`** — backend concern; admin FE displays them via `ToolCallDetail` shape.
- **Models loaded dynamically from `/v1/models`** — admin agent edit form D-18 honors via `GET /api/admin/agents/models` (Pitfall #4).
- **Single-worker uvicorn pinned** — admin FE's WS reconnection design tolerates single-worker restarts (D-11 silent backoff).
- **REST default; WebSocket only for admin live conversation-detail stream** — Phase 7 honors. Conversations list refreshes via TanStack Query, NOT WS.
- **CRM lives in its own DB schema** — admin FE never reads CRM directly; reads only `/api/admin/*`.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Pre-chat name validation | Browser | Frontend Server (none — Vite static) | Trim + 1-50 char check happens client-side; backend re-validates by enforcing 1-100 char limit at session create (Phase 4 D-19). |
| Pre-chat session POST | Browser → API | API / Backend (`POST /api/chatkit/session`) | FE posts `{user_name}`; backend mints sliding-TTL cookie + creates Conversation row; FE just receives `{conversation_id}`. |
| Cookie sliding TTL | API / Backend (Phase 4 D-04) | Browser (just sends cookie) | Browser only forwards `credentials: 'include'`; reissue happens server-side. |
| ChatKit transport | Browser (`@openai/chatkit-react`) | API / Backend (`POST /api/chatkit`) | Sample SDK owns the streaming protocol; FE wires `url` + `domainKey` and renders `<ChatKit control={chatkit.control} />`. Zero custom transport code. |
| Attachment uploads | Browser → API | API / Backend (`POST /api/chatkit/attachments/{id}/upload`) + filetype.py validation | Two-phase strategy already in customer-support sample; backend validates MIME + size (Phase 4 D-06 + D-08). |
| Admin auth (login, JWT, logout) | Browser (form + localStorage) | API / Backend (Phase 3 D-09 D-10) | FE stores JWT in `localStorage`; sends `Authorization: Bearer` on every fetch. Logout is best-effort POST then immediate redirect. |
| Route guards | Browser (`<ProtectedRoute>`) | — (no server roundtrip per navigation) | JWT stateless per Phase 3 D-09; FE decodes `exp` claim locally to redirect proactively. |
| Conversations list (filter + paginate) | API / Backend (`GET /api/admin/conversations`) | Browser (TanStack Query cache) | Server applies all filters; FE renders TanStack Table + filter chips. |
| Conversations list refresh | Browser (TanStack Query polling/refetch) | API / Backend | NO WebSocket on list (WS-04 hard cap); FE refetches on filter change + manual refresh. |
| Conversation detail snapshot | API / Backend (`GET /api/admin/conversations/{id}`) | Browser (TanStack Query cache) | Same shape as WS snapshot frame's `data` field (Phase 6 D-37). |
| Conversation detail Live merge | Browser (`useConversationStream` hook) | API / Backend (WS frames) | FE writes `queryClient.setQueryData(['conversation', id], …)` per Pitfall #15. Sequence number from envelope (Phase 6 D-36) is for debug only — `started_at` orders events. |
| Auto-scroll + jump-to-latest | Browser (`IntersectionObserver` on bottom anchor) | — | Pure FE concern; D-15 pill visibility tied to anchor visibility. |
| Dashboard charts | API / Backend (`GET /api/admin/stats/overview`) | Browser (Recharts render) | Server aggregates everything (D-32 Postgres `percentile_cont`); FE just renders. |
| KPI sparklines | API / Backend (NEW — extend `/stats/overview`) | Browser (Recharts mini-LineChart) | Per D-24 reconciliation option (a); ~6 small queries added to `StatsRepo.overview()`. |
| Range/granularity controls | Browser (URL state) → API | API / Backend (`?range&granularity&from&to`) | URL-encoded selection; refresh + share preserves view. |
| Filter chips (Conversations List) | Browser (URL state) → API | API / Backend (Phase 6 D-27) | `useSearchParams` mirrors the URL; chip dismiss removes the param + refetches. |
| Agents list | API / Backend (`GET /api/admin/agents`) | Browser (TanStack Table) | 4 rows, no pagination (Phase 6 D-43). |
| Agent edit (CodeMirror prompt + dropdown) | Browser (forms) | API / Backend (`PATCH /api/admin/agents/{key}`) | Client-side validation against `available_models`; server re-validates and returns 422 with structured `detail = [{loc, msg, type}]` (Phase 6 D-42). |
| Models dropdown population | API / Backend (`GET /api/admin/agents/models`) | Browser (TanStack Query cache, `staleTime: Infinity`) | Phase 6 D-44; `app.state.available_models` is loaded at backend startup, effectively static for the session. |
| Dirty-state guard / nav-away confirm | Browser (`useBlocker`) | — | React Router 7 native; Phase 7 just wires it to form-dirty state. |
| Theme toggle (admin) | Browser (`<html class="dark">` toggle + localStorage) | — | TailAdmin's `@custom-variant dark (&:is(.dark *))` convention. |
| Theme toggle (user FE) | Browser (`useColorScheme` hook from sample) | — | Sample-driven; per-FE theme story per D-08. |

**Why this matters:** Every Phase 7 capability is split cleanly between Browser-tier rendering/state and API-tier data + auth. There is ZERO cross-FE shared work (D-08), and the backend is a pure consumer concern from the FE's perspective — every endpoint is already shipped except the proposed sparkline extension.

---

## Standard Stack

### User Frontend — Core (verified versions, registry-checked 2026-05-05)

| Library | Version (pinned) | Purpose | Source |
|---------|------------------|---------|--------|
| React | `^19.2.0` | UI runtime | [VERIFIED: services/user-frontend/package.json line 11; matches customer-support sample] |
| React DOM | `^19.2.0` | DOM renderer | [VERIFIED: package.json line 12] |
| Vite | `^7.1.9` | Dev server + bundler | [VERIFIED: package.json line 25] |
| `@vitejs/plugin-react-swc` | `^4.3.0` | React + SWC compile (faster than Babel) | [VERIFIED: package.json line 18] |
| TypeScript | `^5.6.3` | Type checking | [VERIFIED: package.json line 24] |
| Tailwind CSS | `^3.4.13` | Styling (sample-pinned major) | [VERIFIED: package.json line 23 + Pitfall #24 lock] |
| `@openai/chatkit-react` | `^1.5.0` | ChatKit React bindings | [VERIFIED: npm view @openai/chatkit-react version → 1.5.0; sample uses ^1.4.3, FE bumps to current] |
| `@openai/chatkit` | `^1.6.0` (transitive) | ChatKit core (peer of chatkit-react) | [VERIFIED: npm view @openai/chatkit version → 1.6.0] |
| `lucide-react` | `^0.544.0` | Icons (`Bot` brand mark per UI-SPEC) | [VERIFIED: customer-support sample + npm view lucide-react version → 1.14.0 — sample's pin is older but stable; we follow the sample for fidelity] |
| `clsx` | `^2.1.1` | Conditional classNames | [VERIFIED: sample + npm view clsx version → 2.1.1] |

**Recommended `lucide-react` pin:** `^0.544.0` (the sample's exact pin) for fork fidelity. Bumping to current (`1.14.0`) brings nothing material — same icons, same API. **Decision: stay on sample's pin.**

### User Frontend — Dev / Test

| Library | Version | Purpose | Source |
|---------|---------|---------|--------|
| Vitest | `^4.1.5` | FE test runner | [VERIFIED: npm view vitest version → 4.1.5; sample uses 3.2.4 but we bump to 4 for React 19 era + active maintenance] |
| `@testing-library/react` | `^16.3.2` | RTL | [VERIFIED: npm view → 16.3.2; React 19 supported] |
| `@testing-library/jest-dom` | `^6.9.1` | Custom matchers | [VERIFIED: npm view → 6.9.1] |
| `@testing-library/user-event` | `^14.6.1` | User interaction simulation | [VERIFIED: npm view → 14.6.1] |
| `jsdom` | `^29.1.1` | DOM simulation for Vitest | [VERIFIED: npm view → 29.1.1] |

### Admin Frontend — Core

| Library | Version | Purpose | Source |
|---------|---------|---------|--------|
| React | `^19.2.0` | UI runtime | [VERIFIED: services/admin-frontend/package.json line 11; matches TailAdmin upstream pin] |
| React DOM | `^19.2.0` | DOM renderer | [VERIFIED: package.json line 12] |
| Vite | `^7.1.9` | Bundler | [VERIFIED: package.json line 24; TailAdmin upstream uses 6.1.0 — we keep our 7.1.9 for parity with user FE] |
| `@vitejs/plugin-react-swc` | `^4.3.0` | React + SWC | [VERIFIED: package.json line 17] |
| TypeScript | `^5.6.3` | Type checking | [VERIFIED: package.json line 23; TailAdmin upstream uses ~5.7.2] |
| Tailwind CSS | `^4.2.0` | Styling (TailAdmin v4 lock) | [VERIFIED: package.json line 21 + UI-SPEC §"Design System"] |
| `@tailwindcss/postcss` | `^4.2.4` | v4 PostCSS plugin | [VERIFIED: npm view → 4.2.4; admin already at 4.2.0; bump to 4.2.4 patch in Phase 7] |
| `react-router` | `^7.14.2` | Routing (v7 unifies Remix) | [VERIFIED: npm view react-router version → 7.14.2; TailAdmin upstream uses 7.1.5; D-26 BrowserRouter declarative mode] |
| `@tanstack/react-query` | `^5.100.9` | Server-state cache + WS merge surface | [VERIFIED: npm view → 5.100.9; STACK.md pin matches] |
| `@tanstack/react-query-devtools` | `^5.100.9` | DevTools | [VERIFIED: matches react-query major] |
| `@tanstack/react-table` | `^8.21.3` | Headless tables | [VERIFIED: npm view → 8.21.3] |
| `recharts` | `^3.8.1` | Dashboard charts | [VERIFIED: npm view → 3.8.1; peerDependencies include `react ^19.0.0` (npm view recharts peerDependencies)] |
| `react-hook-form` | `^7.75.0` | Form state | [VERIFIED: npm view → 7.75.0] |
| `zod` | `^4.4.3` | Schema validation | [VERIFIED: npm view → 4.4.3] |
| `@hookform/resolvers` | `^5.2.2` | RHF + Zod glue | [VERIFIED: npm view → 5.2.2] |
| `@uiw/react-codemirror` | `^4.25.9` | CodeMirror 6 React wrapper | [VERIFIED: npm view → 4.25.9; transitively pulls @codemirror/state + @codemirror/view] |
| `@codemirror/lang-markdown` | `^6.5.0` | Markdown highlighting | [VERIFIED: npm view → 6.5.0] |
| `@codemirror/state` | `^6.6.0` | CM6 state | [VERIFIED: npm view → 6.6.0; peer of react-codemirror] |
| `@codemirror/view` | `^6.41.1` | CM6 view | [VERIFIED: npm view → 6.41.1] |
| `react-day-picker` | `^9.14.0` | Date-range picker | [VERIFIED: npm view → 9.14.0; peerDeps `react >= 16.8.0` (npm view react-day-picker peerDependencies); Tailwind-friendly headless API] |
| `date-fns` | `^4.1.0` | Date utilities (peer of react-day-picker) | [VERIFIED: npm view → 4.1.0] |
| `lucide-react` | `^0.544.0` | Icons (matches user FE per UI-SPEC) | [VERIFIED: same as user FE] |
| `clsx` | `^2.1.1` | Conditional classNames | [VERIFIED: same as user FE] |
| `tailwind-merge` | `^3.0.1` | Resolve conflicting Tailwind classes (TailAdmin upstream dep) | [VERIFIED: TailAdmin package.json line 8] |

### Admin Frontend — Dev / Test

| Library | Version | Purpose |
|---------|---------|---------|
| Vitest | `^4.1.5` | Test runner (mirrors user FE) |
| `@testing-library/react` | `^16.3.2` | RTL |
| `@testing-library/jest-dom` | `^6.9.1` | Matchers |
| `@testing-library/user-event` | `^14.6.1` | Interaction sim |
| `jsdom` | `^29.1.1` | DOM env |
| `msw` | `^2.14.3` (optional, plan-by-plan) | Network mocking — only when test needs to mock backend; Phase 8 owns formalisation |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| **Recharts** | TailAdmin's stock ApexCharts | TailAdmin ships ApexCharts and includes ApexCharts CSS overrides in `index.css`. Recharts is the project lock (D-22 + STACK.md). Cost of running both in lockfile: ~120KB of unused JS in the lockfile (we never `import` ApexCharts in our pages); chosen Recharts has the React-idiomatic JSX API + matches STACK.md. **Recommendation: Recharts. Keep TailAdmin's ApexCharts in lockfile (unused) to avoid upstream-merge conflict surface for forks.** |
| **TanStack Table v8** | TailAdmin's stock plain table elements | TailAdmin ships static `<table>` markup. CONV-01..03 require sort + filter + pagination; headless TanStack Table gives us full Tailwind styling control. Recommendation: TanStack Table v8 — STACK.md lock. |
| **react-day-picker v9** | `flatpickr` (TailAdmin upstream pin) | Flatpickr is jQuery-flavoured + non-headless + non-Tailwind-native. react-day-picker v9 is React-19-friendly, headless, Tailwind-stylable, ~30KB. Recommendation: react-day-picker. |
| **`useChatKit` hosted variant (`getClientSecret`)** | Self-hosted (`url + domainKey + uploadStrategy`) | Phase 4 D-19 LOCKED self-hosted. Hosted is for OpenAI-hosted ChatKit only; we own the backend. **Recommendation: self-hosted.** Pattern verbatim from customer-support sample's ChatKitPanel.tsx (researched 2026-05-05). |
| **Native `WebSocket` API** | `react-use-websocket` library | Native is what STACK.md locks; the library adds 5KB and the reconnect/lifecycle pattern we want is 30 lines anyway (§3 below). Recommendation: native + custom hook. |
| **`react-router` 7 declarative `BrowserRouter`** | `createBrowserRouter` data mode | TailAdmin upstream uses declarative; data mode adds loaders/actions we don't need; declarative `<Routes><Route>` composes cleanly with `<ProtectedRoute>` wrapper. Recommendation: declarative. |
| **CodeMirror 6 via `@uiw/react-codemirror`** | Direct CM6 (`@codemirror/state` + `@codemirror/view`) | Direct CM6 is ~60 lines of effect setup; `@uiw/react-codemirror` is a thin wrapper exposing `<CodeMirror value extensions onChange theme />` — drop-in for D-17. Recommendation: `@uiw/react-codemirror`. |
| **Vitest v4** | Vitest v3.2.4 (sample pin) | v4 is current, faster, better React 19 support; sample's pin is stale. Bump to v4. |

**Installation (user FE — to add to `services/user-frontend/package.json`):**

```jsonc
{
  "dependencies": {
    "@openai/chatkit-react": "^1.5.0",
    "clsx": "^2.1.1",
    "lucide-react": "^0.544.0"
    // react/react-dom already pinned by Phase 1
  },
  "devDependencies": {
    "vitest": "^4.1.5",
    "@testing-library/react": "^16.3.2",
    "@testing-library/jest-dom": "^6.9.1",
    "@testing-library/user-event": "^14.6.1",
    "jsdom": "^29.1.1"
  }
}
```

**Installation (admin FE — to add to `services/admin-frontend/package.json`):**

```jsonc
{
  "dependencies": {
    "react-router": "^7.14.2",
    "@tanstack/react-query": "^5.100.9",
    "@tanstack/react-table": "^8.21.3",
    "recharts": "^3.8.1",
    "react-hook-form": "^7.75.0",
    "zod": "^4.4.3",
    "@hookform/resolvers": "^5.2.2",
    "@uiw/react-codemirror": "^4.25.9",
    "@codemirror/lang-markdown": "^6.5.0",
    "@codemirror/state": "^6.6.0",
    "@codemirror/view": "^6.41.1",
    "react-day-picker": "^9.14.0",
    "date-fns": "^4.1.0",
    "lucide-react": "^0.544.0",
    "clsx": "^2.1.1",
    "tailwind-merge": "^3.0.1"
  },
  "devDependencies": {
    "@tanstack/react-query-devtools": "^5.100.9",
    "vitest": "^4.1.5",
    "@testing-library/react": "^16.3.2",
    "@testing-library/jest-dom": "^6.9.1",
    "@testing-library/user-event": "^14.6.1",
    "jsdom": "^29.1.1",
    "msw": "^2.14.3"
  }
}
```

**Version verification log (executed 2026-05-05):**

```bash
$ npm view @openai/chatkit-react version
1.5.0  (released 2026-02-17)

$ npm view @openai/chatkit version
1.6.0

$ npm view @tanstack/react-query version
5.100.9

$ npm view @tanstack/react-table version
8.21.3

$ npm view recharts version
3.8.1
$ npm view recharts peerDependencies
{ react: '^16.8.0 || ^17.0.0 || ^18.0.0 || ^19.0.0', ... }   # React 19 explicit

$ npm view react-router version
7.14.2

$ npm view react-day-picker version
9.14.0

$ npm view @uiw/react-codemirror version
4.25.9

$ npm view date-fns version
4.1.0

$ npm view vitest version
4.1.5

$ npm view @testing-library/react version
16.3.2
```

[VERIFIED: npm registry queried 2026-05-05]

---

## 1. ChatKit React Fork (User FE)

### What gets forked

Verified against the sample's `frontend/src/` structure (researched 2026-05-05): `App.tsx`, `main.tsx`, `index.css`, `vite-env.d.ts`, plus folders `components/`, `hooks/`, `lib/`, `types/`, `assets/`.

**Files to fork from the sample (verbatim, then trimmed):**

| Sample file | Phase 7 disposition |
|-------------|---------------------|
| `frontend/src/components/ChatKitPanel.tsx` | **VERBATIM keep** — minor edits only (drop `customer_profile/update` widget effect; drop `widgets.onAction` since we have no custom widgets; swap `IMAGE_ATTACHMENT_ACCEPT` to add PDF). |
| `frontend/src/components/ThemeToggle.tsx` | **VERBATIM keep** — light/dark toggle. |
| `frontend/src/hooks/useColorScheme.ts` | **VERBATIM keep** — theme persistence (D-06). |
| `frontend/src/lib/config.ts` | **REWRITE** — rename consts to `AGENTKIT_*`, drop `SUPPORT_GREETINGS` and `SUPPORT_STARTER_PROMPTS` (D-13: pure messaging, no starter prompts in v1 — researcher decision; the panel still gets a generic `greeting` prop), env var names become `VITE_BACKEND_URL` + `VITE_CHATKIT_DOMAIN_KEY` (already in `.env.example` lines 80-84). |
| `frontend/src/lib/uploads.ts` | **EDIT** — `MAX_UPLOAD_BYTES = 25 * 1024 * 1024` (Phase 4 D-08); `IMAGE_ATTACHMENT_ACCEPT` adds `application/pdf`. |
| `frontend/src/components/Home.tsx` | **REWRITE** — drop `<CustomerContextPanel>`; render only `<ChatKitPanel>` centered; keep theme toggle in a small header. |
| `frontend/src/components/CustomerContextPanel.tsx` | **DROP** — out of scope for v1. |
| `frontend/src/hooks/useCustomerContext.ts` | **DROP** — out of scope. |
| `frontend/src/types/support.ts` | **DROP**. |
| `frontend/src/App.tsx` | **REWRITE** — adds the pre-chat name screen wrapping `<Home>`. |

**File-level guidance (which Phase 7 component owns which responsibility):**

```
services/user-frontend/src/
├── App.tsx                       # Top-level router between <PreChatNameScreen> and <Home>
├── main.tsx                      # React entry — mounts <App>
├── index.css                     # Tailwind 3.4 + sample's body bg colors
├── vite-env.d.ts                 # ImportMeta type augmentation for VITE_*
├── components/
│   ├── PreChatNameScreen.tsx     # NEW (D-20/D-21) — centered card, name input, Continue button
│   ├── ChatKitPanel.tsx          # FORK from sample, trimmed
│   ├── ChatKitErrorFallback.tsx  # NEW (UI-SPEC) — onError fallback notice
│   ├── BrandMark.tsx             # NEW (D-07) — lucide:Bot + "AgentKit" wordmark
│   ├── ThemeToggle.tsx           # VERBATIM from sample (or simplified inline in Home)
│   └── Home.tsx                  # REWRITE from sample
├── hooks/
│   ├── useColorScheme.ts         # VERBATIM from sample
│   └── useChatSession.ts         # NEW — wraps POST /api/chatkit/session + 401 retry
├── lib/
│   ├── config.ts                 # REWRITE — AGENTKIT_* consts
│   └── uploads.ts                # EDIT from sample
└── types/                        # (empty for v1; types live next to the file that uses them)
```

### `useChatKit` hook — verified API surface

Verified from upstream `ChatKitPanel.tsx` (fetched 2026-05-05):

```typescript
// Self-hosted variant (we use this — Phase 4 D-19 LOCKED).
const chatkit = useChatKit({
  api: {
    url: AGENTKIT_CHATKIT_API_URL,        // "/api/chatkit" (proxied by Vite or direct via VITE_BACKEND_URL)
    domainKey: AGENTKIT_CHATKIT_DOMAIN_KEY, // "domain_pk_local_dev" in dev
    uploadStrategy: { type: "two_phase" },  // matches Phase 4 D-04 attachment endpoints
  },
  theme: {
    colorScheme: theme,                    // "light" | "dark"
    color: { grayscale: { hue: 220, tint: 6, shade: theme === "dark" ? -1 : -4 },
             accent: { primary: theme === "dark" ? "#f8fafc" : "#0f172a", level: 1 } },
    radius: "round",
  },
  startScreen: {
    greeting,                              // "Hi! How can I help with your order, catalog, or returns today?"
    prompts: [],                           // D-13 pure messaging — no starter prompts
  },
  composer: {
    placeholder: "Ask a question…",
    attachments: {
      enabled: true,
      maxSize: MAX_UPLOAD_BYTES,           // 25 * 1024 * 1024 (Phase 4 D-08)
      accept: { "image/*": [".png", ".jpg", ".jpeg", ".webp"], "application/pdf": [".pdf"] },
    },
    dictation: { enabled: false },         // researcher decision: out of scope; v2 (FUT-04 voice)
  },
  threadItemActions: { feedback: false },  // no feedback in v1; v2 (FUT-02 CSAT)
  onResponseEnd: () => { /* no-op in v1 — admin observes via WS */ },
  onThreadChange: ({ threadId }) => { /* could persist for resume; D-21 says new convo per reload */ },
  onError: ({ error }) => {
    console.error("ChatKit error", error);  // POL-04 polish in Phase 8
    // FE-side response: render <ChatKitErrorFallback /> (UI-SPEC) — Phase 7 lays markup
  },
  onReady: () => { /* sample sets a chatkitRef; we don't need it in v1 */ },
});

return <ChatKit control={chatkit.control} className="block h-full w-full" />;
```

**Key surface points (UFE-03):**
- `streaming` — owned by ChatKit panel internals; FE writes ZERO streaming code.
- `retry` — owned by panel (renders Retry on error events).
- `regenerate` — owned by panel (per-message regenerate button, on hover).
- `attachment previews` — owned by panel via `composer.attachments`.
- `copy` — owned by panel per-message.
- `timestamps` — owned by panel.

**FE responsibility for UFE-03 = ZERO custom code.** Panel does all six.

### Token rotation (UFE-04) — what survives

Phase 4 D-04 + D-19 LOCKED self-hosted ChatKit with NO `client_secret` and NO `getClientSecret`. The ChatKit panel does NOT need a token rotation handler in self-hosted mode — every `/api/chatkit*` request carries the HttpOnly sliding-1h cookie via `credentials: 'include'` (default for same-origin or via Vite proxy). Cookie reissue happens server-side (Phase 4 D-04) on every successful request.

**FE-side rotation handling:**
1. ChatKit's internal fetch sends `credentials: 'include'` (the panel does this; verified by sample's POST flow).
2. Backend's `get_user_session` dep reissues the cookie on every successful chat call.
3. After 1h idle, the cookie expires. Next chat call returns 401.
4. FE-side: a global `fetch` wrapper or a `chatkit.onError` handler catches 401 → clears local "name" state → returns to `<PreChatNameScreen>`.

**Recommended implementation:**
- The pre-chat screen's name state lives in `App.tsx` `useState<string | null>`; on 401 from any `/api/chatkit*` request, set it back to `null` and the user re-enters their name. The backend's `/api/chatkit/session` endpoint creates a NEW conversation row (Phase 4 D-19 always-create-new), which is consistent with D-21's "always-show-screen, fresh conversation per reload."
- Detection: ChatKit panel's `onError` handler inspects `error` and looks for status 401 (the panel surfaces HTTP errors via this callback).

### Code-shape examples

**`App.tsx`:**

```tsx
// services/user-frontend/src/App.tsx
import { useState, useCallback } from "react";
import Home from "./components/Home";
import PreChatNameScreen from "./components/PreChatNameScreen";
import { useColorScheme } from "./hooks/useColorScheme";
import { useChatSession } from "./hooks/useChatSession";

export default function App() {
  const { scheme, setScheme } = useColorScheme();
  const { name, beginSession, expireSession } = useChatSession();

  const handleNameSubmit = useCallback((submittedName: string) => {
    void beginSession(submittedName);  // POST /api/chatkit/session {user_name}
  }, [beginSession]);

  if (name === null) {
    return <PreChatNameScreen onSubmit={handleNameSubmit} scheme={scheme} />;
  }

  return (
    <Home
      scheme={scheme}
      onThemeChange={setScheme}
      onSessionExpired={expireSession}
    />
  );
}
```

**`hooks/useChatSession.ts`:**

```tsx
// services/user-frontend/src/hooks/useChatSession.ts
import { useState, useCallback } from "react";

export function useChatSession() {
  const [name, setName] = useState<string | null>(null);
  // D-21: ALWAYS show pre-chat. NO sessionStorage cache.

  const beginSession = useCallback(async (submittedName: string) => {
    const res = await fetch("/api/chatkit/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ user_name: submittedName }),
    });
    if (!res.ok) throw new Error(`Session POST ${res.status}`);
    const { conversation_id } = await res.json() as { conversation_id: string };
    // conversation_id available for telemetry; not surfaced to user (D-13)
    setName(submittedName);
  }, []);

  const expireSession = useCallback(() => {
    setName(null);                              // 401 path → re-prompt
  }, []);

  return { name, beginSession, expireSession };
}
```

**`components/PreChatNameScreen.tsx` (sketch — the planner authors the full styling):**

```tsx
import { useState } from "react";
import { Bot } from "lucide-react";
import type { ColorScheme } from "../hooks/useColorScheme";

type Props = { onSubmit: (name: string) => void; scheme: ColorScheme };

export default function PreChatNameScreen({ onSubmit, scheme }: Props) {
  const [name, setName] = useState("");
  const trimmed = name.trim();
  const isValid = trimmed.length >= 1 && trimmed.length <= 50;
  // D-21: trim + 1-50 chars; supports Unicode (no ASCII restriction)

  return (
    <main className="min-h-screen flex items-center justify-center bg-slate-100 dark:bg-slate-950 p-4">
      <div className="w-full max-w-md rounded-2xl bg-white dark:bg-slate-900 p-8 shadow-card">
        <div className="flex items-center gap-3 mb-6">
          <Bot className="w-8 h-8 text-sky-500" />
          <h1 className="text-3xl font-semibold text-slate-900 dark:text-slate-100">AgentKit</h1>
        </div>
        <h2 className="text-xl font-semibold mb-2">Hi! What should I call you?</h2>
        <p className="text-sm text-slate-600 dark:text-slate-400 mb-6">
          Pop in your name and we'll route you to the right helper.
        </p>
        <form
          onSubmit={(e) => { e.preventDefault(); if (isValid) onSubmit(trimmed); }}
          className="space-y-4"
        >
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={50}
            autoFocus
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-4 py-3 text-base focus:outline-none focus:ring-2 focus:ring-sky-500"
            placeholder="Your name"
            aria-label="Your name"
            aria-invalid={!isValid && name.length > 0}
          />
          {!isValid && name.length > 0 && (
            <p className="text-sm text-red-600">Name must be 1–50 characters.</p>
          )}
          <button
            type="submit"
            disabled={!isValid}
            className="w-full rounded-lg bg-sky-500 hover:bg-sky-600 disabled:bg-slate-300 dark:disabled:bg-slate-700 text-white font-semibold py-3 transition-colors"
          >
            Continue
          </button>
        </form>
      </div>
    </main>
  );
}
```

### Pitfalls / trade-offs

- **D-21 fresh-conversation-per-reload is intentional.** Each refresh = new `Conversation` row. For demo, this is a feature (each demo run is clean). Backend already enforces (Phase 4 D-19 always creates).
- **Cookie + iframe + cross-origin issues:** when admin FE (5174) and user FE (5173) both call backend (8000), CORS allowlist must include both. Phase 4 D-10 has 5173; researcher: **add 5174 in Phase 7 admin scaffold plan** by editing `.env.example` line 64. The user FE is unaffected by admin's CORS — they're separate origins.
- **`uploadStrategy: { type: "two_phase" }`** is required because Phase 4 ships `POST /attachments/{id}/upload` + `GET /attachments/{id}/content` (Phase 4 D-04). Direct upload is the alternative and is for hosted ChatKit only.
- **Don't re-render `useChatKit`'s options on every render.** Sample's pattern is not memoizing — works because options are referenced once on mount; subsequent re-renders don't re-create the panel. Verify in Vitest.

### File-level guidance summary

| Concern | File | Notes |
|---------|------|-------|
| Pre-chat validation | `components/PreChatNameScreen.tsx` | Trim, 1-50 char, Unicode-safe |
| Session creation | `hooks/useChatSession.ts` | Owns `POST /api/chatkit/session` + 401 → re-prompt |
| Panel mounting | `components/ChatKitPanel.tsx` | `useChatKit` self-hosted; `<ChatKit control={…} />` |
| Theme | `hooks/useColorScheme.ts` (sample) + ChatKit panel `theme` prop | Sample-driven, not coordinated with admin |
| Brand | `components/BrandMark.tsx` | `lucide:Bot` + "AgentKit" wordmark |
| Errors | `components/ChatKitErrorFallback.tsx` | Phase 7 markup; Phase 8 polishes copy |
| Tests | `__tests__/{PreChatNameScreen,ChatKitPanel,App}.test.tsx` | RTL + Vitest; mock fetch for session POST |

---

## 2. TailAdmin Scaffold (Admin FE)

### What ships in the free template (verified upstream HEAD 2026-05-05)

```
src/
├── App.tsx                         # BrowserRouter declarative + nested <Route>s
├── main.tsx                        # React entry
├── index.css                       # Tailwind v4 with @theme (Outfit + brand-500 etc.)
├── svg.d.ts
├── vite-env.d.ts
├── components/
│   ├── auth/                       # SignInForm, SignUpForm
│   ├── charts/                     # ApexCharts wrappers (we don't use — Recharts instead)
│   ├── common/                     # Breadcrumbs, GridShape, ScrollToTop, etc.
│   ├── ecommerce/                  # NOT NEEDED — drop entire folder
│   ├── form/                       # Input, Label, Select, Switch, etc. — KEEP
│   ├── header/                     # AppHeader content (Search, NotificationDropdown, UserDropdown)
│   ├── tables/                     # BasicTables (static markup) — DROP, replace with TanStack Table
│   ├── ui/                         # Alert, Badge, Button, Dropdown, Modal, etc. — KEEP
│   └── UserProfile/                # NOT NEEDED — drop
├── context/
│   ├── SidebarContext.tsx          # KEEP — manages mobile/desktop sidebar collapse
│   └── ThemeContext.tsx            # KEEP — dark mode (D-06)
├── hooks/
│   ├── useGoBack.ts                # KEEP — utility
│   └── useModal.ts                 # KEEP if we use modals (we don't in v1 per D-09/D-16)
├── icons/                          # SVG sprites — KEEP for sidebar icons; supplement with lucide
├── layout/
│   ├── AppLayout.tsx               # KEEP — sidebar + header + Outlet
│   ├── AppHeader.tsx               # KEEP, edit
│   ├── AppSidebar.tsx              # KEEP, edit (Dashboard / Conversations / Agents only)
│   ├── Backdrop.tsx                # KEEP — mobile sidebar overlay
│   └── SidebarWidget.tsx           # OPTIONAL — small CTA card in sidebar; drop for v1
└── pages/
    ├── AuthPages/                  # SignIn, SignUp — KEEP SignIn, drop SignUp
    ├── Dashboard/Home.tsx          # REWRITE — Phase 7 Dashboard
    ├── Charts/                     # DROP entirely (ApexCharts demos; Phase 7 has its own charts)
    ├── Calendar.tsx                # DROP
    ├── Tables/BasicTables.tsx      # DROP
    ├── Forms/FormElements.tsx      # DROP
    ├── UiElements/                 # DROP (demo pages)
    ├── UserProfiles.tsx            # DROP
    ├── OtherPage/NotFound.tsx      # KEEP — 404 page
    └── Blank.tsx                   # DROP
```

### Routing pattern (verified verbatim from upstream `App.tsx`)

TailAdmin uses **declarative** `BrowserRouter` from `"react-router"` (NOT `react-router-dom`; v7 unified them). Phase 7 D-26 inherits this:

```tsx
// services/admin-frontend/src/App.tsx (Phase 7 sketch)
import { BrowserRouter as Router, Routes, Route } from "react-router";
import AppLayout from "./layout/AppLayout";
import { ScrollToTop } from "./components/common/ScrollToTop";
import ProtectedRoute from "./components/auth/ProtectedRoute";  // NEW
import SignIn from "./pages/AuthPages/SignIn";
import Dashboard from "./pages/Dashboard/Home";
import ConversationsList from "./pages/Conversations/List";
import ConversationDetail from "./pages/Conversations/Detail";
import AgentsList from "./pages/Agents/List";
import AgentEdit from "./pages/Agents/Edit";
import NotFound from "./pages/OtherPage/NotFound";

export default function App() {
  return (
    <Router>
      <ScrollToTop />
      <Routes>
        {/* Public auth surface */}
        <Route path="/login" element={<SignIn />} />

        {/* Protected dashboard surface */}
        <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
          <Route index element={<Dashboard />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/conversations" element={<ConversationsList />} />
          <Route path="/conversations/:id" element={<ConversationDetail />} />
          <Route path="/agents" element={<AgentsList />} />
          <Route path="/agents/:key" element={<AgentEdit />} />
        </Route>

        <Route path="*" element={<NotFound />} />
      </Routes>
    </Router>
  );
}
```

### Layout shell (verified verbatim)

TailAdmin's `AppLayout.tsx` wraps sidebar + Outlet + backdrop. The sidebar is open on desktop (≥`xl`/`lg`) and collapses to a hamburger overlay on `<md` via `SidebarContext`. Phase 7 keeps this verbatim, just edits `AppSidebar.tsx` to render Dashboard / Conversations / Agents nav items only.

**File-level guidance:**

```
services/admin-frontend/src/
├── App.tsx                       # REWRITE per route table above
├── main.tsx                      # EDIT — wrap with QueryClientProvider + ThemeProvider
├── index.css                     # EDIT — add custom @theme tokens if needed; mostly stock
├── components/
│   ├── auth/
│   │   ├── SignInForm.tsx        # FORK from sample, replace fake submit with real POST /api/admin/auth/login
│   │   └── ProtectedRoute.tsx    # NEW — JWT check + redirect
│   ├── common/                   # KEEP stock TailAdmin
│   ├── form/                     # KEEP stock — Input, Label, Select used by Login + Agent Edit
│   ├── header/                   # KEEP, simplify (drop Notifications, drop search; keep ThemeToggle + UserDropdown for logout)
│   ├── ui/                       # KEEP — Button, Badge, Alert, Skeleton
│   ├── conversations/            # NEW
│   │   ├── ConversationsListPage.tsx
│   │   ├── FilterBar.tsx
│   │   ├── FilterChip.tsx
│   │   ├── DateRangePicker.tsx
│   │   ├── ConversationDetailPage.tsx
│   │   ├── ChatHistoryCard.tsx
│   │   ├── MessageBubble.tsx
│   │   ├── AgentNamePill.tsx
│   │   ├── JumpToLatestPill.tsx
│   │   ├── ConversationInfoCard.tsx
│   │   ├── TurnDetailCard.tsx
│   │   ├── ToolCallCard.tsx
│   │   └── LiveToggle.tsx
│   ├── dashboard/                # NEW
│   │   ├── DashboardPage.tsx
│   │   ├── KpiTile.tsx
│   │   ├── KpiSparkline.tsx
│   │   ├── RangeGranularityDropdown.tsx
│   │   ├── VolumeChart.tsx
│   │   ├── LatencyChart.tsx
│   │   ├── ToolUsageChart.tsx
│   │   └── DurationHistogram.tsx
│   ├── agents/                   # NEW
│   │   ├── AgentsListPage.tsx
│   │   ├── AgentEditPage.tsx
│   │   ├── ModelDropdown.tsx
│   │   ├── PromptEditor.tsx
│   │   └── ConfirmDialog.tsx
│   └── shared/
│       ├── EmptyState.tsx
│       ├── ErrorPanel.tsx
│       └── Skeleton{Row,Chart,Kpi}.tsx
├── context/                      # KEEP stock — SidebarContext + ThemeContext
├── hooks/
│   ├── useAuth.ts                # NEW — JWT in localStorage; decode exp; logout
│   ├── useConversationStream.ts  # NEW — WS hook (§3)
│   ├── useFiltersUrl.ts          # NEW — URL state for Conversations List filters
│   └── useDashboardRange.ts      # NEW — URL state for Dashboard range/granularity
├── lib/
│   ├── apiClient.ts              # NEW — fetch wrapper with Authorization header + 401 → /login
│   ├── queryClient.ts            # NEW — QueryClient with D-27 staleTime overrides
│   └── jwt.ts                    # NEW — decode payload (NO signature verification)
├── pages/
│   ├── AuthPages/SignIn.tsx      # FORK and edit
│   ├── Dashboard/Home.tsx        # → DashboardPage
│   ├── Conversations/List.tsx    # → ConversationsListPage
│   ├── Conversations/Detail.tsx  # → ConversationDetailPage
│   ├── Agents/List.tsx           # → AgentsListPage
│   ├── Agents/Edit.tsx           # → AgentEditPage
│   └── OtherPage/NotFound.tsx    # KEEP stock
└── layout/
    ├── AppLayout.tsx             # VERBATIM
    ├── AppHeader.tsx             # EDIT — minimize to Theme + UserDropdown
    ├── AppSidebar.tsx            # EDIT — Dashboard / Conversations / Agents only
    └── Backdrop.tsx              # VERBATIM
```

### Tailwind v4 + `@theme` infrastructure

Verified from upstream `index.css` (researched 2026-05-05): TailAdmin uses `@import "tailwindcss"` + `@theme` block defining Outfit font, brand-25 through brand-950, gray scale, semantic success/error/warning, custom breakpoints `2xsm: 375px` + `3xl: 2000px`, custom shadows (xs through xl + tooltip-shadow + slider-shadow), z-index aliases.

**Phase 7 keeps the @theme block verbatim** (D-05 + D-39 free MIT only). The current `services/admin-frontend/src/index.css` has an empty `@theme {}` placeholder — Phase 7's first admin plan lifts the entire upstream `@theme` block + custom utilities.

### Tests required

| Component | Test | Layer |
|-----------|------|-------|
| `<App>` | Routes render correctly | smoke |
| `<ProtectedRoute>` | unauth → /login redirect; valid → renders children | behaviour |
| `<AppLayout>` + `<AppSidebar>` | Sidebar collapses below `md` | smoke + responsive snapshot |
| `<DarkModeToggle>` | Toggle adds/removes `dark` class on `<html>`; persists localStorage | behaviour |

---

## 3. TanStack Query + WebSocket Merge Pattern (Pitfall #15)

This is the load-bearing section per the ROADMAP research flag. The pattern below has 5 strict invariants that the planner MUST encode in tests.

### Invariants (cannot be violated)

1. **Single source of truth — TanStack Query cache.** WS handler ONLY writes via `queryClient.setQueryData(['conversation', id], merger)`. NEVER `useState`. NEVER a parallel store.
2. **WebSocket instance lives in `useRef`.** Not state. Strict-mode safe via `useEffect` cleanup.
3. **Snapshot frame replaces cache.** On every connect (D-35: snapshot-on-every-connect), the snapshot is the new truth — `setQueryData` overwrites entirely. No "merge old + snapshot."
4. **Live event frames use deep-merge.** A `turn_completed` event updates an existing turn (matched by `turn.id`); a new turn is appended. Tool calls match by `tool_call.id` within the parent turn. NO stale dedup needed because the snapshot frame just resyncs the whole thing.
5. **Reconnect on disconnect — silent (D-11).** Backoff schedule: 1s, 2s, 4s, 8s, 16s; cap at 30s; max attempts: unbounded but log to console once per attempt. The hook returns NO state to the UI.

### Hook signature

```tsx
// services/admin-frontend/src/hooks/useConversationStream.ts
import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { ConversationDetailResponse } from "../types/api";

type WsFrame =
  | { seq: number; server_ts: string; type: "snapshot"; data: ConversationDetailResponse }
  | { seq: number; server_ts: string; type: "turn_started" | "turn_completed"; data: TurnEvent }
  | { seq: number; server_ts: string; type: "tool_call_started" | "tool_call_completed"; data: ToolCallEvent }
  | { seq: number; server_ts: string; type: "handoff"; data: HandoffEvent }
  | { seq: number; server_ts: string; type: "ping"; data: Record<string, never> };

export function useConversationStream(
  conversationId: string,
  enabled: boolean,            // D-10: false when ended (toggle disabled)
): void {
  const queryClient = useQueryClient();
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttemptRef = useRef(0);
  const reconnectTimerRef = useRef<number | null>(null);

  useEffect(() => {
    if (!enabled) return;

    let cancelled = false;

    const connect = () => {
      if (cancelled) return;
      const jwt = localStorage.getItem("jwt");
      if (!jwt) return;

      // Phase 6 D-46 subprotocol auth — `Bearer.<jwt>`
      const url = `${import.meta.env.VITE_BACKEND_URL.replace(/^http/, "ws")}/api/admin/ws/conversations/${conversationId}`;
      const ws = new WebSocket(url, [`Bearer.${jwt}`]);
      wsRef.current = ws;

      ws.onopen = () => {
        reconnectAttemptRef.current = 0;
      };

      ws.onmessage = (ev) => {
        const frame: WsFrame = JSON.parse(ev.data);
        if (frame.type === "ping") return;
        if (frame.type === "snapshot") {
          queryClient.setQueryData<ConversationDetailResponse>(
            ["conversation", conversationId],
            frame.data,
          );
          return;
        }
        // Live event — merge into existing cache
        queryClient.setQueryData<ConversationDetailResponse>(
          ["conversation", conversationId],
          (old) => {
            if (!old) return old;  // snapshot hasn't arrived yet — wait
            return mergeFrame(old, frame);
          },
        );
      };

      ws.onclose = () => {
        if (cancelled) return;
        wsRef.current = null;
        scheduleReconnect();
      };

      ws.onerror = (e) => {
        console.error("[ws] error", e);
        // onclose fires after onerror — let scheduleReconnect handle it
      };
    };

    const scheduleReconnect = () => {
      if (cancelled) return;
      const attempt = reconnectAttemptRef.current;
      const delayMs = Math.min(30_000, 1_000 * 2 ** attempt);  // 1s, 2s, 4s, …, cap 30s
      console.log(`[ws] reconnect attempt ${attempt + 1} in ${delayMs}ms`);
      reconnectTimerRef.current = window.setTimeout(() => {
        reconnectAttemptRef.current += 1;
        connect();
      }, delayMs);
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimerRef.current !== null) {
        window.clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
    };
  }, [conversationId, enabled, queryClient]);
}

// merge function lives in same file or a sibling
function mergeFrame(
  cached: ConversationDetailResponse,
  frame: WsFrame & { type: Exclude<WsFrame["type"], "snapshot" | "ping"> },
): ConversationDetailResponse {
  // Pure function — fully testable.
  switch (frame.type) {
    case "turn_started": {
      const exists = cached.turns.some((t) => t.id === frame.data.turn_id);
      if (exists) return cached;  // de-dup if snapshot already had it
      return {
        ...cached,
        turns: [
          ...cached.turns,
          { id: frame.data.turn_id, /* …rest from event… */ tool_calls: [] },
        ],
      };
    }
    case "turn_completed": {
      return {
        ...cached,
        turns: cached.turns.map((t) =>
          t.id === frame.data.turn_id
            ? { ...t, completed_at: frame.data.completed_at, /* …timings + tokens… */ }
            : t,
        ),
      };
    }
    case "tool_call_started": {
      return {
        ...cached,
        turns: cached.turns.map((t) =>
          t.id === frame.data.turn_id
            ? { ...t, tool_calls: [...t.tool_calls, /* new tool_call from event */] }
            : t,
        ),
      };
    }
    case "tool_call_completed": {
      return {
        ...cached,
        turns: cached.turns.map((t) =>
          t.id === frame.data.turn_id
            ? {
                ...t,
                tool_calls: t.tool_calls.map((tc) =>
                  tc.id === frame.data.tool_call_id
                    ? { ...tc, completed_at: frame.data.completed_at, result: frame.data.result, error: frame.data.error }
                    : tc,
                ),
              }
            : t,
        ),
      };
    }
    case "handoff": {
      // No cache shape change for handoff in v1 — admin sees it via the next turn's agent_name pill (D-14).
      // Could persist a list of handoff events in the cache for a future timeline view.
      return cached;
    }
  }
}
```

### Why `seq` is debug-only (researcher decision)

Phase 6 D-36 ships `seq` per-frame. The merge function above does not use it for ordering because:

- Turns + tool_calls already carry `started_at` / `completed_at` timestamps from the backend.
- On reconnect, the snapshot frame replaces the cache entirely (D-35); any "missed" events between disconnect and snapshot are subsumed.
- `seq` resets on reconnect (D-36), so cross-connection ordering is meaningless.

**The snapshot-replace pattern is correct because:** the snapshot arrives FIRST (Phase 6 server pattern: subscribe → accept → snapshot → pump). Live events that were published BEFORE subscribe are gone — that's the documented v1 behavior (D-35 explicitly: no replay). The cache after a reconnect is the snapshot, plus any events that arrive AFTER the snapshot.

### Configuration of `QueryClient` (D-27)

```tsx
// services/admin-frontend/src/lib/queryClient.ts
import { QueryClient } from "@tanstack/react-query";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,                  // List/aggregate queries (Conversations list, Stats overview)
      gcTime: 5 * 60_000,
      retry: 2,
      refetchOnWindowFocus: false,
    },
  },
});

// Per-query overrides:
// - ['conversation', id]:        staleTime: 0  (WS handler owns cache; we want refetch on mount)
// - ['agents', 'models']:        staleTime: Infinity  (static for the session)
// - ['stats', 'overview', range]: staleTime: 30_000
```

### Trade-offs

- **Zero badges in UI = silent failures look like "data is just stale."** D-11 accepted this. If permanent disconnect, console.log only.
- **Snapshot replace on every reconnect is bandwidth-heavy** for large conversations (N turns × M tool_calls × tokens). At v1 demo scale (<100 turns), payload < 50KB — fine. Phase 8 may add `?since=<seq>` if scale demands it (deferred, NOT in scope).
- **`mergeFrame` is a pure function — fully unit-testable.** Tests live next to the hook in `__tests__/useConversationStream.test.ts`. Mock WebSocket via a class with `.send()` + manual `dispatchEvent`.

### Tests required

| Behavior | Test |
|----------|------|
| Snapshot frame replaces cache | Mock WS emits snapshot → assert `queryClient.getQueryData(['conversation', id])` matches frame data |
| `turn_started` appends new turn | Setup cache with N turns, emit event, assert N+1 turns |
| `turn_completed` updates existing turn | Setup cache with turn id X, emit completed event, assert turn X has completed_at |
| `tool_call_started` appends to parent turn's tool_calls | Setup cache with turn X, emit event with turn_id=X, assert turn X has tool_calls.length+1 |
| `tool_call_completed` updates tool_call by id | Same shape as turn_completed |
| `ping` is no-op | Emit ping, assert cache unchanged |
| Disconnect schedules reconnect with backoff | Close WS, advance fake timers 1s, assert new WebSocket constructor called |
| `enabled: false` does not open connection | Render with enabled=false, assert no WS constructor call |
| Cleanup closes connection | Unmount component, assert ws.close() called |

---

## 4. Conversations Detail "Live" UX

### Auto-scroll-when-at-bottom + jump-to-latest pattern (CONV-10 / D-15)

**Approach: IntersectionObserver on a bottom anchor element.**

```tsx
// inside ChatHistoryCard.tsx
import { useEffect, useRef, useState } from "react";

function ChatHistoryCard({ turns, items }: Props) {
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const bottomAnchorRef = useRef<HTMLDivElement>(null);
  const [isAtBottom, setIsAtBottom] = useState(true);

  // Observe bottom anchor — true when within 100px of the bottom
  useEffect(() => {
    const anchor = bottomAnchorRef.current;
    if (!anchor) return;
    const observer = new IntersectionObserver(
      ([entry]) => setIsAtBottom(entry.isIntersecting),
      { root: scrollContainerRef.current, threshold: 0, rootMargin: "100px" },
    );
    observer.observe(anchor);
    return () => observer.disconnect();
  }, []);

  // Auto-scroll on new turn ONLY if user is at bottom
  const turnCountRef = useRef(turns.length);
  useEffect(() => {
    if (turns.length > turnCountRef.current && isAtBottom && bottomAnchorRef.current) {
      bottomAnchorRef.current.scrollIntoView({ behavior: "smooth" });
    }
    turnCountRef.current = turns.length;
  }, [turns.length, isAtBottom]);

  const jumpToLatest = () => {
    bottomAnchorRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="relative flex-1 overflow-hidden">
      <div ref={scrollContainerRef} className="h-full overflow-y-auto px-4 py-6">
        {/* render messages */}
        {turns.map((t) => <MessageBubble key={t.id} turn={t} />)}
        <div ref={bottomAnchorRef} className="h-1" />
      </div>
      {!isAtBottom && (
        <JumpToLatestPill onClick={jumpToLatest} />
      )}
    </div>
  );
}
```

### Live toggle states (D-10)

```tsx
function LiveToggle({ status, value, onChange }: {
  status: "active" | "ended";
  value: boolean;
  onChange: (next: boolean) => void;
}) {
  const disabled = status === "ended";
  return (
    <button
      role="switch"
      aria-checked={value}
      disabled={disabled}
      title={disabled ? "Conversation ended — no live updates" : undefined}
      onClick={() => onChange(!value)}
      className={...}
    >
      <span>Live</span>
      <span className={value ? "bg-success-500" : "bg-gray-300"} />
    </button>
  );
}
```

The `<ConversationDetailPage>` then wires:

```tsx
const { data: conversation } = useQuery({ queryKey: ["conversation", id], queryFn: ... });
const [live, setLive] = useState<boolean>(() => conversation?.conversation.status === "active");
useConversationStream(id, live);   // hook is no-op when live=false
```

### Right-pane swap (D-09)

```tsx
type RightPaneView = { type: "overview" } | { type: "turn"; turnId: string };

function ConversationDetailPage() {
  const [rightPane, setRightPane] = useState<RightPaneView>({ type: "overview" });

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[1fr_400px] gap-6 h-full">
      <ChatHistoryCard
        turns={turns}
        onAiTurnClick={(turnId) => setRightPane({ type: "turn", turnId })}
      />
      {rightPane.type === "overview" ? (
        <ConversationInfoCard conversation={conversation} />
      ) : (
        <TurnDetailCard
          turn={turns.find((t) => t.id === rightPane.turnId)!}
          onBack={() => setRightPane({ type: "overview" })}
        />
      )}
    </div>
  );
}
```

### Tool-call rendering (D-12)

```tsx
function ToolCallCard({ toolCall }: { toolCall: ToolCallDetail }) {
  const [expanded, setExpanded] = useState(false);
  const hasError = toolCall.error !== null;
  return (
    <div className={clsx("rounded-lg border", hasError ? "border-error-500" : "border-gray-200")}>
      <button
        onClick={() => setExpanded((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-3"
      >
        <span className="font-medium">{toolCall.tool_name}</span>
        <span className="text-xs text-gray-500 tabular-nums">
          {toolCall.duration_ms}ms
        </span>
        <Badge variant={hasError ? "error" : "success"}>
          {hasError ? "Error" : "Success"}
        </Badge>
      </button>
      {expanded && (
        <div className="border-t px-4 py-3 space-y-3">
          <div>
            <div className="text-xs font-semibold text-gray-500 mb-1">Args</div>
            <pre className="text-xs font-mono bg-gray-50 dark:bg-gray-900 p-2 rounded overflow-auto">
              {JSON.stringify(toolCall.args, null, 2)}
            </pre>
          </div>
          <div>
            <div className="text-xs font-semibold text-gray-500 mb-1">Result</div>
            <pre className="...">{JSON.stringify(toolCall.result, null, 2)}</pre>
          </div>
          {hasError && (
            <div>
              <div className="text-xs font-semibold text-error-500 mb-1">Error</div>
              <pre className="text-xs text-error-500">{toolCall.error}</pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
```

JSON syntax highlighting (UI-SPEC mentions): for v1 keep it as `<pre>` with `font-mono`; if a "fancy" view is desired, use a small CodeMirror 6 viewer (extensions: `[javascript()]` for JSON-as-JS) — but **researcher recommends plain `<pre>` for v1** to keep bundle small; Phase 8 polish can add highlighting if visually flat.

### Tests required

| Behavior | Test |
|----------|------|
| Right pane starts in overview | Render with conversation, assert `<ConversationInfoCard>` |
| Click AI message → right pane swaps to turn detail | Click bubble, assert `<TurnDetailCard>` rendered with correct turn id |
| Back arrow returns to overview | Click back, assert overview |
| `<ToolCallCard>` collapsed by default | Assert no JSON visible |
| Click expands; click again collapses | Toggle, assert visibility |
| Error tool call has red border | Render with error, assert `border-error-500` class |
| `<JumpToLatestPill>` hidden when at bottom | Initial render, assert pill absent |
| `<JumpToLatestPill>` visible when scrolled up | Mock scroll, assert pill present |
| Click pill scrolls to bottom | Click, assert scroll target |
| `<LiveToggle>` disabled for ended conversation | Render with status=ended, assert disabled + tooltip |
| `<LiveToggle>` clicking enables/disables WS hook | Click toggle, assert hook's `enabled` arg flips |

---

## 5. Recharts Dashboards (DASH-01..06)

### Charts per D-22 (verbatim)

| Metric | Recharts shape | Series |
|--------|---------------|--------|
| Volume (DASH-02) | `<LineChart>` + `<Line>` | Single line, brand-500 stroke |
| Latency p50/p95 (DASH-03) | `<LineChart>` + 2× `<Line>` | p50 sky-500 solid stroke 2px; p95 violet-600 dashed stroke 1.5px |
| Tool usage (DASH-04) | `<BarChart layout="vertical">` + 2× `<Bar stackId>` | success-500 + error-500 stacked |
| Duration histogram (DASH-05) | `<BarChart>` + `<Bar>` | brand-500 |
| KPI sparklines (DASH-01 + D-24) | `<LineChart>` (no axes, no grid) + `<Line>` | Color follows D-25 semantic (green/red/grey) |

### Verified data shape (from `services/backend/app/api/admin/schemas.py`)

```typescript
type StatsOverviewResponse = {
  range: { from: string; to: string; granularity: "hour" | "day" };
  kpis: {
    total_conversations: KpiMetric;
    total_messages: KpiMetric;
    avg_messages_per_conversation: KpiMetric;
    avg_duration_ms: KpiMetric;
    p50_turn_latency_ms: KpiMetric;
    p95_turn_latency_ms: KpiMetric;
  };
  volume: { buckets: Array<{ t: string; count: number }> };
  latency: {
    turn: { p50_ms: number | null; p95_ms: number | null; by_agent: LatencyByAgent[] };
    tool_call: { p50_ms: number | null; p95_ms: number | null; by_tool: LatencyByTool[] };
  };
  tool_usage: { by_tool: Array<{ tool: string; count: number; error_count: number }> };
  durations: { avg_ms: number | null; p50_ms: number | null; p95_ms: number | null };
  comparison_period: { from: string; to: string };
};
type KpiMetric = { current: number | null; previous: number | null; delta_pct: number | null };
```

### D-24 Sparkline reconciliation — RECOMMENDATION (option a)

The current `volume.buckets` has only `total_conversations`-like data. The other 5 KPIs have NO bucketed series in `/stats/overview`. **Researcher recommends extending the response with a `kpi_sparklines` field**:

```typescript
// PROPOSED additive shape (NEW in Phase 7, plan-X-1):
kpi_sparklines: {
  total_conversations: Array<{ t: string; v: number }>;
  total_messages:      Array<{ t: string; v: number }>;
  avg_messages_per_conversation: Array<{ t: string; v: number }>;
  avg_duration_ms:     Array<{ t: string; v: number }>;
  p50_turn_latency_ms: Array<{ t: string; v: number }>;
  p95_turn_latency_ms: Array<{ t: string; v: number }>;
}
```

**Backend implementation cost (rough):** +6 SQL queries in `StatsRepo.overview()`. Three are derivable (`total_conversations` = volume buckets; `total_messages` = `COUNT(turns)` GROUP BY date_trunc; `avg_messages_per_conversation` = `AVG(turns_per_conv)` GROUP BY date_trunc). Three need percentile_cont per-bucket (`avg_duration_ms`, `p50_turn_latency_ms`, `p95_turn_latency_ms`). **Estimate: 1 small Phase 7 backend plan (~6 tasks: 6 schema additions + 6 repo methods + 1 handler edit + tests).**

The plan lands BEFORE the Dashboard plan in the admin-FE wave, so the Dashboard plan can consume the field directly.

**Why option (a) over (b) scope-down:** D-24 was a user-locked decision ("KPI tiles WITH mini-sparklines"), not "where derivable, otherwise omit." Scoping down would render 5/6 tiles without sparklines — visually inconsistent.

**Why option (a) over (c) parallel endpoint:** D-31 explicitly chose single endpoint; D-24 reconciliation option (c) is explicitly rejected.

### Empty/loading/error states (DASH-06 / D-35)

```tsx
function VolumeChart({ data, isLoading, error, onRetry }: Props) {
  if (isLoading) return <SkeletonChart />;
  if (error) return <ErrorPanel onRetry={onRetry} message="Couldn't load this chart." />;
  if (data.buckets.length === 0) return <EmptyState message="No data in this range." />;
  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={data.buckets} margin={{ top: 16, right: 16, bottom: 8, left: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="var(--color-gray-200)" />
        <XAxis dataKey="t" tickFormatter={(t) => formatTick(t, granularity)} />
        <YAxis allowDecimals={false} />
        <Tooltip />
        <Line type="monotone" dataKey="count" stroke="#465FFF" strokeWidth={2} dot={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}
```

### Recharts 3 + React 19 caveat

Recharts 3.0 had reported `ResponsiveContainer` issues with React 19 RC. `recharts@3.8.1` (current as of 2026-05-05) explicitly lists `react ^19.0.0` in peer dependencies — verified by `npm view recharts peerDependencies`. **Researcher recommendation: use 3.8.1; if `<ResponsiveContainer>` issues surface in implementation, fall back to fixed-height divs with explicit width measurement via `useResizeObserver`. The 2026-04-tested `<ResponsiveContainer>` works in current Recharts 3.x.**

### Range/granularity dropdown (D-23) — single combined preset

```tsx
const RANGE_PRESETS = [
  { label: "Last 24h — hourly",  range: "24h",  granularity: "hour" },
  { label: "Last 7d — daily",    range: "7d",   granularity: "day"  },
  { label: "Last 30d — daily",   range: "30d",  granularity: "day"  },
  { label: "Custom range…",      range: "custom", granularity: null },
];

function RangeGranularityDropdown({ onChange }: Props) {
  const [searchParams, setSearchParams] = useSearchParams();
  // URL state: ?range=24h&granularity=hour OR ?range=custom&from=...&to=...&granularity=hour
  const value = `${searchParams.get("range") ?? "24h"}|${searchParams.get("granularity") ?? "hour"}`;
  // ...
}
```

**Backend mapping:** Phase 6's `/stats/overview` already accepts `?range=24h|7d|30d|custom&granularity=hour|day&from&to`. Direct passthrough.

### Tests required

| Component | Test |
|-----------|------|
| `<KpiTile>` | Delta colour green for total_conversations ↑; red for p50_turn_latency_ms ↑; grey for avg_duration_ms; "—" for null delta |
| `<KpiSparkline>` | Renders Line; uses semantic colour from D-25 |
| `<RangeGranularityDropdown>` | Preset selection updates URL; custom opens popover |
| `<VolumeChart>` | Loading state shows skeleton; error shows panel + retry; empty shows empty state |
| `<LatencyChart>` | Two Lines render; p50 solid, p95 dashed |
| `<ToolUsageChart>` | Horizontal bars stack success + error |
| `<DurationHistogram>` | Bars render across buckets |
| `<DashboardPage>` | Range change refetches; per-panel error/loading/empty states |

---

## 6. Filter Chips + URL-Encoded State

### Pattern: `useSearchParams` from React Router 7

```tsx
// services/admin-frontend/src/hooks/useFiltersUrl.ts
import { useSearchParams } from "react-router";
import { useDeferredValue } from "react";

type Filters = {
  from: string | null;            // ISO YYYY-MM-DD
  to: string | null;
  status: "active" | "ended" | null;
  agent: string | null;            // "TriageAgent" etc.
  has_tool_calls: boolean | null;
  user_name: string | null;
  page: number;
  page_size: number;
};

export function useFiltersUrl(): {
  filters: Filters;
  setFilter: <K extends keyof Filters>(key: K, value: Filters[K]) => void;
  clearFilter: (key: keyof Filters) => void;
} {
  const [params, setParams] = useSearchParams();

  const filters: Filters = {
    from: params.get("from"),
    to: params.get("to"),
    status: (params.get("status") as Filters["status"]) ?? null,
    agent: params.get("agent"),
    has_tool_calls: params.get("has_tool_calls") === "true" ? true
                  : params.get("has_tool_calls") === "false" ? false
                  : null,
    user_name: params.get("user_name"),
    page: Number(params.get("page") ?? 1),
    page_size: Number(params.get("page_size") ?? 50),
  };

  const setFilter = <K extends keyof Filters>(key: K, value: Filters[K]) => {
    const next = new URLSearchParams(params);
    if (value === null || value === "" || value === undefined) {
      next.delete(key);
    } else {
      next.set(key, String(value));
    }
    next.set("page", "1");  // any filter change resets pagination
    setParams(next);
  };

  const clearFilter = (key: keyof Filters) => setFilter(key, null);

  return { filters, setFilter, clearFilter };
}
```

### Debounced user-name search (D-30)

```tsx
function FilterBar() {
  const { filters, setFilter } = useFiltersUrl();
  const [localUserName, setLocalUserName] = useState(filters.user_name ?? "");

  // debounce 300ms before pushing to URL
  useEffect(() => {
    const t = setTimeout(() => {
      if (localUserName !== filters.user_name) {
        setFilter("user_name", localUserName || null);
      }
    }, 300);
    return () => clearTimeout(t);
  }, [localUserName]);
  // ...
}
```

### Chip rendering

```tsx
function FilterChips() {
  const { filters, clearFilter } = useFiltersUrl();
  const chips: Array<{ key: keyof Filters; label: string }> = [];
  if (filters.from && filters.to) chips.push({ key: "from", label: `${filters.from} → ${filters.to}` });
  if (filters.status) chips.push({ key: "status", label: `Status: ${filters.status}` });
  if (filters.agent) chips.push({ key: "agent", label: `Agent: ${filters.agent}` });
  // ... etc
  return (
    <div className="flex flex-wrap gap-2">
      {chips.map(({ key, label }) => (
        <FilterChip key={key} label={label} onDismiss={() => clearFilter(key)} />
      ))}
    </div>
  );
}
```

### Tests required

| Behavior | Test |
|----------|------|
| Filter set updates URL | Set filter, assert `window.location.search` |
| Chip dismiss removes URL param | Click X, assert param removed |
| User-name search debounces 300ms | Type, advance timers 200ms, assert no URL update; advance another 200ms, assert URL update |
| Page resets to 1 on filter change | Set page=3, change filter, assert page=1 |

---

## 7. Responsive Design Pass (Pitfall #23 / D-41)

| Page | `<sm` | `sm`–`md` | `md`–`lg` | `lg`+ |
|------|-------|-----------|-----------|-------|
| Pre-chat name screen | single col, `max-w-md` card, `p-6` | `p-8` | `p-8` | `p-8` |
| Login | single col, centered | `max-w-md` card | same | same |
| Dashboard KPI strip | 1 col | 2 cols | 2 cols | 4 cols |
| Dashboard charts | 1 col | 1 col | 2 cols | 2 cols |
| Conversations List | stacked cards | stacked cards | table | table |
| Conversation Detail | stacked vertically (chat first, info below) | stacked | stacked | side-by-side `1fr 400px` |
| Agents List | stacked cards | stacked | table | table |
| Agent Edit | single col, CodeMirror full-width | same | same | same |

### Mobile-first Tailwind rules (Pitfall #23)

- ✅ `flex flex-col md:flex-row` (mobile default = column; md+ = row)
- ❌ `md:flex-row` after presumed-row default (hover-state stuck on mobile)
- Hover-only states wrapped in `@media (hover: hover)` — Tailwind's `hover:` pseudo doesn't do this by default. Recommended utility:
  ```css
  /* in index.css */
  @media (hover: hover) {
    .hover-when-hoverable\:bg-gray-50:hover { @apply bg-gray-50; }
  }
  ```
  Or use Tailwind's `[@media(hover:hover)]:hover:bg-gray-50` arbitrary-variant syntax (verbose; recommended only for the relative-time tooltip case).
- Touch targets ≥ 44px via `min-w-11 min-h-11` (per UI-SPEC).
- Tables → cards below `md`: TanStack Table renders different markup based on viewport. Pattern:
  ```tsx
  function ConversationsTable() {
    const isDesktop = useMediaQuery("(min-width: 768px)");
    return isDesktop ? <DesktopTable {...props} /> : <MobileCardList {...props} />;
  }
  ```

### Sidebar mobile collapse

TailAdmin's `SidebarContext` already handles this — `isMobileOpen` state + `<Backdrop />` overlay below 768px. Phase 7 just consumes; no new logic.

### Tests required

| Test | Layer |
|------|-------|
| Conversations list renders as table at `md+` | RTL + viewport mock |
| Conversations list renders as cards below `md` | RTL + viewport mock |
| Sidebar collapses to hamburger below `md` | RTL + viewport mock |
| Conversation Detail stacks vertically below `lg` | RTL + viewport mock |

---

## 8. Vite + React 19 Setup

### Dev proxy strategy

User FE runs on 5173, admin FE on 5174, backend on 8000 (Phase 1 D-04 scaffolds). Two cross-origin patterns:

**Option A — Vite proxy (recommended for dev):**

```ts
// services/user-frontend/vite.config.ts
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://backend:8000",   // in-Docker
        changeOrigin: false,             // keep Origin header so backend's CORS allowlist matches
        ws: true,                         // proxy WS too
      },
    },
  },
});
```

With proxy, FE fetches `/api/chatkit/session` and the proxy forwards. Cookie scoping just works (same-origin from browser's view).

**Option B — VITE_BACKEND_URL direct + CORS:**

The current `.env.example` ships `VITE_BACKEND_URL=http://localhost:8000`. Backend has `FRONTEND_ORIGINS=http://localhost:5173` already. The user FE fetches `${import.meta.env.VITE_BACKEND_URL}/api/chatkit/session` with `credentials: 'include'`. CORS flow handles it (Phase 4 D-10).

**Researcher recommendation: Option B (direct VITE_BACKEND_URL).** Rationale:
- Production nginx config (Phase 1) already serves the FE static + proxies `/api` to backend; the dev pattern matches production semantics.
- Vite proxy adds local complexity (ws: true config, Docker-network vs host issues).
- CORS is already configured.

**.env.example edits needed in admin-FE scaffold plan:**
```
FRONTEND_ORIGINS=http://localhost:5173,http://localhost:5174
                                       ^^^^^^^^^^^^^^^^^^^^^ NEW
```
This is 1 line edit; scheduled in the admin-FE scaffold plan.

### React 19 considerations

- **Strict Mode double-invocation:** every `useEffect` MUST have a cleanup that closes resources (WebSocket, IntersectionObserver, intervals). The Pitfall #15 hook pattern handles this via `cancelled` flag + `wsRef.current?.close()` cleanup.
- **`use()` hook (new in 19):** out of scope for v1 — TanStack Query covers all data fetching.
- **`useActionState` / form Actions:** out of scope — `react-hook-form` handles forms.
- **Compiler:** out of scope — Phase 7 doesn't enable React Compiler. Phase 8 may.

### `vite-env.d.ts` augmentation

```ts
// services/user-frontend/src/vite-env.d.ts (and admin-frontend)
/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_BACKEND_URL: string;
  readonly VITE_CHATKIT_DOMAIN_KEY: string;  // user FE only
}
interface ImportMeta {
  readonly env: ImportMetaEnv;
}
```

### Vitest config (both FEs)

```ts
// vitest.config.ts (or merged into vite.config.ts)
export default defineConfig({
  plugins: [react()],
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
  },
});
```

```ts
// src/test/setup.ts
import "@testing-library/jest-dom/vitest";
import { afterEach } from "vitest";
import { cleanup } from "@testing-library/react";
afterEach(() => { cleanup(); });
```

---

## 9. Admin Auth Flow

### Login flow (AFE-02 / D-33)

```tsx
// services/admin-frontend/src/components/auth/SignInForm.tsx
const schema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Password required"),
});
type FormData = z.infer<typeof schema>;

function SignInForm() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const redirect = searchParams.get("redirect") ?? "/dashboard";

  const form = useForm<FormData>({ resolver: zodResolver(schema) });
  const [serverError, setServerError] = useState<string | null>(null);

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    const res = await fetch(`${import.meta.env.VITE_BACKEND_URL}/api/admin/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (res.status === 401) {
      setServerError("Wrong email or password.");
      return;
    }
    if (!res.ok) {
      setServerError("We couldn't reach the server. Try again.");
      return;
    }
    const { access_token } = await res.json() as { access_token: string };
    localStorage.setItem("jwt", access_token);
    navigate(redirect);
  };

  // ... render Inputs + error messages + submit button
}
```

### Token storage trade-off (locked: localStorage)

D-33 + STACK.md + AUTH-05 lock JWT in `localStorage`. Trade-offs documented (vs HttpOnly cookie):
- localStorage: vulnerable to XSS but easier (no CSRF). Project decision: scaffold + internal-tool threat model accepts XSS risk.
- HttpOnly cookie: harder XSS, but adds CSRF + complicates WS auth.

**Phase 7 honors the lock — no re-litigation.**

### Auth interceptor — fetch wrapper

```ts
// services/admin-frontend/src/lib/apiClient.ts
export async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  const jwt = localStorage.getItem("jwt");
  const res = await fetch(`${import.meta.env.VITE_BACKEND_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(jwt ? { Authorization: `Bearer ${jwt}` } : {}),
      ...init?.headers,
    },
  });
  if (res.status === 401) {
    localStorage.removeItem("jwt");
    // Soft redirect; downstream code can also handle 401 itself
    window.location.href = `/login?redirect=${encodeURIComponent(window.location.pathname)}`;
  }
  return res;
}
```

### `<ProtectedRoute>` (D-26)

```tsx
// services/admin-frontend/src/components/auth/ProtectedRoute.tsx
import { Navigate, useLocation } from "react-router";
import { decodeJwt } from "../../lib/jwt";

export default function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const location = useLocation();
  const jwt = localStorage.getItem("jwt");
  if (!jwt) {
    return <Navigate to={`/login?redirect=${encodeURIComponent(location.pathname)}`} replace />;
  }
  // Defense-in-depth: check exp claim locally to redirect proactively
  const payload = decodeJwt(jwt);
  if (payload && payload.exp && payload.exp * 1000 < Date.now()) {
    localStorage.removeItem("jwt");
    return <Navigate to={`/login?redirect=${encodeURIComponent(location.pathname)}`} replace />;
  }
  return <>{children}</>;
}
```

### `decodeJwt` helper (no signature verification)

```ts
// services/admin-frontend/src/lib/jwt.ts
export function decodeJwt(token: string): { sub?: string; exp?: number; iat?: number } | null {
  try {
    const [, payloadB64] = token.split(".");
    const json = atob(payloadB64.replace(/-/g, "+").replace(/_/g, "/"));
    return JSON.parse(json);
  } catch { return null; }
}
```

### Logout (D-43)

```tsx
const logout = async () => {
  const jwt = localStorage.getItem("jwt");
  // Best-effort POST; don't await before clearing
  fetch(`${import.meta.env.VITE_BACKEND_URL}/api/admin/auth/logout`, {
    method: "POST",
    headers: { Authorization: `Bearer ${jwt}` },
  }).catch(() => { /* ignore */ });
  localStorage.removeItem("jwt");
  window.location.href = "/login";
};
```

### Tests required

| Behavior | Test |
|----------|------|
| Login form rejects empty email/password | RTL + zod validation |
| Login 401 shows inline error | Mock fetch 401, assert error text |
| Login network error shows retry message | Mock fetch reject, assert error |
| Login success stores JWT in localStorage | Mock fetch 200, assert localStorage |
| Login success navigates to redirect param | Render with `?redirect=/foo`, login, assert navigate("/foo") |
| ProtectedRoute redirects unauth → /login?redirect=path | Render without JWT, assert Navigate |
| ProtectedRoute redirects expired JWT | Mock JWT with exp in past, assert Navigate |
| ProtectedRoute renders children with valid JWT | Render with valid JWT, assert children |
| Logout clears localStorage + redirects to /login | Click logout, assert localStorage empty + redirect |
| `apiFetch` adds Bearer header when JWT present | Mock fetch, call apiFetch, assert headers |
| `apiFetch` 401 redirects to /login | Mock 401, assert window.location |

---

## 10. Dynamic Model Dropdown (Pitfall #4)

### Hook + dropdown (D-18 / AGNT-03..04)

```tsx
// services/admin-frontend/src/hooks/useAvailableModels.ts
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "../lib/apiClient";

export function useAvailableModels() {
  return useQuery({
    queryKey: ["agents", "models"],
    queryFn: async () => {
      const res = await apiFetch("/api/admin/agents/models");
      if (!res.ok) throw new Error("Failed to load models");
      return (await res.json()) as { available_models: string[] };
    },
    staleTime: Infinity,        // D-27 — backend-static for the session
    gcTime: Infinity,
  });
}
```

```tsx
// components/agents/ModelDropdown.tsx (TailAdmin-styled select)
function ModelDropdown({ value, onChange, error }: Props) {
  const { data, isLoading, isError } = useAvailableModels();
  if (isLoading) return <Skeleton />;
  if (isError || !data) return <ErrorPanel onRetry={...} />;
  return (
    <div>
      <label>Model</label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={clsx("...TailAdmin select classes...", error && "border-error-500")}
      >
        {data.available_models.map((m) => (
          <option key={m} value={m}>{m}</option>
        ))}
      </select>
      {error && <p className="text-sm text-error-500 mt-1">{error}</p>}
    </div>
  );
}
```

**Note on D-18 "custom styled dropdown matching TailAdmin's design system":** TailAdmin's free template `components/form/` ships a styled `<select>` (verified — `Select.tsx` is in upstream); reuse it. NOT a headlessui Combobox.

### Save flow (D-19)

```tsx
// pages/Agents/Edit.tsx
const formSchema = z.object({
  model: z.string(),
  instructions: z.string().min(1),
});

function AgentEdit() {
  const { key } = useParams<{ key: string }>();
  const { data: agent } = useQuery({ queryKey: ["agents", key], queryFn: () => apiFetch(`/api/admin/agents/${key}`).then(r => r.json()) });
  const { data: models } = useAvailableModels();
  const queryClient = useQueryClient();

  const form = useForm<FormData>({
    resolver: zodResolver(formSchema),
    defaultValues: agent ? { model: agent.model, instructions: agent.instructions } : undefined,
  });
  const isDirty = form.formState.isDirty;

  // Block navigation when dirty (D-19)
  const blocker = useBlocker(isDirty);
  // blocker.state === 'blocked' → render confirm dialog with blocker.proceed() / blocker.reset()

  const mutation = useMutation({
    mutationFn: async (data: FormData) => {
      const res = await apiFetch(`/api/admin/agents/${key}`, {
        method: "PATCH",
        body: JSON.stringify(data),
      });
      if (res.status === 422) {
        const detail = await res.json();
        // Phase 6 D-42 detail = [{loc, msg, type}]
        const modelErr = detail.detail.find((d: { loc: string[] }) => d.loc.includes("model"));
        if (modelErr) {
          form.setError("model", { type: "server", message: modelErr.msg });
        }
        throw new Error("Validation failed");
      }
      if (!res.ok) throw new Error("Save failed");
      return res.json();
    },
    onSuccess: (updated) => {
      queryClient.setQueryData(["agents", key], updated);
      queryClient.invalidateQueries({ queryKey: ["agents"] });
      form.reset(updated);  // clears isDirty
      // Toast: "TriageAgent updated — new instructions apply on the next user message."
      showToast({ variant: "success", message: `${updated.display_name} updated. New instructions apply on the next user message.` });
    },
  });

  return (
    <form onSubmit={form.handleSubmit((d) => mutation.mutate(d))} ...>
      <ModelDropdown
        value={form.watch("model")}
        onChange={(v) => form.setValue("model", v, { shouldDirty: true })}
        error={form.formState.errors.model?.message}
      />
      <PromptEditor
        value={form.watch("instructions")}
        onChange={(v) => form.setValue("instructions", v, { shouldDirty: true })}
      />
      <button
        type="submit"
        disabled={!isDirty || mutation.isPending}
        className="bg-brand-500 hover:bg-brand-600 disabled:bg-gray-200 ..."
      >
        {mutation.isPending ? "Saving…" : "Save changes"}
      </button>
      {blocker.state === "blocked" && (
        <ConfirmDialog
          title="Discard changes?"
          body={`Your edits to ${agent?.display_name} will be lost.`}
          confirmLabel="Discard changes"
          onConfirm={() => blocker.proceed?.()}
          onCancel={() => blocker.reset?.()}
        />
      )}
    </form>
  );
}
```

### CodeMirror prompt editor (D-17)

```tsx
// components/agents/PromptEditor.tsx
import CodeMirror from "@uiw/react-codemirror";
import { markdown } from "@codemirror/lang-markdown";
import { useEffect, useState } from "react";
import { EditorView } from "@codemirror/view";

const tabsToSpaces = EditorView.theme({
  "&": { fontSize: "14px", fontFamily: "ui-monospace, monospace" },
});

function PromptEditor({ value, onChange }: Props) {
  return (
    <CodeMirror
      value={value}
      height="320px"          // grows with content; cap via maxHeight
      extensions={[markdown(), tabsToSpaces]}
      basicSetup={{
        lineNumbers: true,
        highlightActiveLine: true,
        foldGutter: false,
        bracketMatching: true,
        autocompletion: false,
      }}
      onChange={(v) => onChange(v)}
      indentWithTab={false}    // insert spaces, not tabs
    />
  );
}
```

### Tests required

| Behavior | Test |
|----------|------|
| Model dropdown loads from `/api/admin/agents/models` | Mock fetch, assert options |
| Model dropdown renders all models | Assert option count |
| PromptEditor value updates form | Type, assert form state |
| Save button disabled when not dirty | Render, assert disabled |
| Save button enabled when dirty | Change input, assert enabled |
| Save shows "Saving…" during mutation | Trigger, assert loading text |
| Save success shows toast + form reset | Mock 200, assert toast + isDirty=false |
| Save 422 model error shows field error | Mock 422 with `loc: ["body", "model"]`, assert error text |
| useBlocker triggers on dirty navigation | Set dirty + navigate, assert blocker.state === "blocked" |
| Confirm dialog Discard proceeds nav | Click discard, assert blocker.proceed called |
| Confirm dialog Cancel resets blocker | Click cancel, assert blocker.reset called |

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| ChatKit panel | Custom chat UI from scratch | `@openai/chatkit-react` | Ships streaming, retry, regenerate, attachments, copy, timestamps for free; project lock |
| WebSocket reconnect | Custom retry library | Hand-rolled `useConversationStream` (30 lines) — but DON'T add extra abstractions | The 30-line hook IS the right level; pulling in `react-use-websocket` adds 5KB for nothing |
| Form state | useState per field | `react-hook-form` + `zod` | STACK.md lock; resolves dirty + validation cleanly |
| Date range picker | Custom date inputs | `react-day-picker` v9 | 30KB headless; Tailwind-friendly; v9 React 19 compatible |
| Code editor | Custom textarea with line numbers | `@uiw/react-codemirror` + `@codemirror/lang-markdown` | D-17 lock; ~150KB total; markdown highlight free |
| Charts | Custom SVG | Recharts 3 | D-22 lock; React-19-compatible (`peerDependencies` confirms) |
| Table sort/filter/paginate | Custom hooks | `@tanstack/react-table` v8 | STACK.md lock; headless = full styling control |
| Server-state cache | useState + useEffect for fetches | `@tanstack/react-query` v5 | Pitfall #15 mitigation depends on `setQueryData` |
| URL state encoding | window.history manipulation | `useSearchParams` from react-router 7 | Native; reactive |
| Tailwind class merging | Manual className concatenation | `clsx` + (TailAdmin's `tailwind-merge` for conflict resolution) | Idiomatic |
| Mobile sidebar collapse | Custom resize logic | TailAdmin's `SidebarContext` (verbatim) | Already in template; battle-tested |
| Dark mode toggle | Custom localStorage + class swap | TailAdmin's `ThemeContext` (verbatim) | Already in template |
| JSON pretty-print in tool-call card | `react-json-view` (2MB) | `<pre>` with `font-mono` | UI-SPEC says we can; saves bundle |
| Toast notifications | Custom portal | TailAdmin's `Alert` component (or `react-hot-toast` 1.7.0 if richer needed) | Phase 7 needs only one toast (Save success); reuse stock TailAdmin |

**Key insight:** Phase 7 has 14 forced choices (locked decisions D-01..D-25) plus 18 delegated areas (D-26..D-43). The "don't hand-roll" list above keeps every component at the right level of abstraction — every line of code we'd hand-roll is a line we'd commit-fork to a client engagement.

---

## Common Pitfalls

### Pitfall A: ChatKit `useChatKit` options dependency-array re-creates the panel

**What goes wrong:** Putting `theme` or `composer.attachments.maxSize` in a `useMemo` and passing to `useChatKit` works; passing the literal object on every render… also works (sample does this), but if any of the literal values references a non-stable callback (e.g., `onResponseEnd: () => doSomething(state)`), the panel re-mounts on every state change.
**Why it happens:** The sample uses callback refs (`chatkitRef.current = chatkit`) instead of dependencies.
**How to avoid:** Use the sample's `useRef` pattern. Don't over-memoize.
**Warning signs:** Chat panel scroll resets unexpectedly mid-conversation; messages disappear briefly.

### Pitfall B: WebSocket `Sec-WebSocket-Protocol` echo-back must match exactly

**What goes wrong:** Backend accepts subprotocol `Bearer.<jwt>` but echoes back only `Bearer` or `Bearer.<truncated>` — browsers reject with "Sent non-empty 'Sec-WebSocket-Protocol' header but no response was received."
**Why it happens:** RFC 6455 §4.2.2 requires exact echo.
**How to avoid:** Phase 6 D-46 backend handler returns `(admin, full_bearer_string)` and `accept(subprotocol=bearer)` echoes the EXACT string. Phase 7 FE just constructs `new WebSocket(url, [`Bearer.${jwt}`])`. **Verify in Vitest with a mock `WebSocket` that asserts the constructor's second arg.**

### Pitfall C: TanStack Query stale cache races WS handler

**What goes wrong:** TanStack Query refetches `['conversation', id]` while WS handler is also writing to it. Race produces "blip" of stale data.
**Why it happens:** Default `refetchOnWindowFocus`, `refetchOnMount` settings.
**How to avoid:** D-27 lock — `staleTime: 0` for `['conversation', id]` (we want refetch on remount, not background); turn off `refetchOnWindowFocus`. WS handler is the source of truth for live updates.
**Warning signs:** Recent admin-FE messages duplicate or vanish briefly when tab refocuses.

### Pitfall D: React Strict Mode double-mount opens 2 WebSockets in dev

**What goes wrong:** Without proper cleanup, dev mode shows 2 WS connections in DevTools Network panel; in prod the leak is 1 (no double-mount), so it looks "fine in prod" but is masked.
**How to avoid:** `useEffect` cleanup MUST close the WS. Pattern in §3 above uses `cancelled` flag + `wsRef.current?.close()`.
**Warning signs:** "Two WebSocket connections in the Network tab on a single admin page."

### Pitfall E: TailAdmin upstream merge conflicts when editing AppLayout

**What goes wrong:** Phase 7 customizes `AppHeader.tsx` (drops Notifications, drops Search). Future fork pulls TailAdmin upstream; merge conflict.
**How to avoid:** Document in `services/admin-frontend/README.md` what was edited from upstream + which version was forked. Add a `// FORK: …` comment at the top of every edited file.
**Warning signs:** Forks bring back Notifications/Search by accident.

### Pitfall F: D-21 always-show-screen vs cookie still set

**What goes wrong:** User submits name → cookie set → reload → pre-chat shown → user submits SAME name → backend creates a NEW conversation row (Phase 4 D-19 always creates). Old conversation still has its cookie's binding to the OLD row but FE has no way to address that.
**Why it happens:** D-21 + D-19 lock both behaviors.
**How to avoid:** Researcher confirms this is intentional (CONTEXT.md `<specifics>` D-21 paragraph). For demo, "fresh chat per page load" is a feature. The OLD conversation row exists in the admin list as an "Active" row that just stops accumulating turns — eventually closed by `_close_idle_conversations()` (Phase 5 hook).
**Warning signs:** Admin Conversations List has many "Active" conversations with one or two turns each — that's the demo behavior, not a bug.

### Pitfall G: CORS dev port mismatch

**What goes wrong:** `.env.example` line 64 has `FRONTEND_ORIGINS=http://localhost:5173` only; admin FE on 5174 hits backend → CORS blocks.
**How to avoid:** Add `http://localhost:5174` to the CSV in the admin-FE scaffold plan. Backend dev container restart picks it up.
**Warning signs:** Login button click → console "Access-Control-Allow-Origin missing".

### Pitfall H: Recharts ResponsiveContainer + flexbox parent renders 0×0

**What goes wrong:** Recharts `<ResponsiveContainer>` measures parent; if parent is `flex` with no explicit height, parent has 0 height, container has 0 height, chart doesn't render.
**How to avoid:** Wrap chart in fixed-height div: `<div className="h-[300px]"><ResponsiveContainer width="100%" height="100%">…</ResponsiveContainer></div>`.
**Warning signs:** Charts visible only on full reload; vanish after route navigation.

### Pitfall I: CodeMirror in dialog/portal loses focus styling

**What goes wrong:** CodeMirror inside a TailAdmin Modal/Dialog has weird tabIndex behavior.
**How to avoid:** Don't put CodeMirror in a modal. D-16 is a full-page route — modal-free.
**Warning signs:** Tab key skips the editor.

---

## Runtime State Inventory

> Phase 7 is greenfield FE work — no rename/refactor/migration. **Skipping this section per researcher template (no items to inventory).** New `localStorage` keys (`jwt`, `theme`) are introduced for the first time; nothing pre-existing to migrate.

---

## Code Examples

All concrete code examples are inline in §§1, 3, 4, 5, 6, 7, 8, 9, 10. Sourced from:

- ChatKitPanel.tsx — verbatim from `openai/openai-chatkit-advanced-samples/examples/customer-support/frontend/src/components/ChatKitPanel.tsx` (researched 2026-05-05)
- AppLayout.tsx — verbatim from `TailAdmin/free-react-tailwind-admin-dashboard/src/layout/AppLayout.tsx` (researched 2026-05-05)
- SidebarContext.tsx — verbatim from `TailAdmin/free-react-tailwind-admin-dashboard/src/context/SidebarContext.tsx` (researched 2026-05-05)
- TanStack Query + WebSocket — TkDodo's pattern adapted for our snapshot-replace requirement
- React Router 7 useBlocker — official docs https://reactrouter.com/how-to/navigation-blocking

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `react-router-dom` | `react-router` (single package) | RR v7 (2024) | Phase 7 imports from `react-router`, not `react-router-dom` |
| Tailwind v3 with `@tailwind base; …` | Tailwind v4 with `@import "tailwindcss";` + `@theme` | Tailwind v4 (2025) | Admin FE uses v4 (TailAdmin upstream); user FE stays v3 (sample upstream); Pitfall #24 codifies "no mixing" |
| `@tanstack/react-query` v4 | v5 | 2024 | Object-form `useQuery({ queryKey, queryFn })`, not positional args |
| Pydantic v1 | v2 | 2024 | Backend already on v2; FE imports nothing from backend types directly (hand-written TypeScript types) |
| `passlib` for password hashing | `argon2-cffi` directly | 2024 | Backend Phase 3 done; FE doesn't touch |
| `python-jose` for JWT | PyJWT | 2023 | Backend Phase 3 done; FE just stores opaque token |
| Hosted ChatKit `getClientSecret` rotation | Self-hosted cookie auth | Phase 4 D-19 LOCKED | FE has NO `getClientSecret` callback in Phase 7 (UFE-04 reconciled) |

**Deprecated/outdated:**
- `react-router-dom` package — merged into `react-router` v7. Don't `npm install react-router-dom`; use `react-router`.
- TailAdmin Pro components — Pitfall #25 + D-39 free MIT only.
- ChatKit `getClientSecret` for self-hosted — sample uses self-hosted variant with `domainKey` (verified 2026-05-05).
- `@playwright/test` for FE component tests — Phase 8 owns Playwright E2E (TEST-04); Phase 7 uses Vitest + RTL only.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `recharts@3.8.1` `<ResponsiveContainer>` works correctly in React 19.2 | §5 Recharts | Charts may render 0×0 in flex layouts. Mitigation: fixed-height wrapper div pattern (Pitfall H). Fall back to `useResizeObserver` if needed. |
| A2 | `useBlocker` API signature in react-router 7.14.2 matches the documented v7 shape (`{ state, proceed, reset }`) | §10 D-19 nav-away | If shape changes, swap to `unstable_usePrompt` or wrap with manual beforeunload. Verify at plan-write by writing a Vitest mock. |
| A3 | The OpenAI customer-support sample's ChatKitPanel.tsx HEAD on 2026-05-05 is what we forked from. | §1 fork | If sample changed in last 24h, minor diff. Mitigation: planner records the SHA at fork time. |
| A4 | `@uiw/react-codemirror@4.25.9` works with React 19 | §10 D-17 | Peer-deps say `react >= 17`; functional in 19. If breaks, fall back to direct CM6 setup. |
| A5 | TailAdmin free template's `LICENSE` is still MIT on 2026-05-05 | §2 D-39 | If license flipped, our use is still safe under MIT-as-of-snapshot. Researcher MUST verify at plan-write. |
| A6 | Phase 6 backend ships `last_activity_at` on `Conversation` rows for default sort. | §6 CONV-01 | Verified by reading `services/backend/app/api/admin/schemas.py` lines 116, 168 — `last_activity_at: datetime` field present. **Verified, not assumed.** |
| A7 | The `kpi_sparklines` backend extension in option (a) is a small additive change (~6 schema fields + 6 SQL queries). | §5 D-24 | If backend has higher cost (e.g., percentile_cont per-bucket performance), planner may scope down to option (b). Researcher's estimate is calibrated against Phase 6 plan 06-05's stats endpoint complexity (3 tasks + 5 files). |

**Risk mitigation:** Items A1, A2, A4 should be smoke-tested in the deps-and-scaffold plan of the admin FE wave before later plans depend on them. Item A5 verified at the start of the admin scaffold plan. Item A7 spec-reconciled in a small dedicated plan (~6 tasks) that lands BEFORE the Dashboard plan.

---

## Open Questions

1. **Should the user FE display the conversation_id anywhere (e.g., footer for support)?**
   - What we know: D-13 says "no agent metadata"; D-21 says "fresh per reload."
   - What's unclear: showing `conversation_id` is technically not "agent metadata" — it's an artifact for support. But it's also visual noise in a polished demo.
   - Recommendation: NO. Keep the user FE pure messaging. If a presenter needs to debug, the admin FE Conversations List shows everything.

2. **Conversation Detail right-pane swap UX — should "back to overview" be sticky / animated?**
   - What we know: D-09 + UI-SPEC say "swap content; back arrow."
   - What's unclear: smooth slide vs instant swap.
   - Recommendation: instant swap. Animation is a Phase 8 demo polish concern.

3. **`<JumpToLatestPill>` — should it show a count badge ("↓ 3 new")?**
   - What we know: D-15 explicitly declined "X new messages" counter.
   - What's unclear: nothing — D-15 is clear.
   - Recommendation: NO badge. Just the arrow + label.

4. **Should the agents list show "last edited by"?**
   - What we know: Phase 6 D-43 includes `updated_by_admin_id` in `AgentConfigResponse`.
   - What's unclear: is "by Admin Y" useful when there's only one admin?
   - Recommendation: render "Last edited X ago" only — Phase 6 ships `updated_at`. The admin ID is rendered only if admins were multi (v2 / FUT-03 audit log).

5. **Filter chip layout when many filters active.**
   - What we know: D-30 chips render below filter inputs; Pitfall #23 "stacked above the table on narrow viewports."
   - What's unclear: wrap or scroll-x?
   - Recommendation: wrap (`flex flex-wrap gap-2`) on all viewports. Mobile-friendly. UI-SPEC implicit.

6. **Sparkline backend extension — should it ship as a separate Wave or bundled with Dashboard plan?**
   - What we know: D-24 reconciliation needs option (a) backend extension.
   - What's unclear: scheduling.
   - Recommendation: standalone backend plan (Plan #4 in admin-FE wave) BEFORE Dashboard plan (Plan #5). Keeps Dashboard plan FE-only.

7. **Should we ship a `/health` indicator in the admin FE topbar?**
   - What we know: backend has `/health` and `/ready` endpoints.
   - What's unclear: visual debt vs polish.
   - Recommendation: NO for v1. Phase 8 polish concern.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Node 22 | FE build | ✓ | (Phase 1 Dockerfile pin) | — |
| npm registry | npm install | ✓ | n/a | none — required |
| Backend on `localhost:8000` | FE dev | ✓ (compose) | (Phase 6 complete) | none |
| `VITE_BACKEND_URL` env | FE runtime | ✓ | already in `.env.example` | none |
| `VITE_CHATKIT_DOMAIN_KEY` env | User FE | ✓ | already in `.env.example` | none |
| Postgres + Redis | Backend deps | ✓ (compose) | — | — |
| OpenAI API key | Backend ChatKit | ✓ (`OPENAI_API_KEY` in `.env`) | — | `MOCK_LLM=1` for tests |

**Missing dependencies with no fallback:** None.

**Missing dependencies with fallback:** None.

---

## Validation Architecture

> Phase 7 ships Vitest + RTL bundled per plan (D-03/D-42). Phase 8 owns Playwright E2E (TEST-04) and cassette/MSW formalisation (TEST-05).

### Test Framework

| Property | Value |
|----------|-------|
| Framework | Vitest 4.1.5 + React Testing Library 16.3.2 + jest-dom 6.9.1 + jsdom 29.1.1 |
| Config file | `services/{user,admin}-frontend/vitest.config.ts` (NEW — Wave 0 of each FE) |
| Quick run command | `docker compose exec -T {service} npm run test -- {file}` |
| Full suite command | `docker compose exec -T {service} npm run test` |
| Setup file | `src/test/setup.ts` (jest-dom import + cleanup) |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|--------------|
| UFE-01 | User FE builds + boots | smoke | `npm run build` | Wave 0 |
| UFE-02 | Pre-chat name validation (1-50 char trim) | unit (RTL) | `npm run test src/components/__tests__/PreChatNameScreen.test.tsx` | Wave 0 |
| UFE-02 | Pre-chat submit posts `/api/chatkit/session` | behaviour (mock fetch) | same file | Wave 0 |
| UFE-03 | ChatKit panel mounts after name submit | behaviour | `src/components/__tests__/ChatKitPanel.test.tsx` | Wave 0 |
| UFE-04 | 401 on `/api/chatkit*` returns to pre-chat | behaviour (mock fetch) | `src/__tests__/App.test.tsx` | Wave 0 |
| UFE-06 | Attachment composer accepts allowed types | smoke | covered by ChatKitPanel mount test | Wave 0 |
| UFE-07 | Theme toggle (light/dark) | behaviour | `src/components/__tests__/ThemeToggle.test.tsx` | Wave 0 |
| AFE-01 | Admin FE builds + boots | smoke | `npm run build` | Wave 0 |
| AFE-02 | Login form validation + 401 + 200 + redirect | behaviour | `src/components/auth/__tests__/SignInForm.test.tsx` | Wave 0 |
| AFE-03/AFE-04 | Sidebar nav links + responsive collapse | behaviour | `src/layout/__tests__/AppLayout.test.tsx` | Wave 0 |
| AFE-05 | Dark mode toggle | behaviour | `src/layout/__tests__/AppHeader.test.tsx` | Wave 0 |
| AFE-06 | Logout clears localStorage + navigates | behaviour | same file | Wave 0 |
| DASH-01 | KPI tile delta colour semantics | unit | `src/components/dashboard/__tests__/KpiTile.test.tsx` | Wave 0 |
| DASH-02..05 | Charts render data | smoke | per-chart test files | Wave 0 |
| DASH-06 | Loading/empty/error states | behaviour | `src/pages/Dashboard/__tests__/DashboardPage.test.tsx` | Wave 0 |
| CONV-01..03 | List filter + chip + URL state + pagination | behaviour | `src/pages/Conversations/__tests__/ConversationsListPage.test.tsx` | Wave 0 |
| CONV-04..08 | Detail two-card layout + right-pane swap + tool-call card | behaviour | `src/pages/Conversations/__tests__/ConversationDetailPage.test.tsx` | Wave 0 |
| CONV-09..10 | Live toggle + WS hook + auto-scroll + jump-to-latest pill | behaviour | `src/hooks/__tests__/useConversationStream.test.ts` + same detail file | Wave 0 |
| AGNT-01..02 | Agents list + click → edit | smoke | `src/pages/Agents/__tests__/AgentsListPage.test.tsx` | Wave 0 |
| AGNT-03..04 | Edit form: dropdown + CodeMirror + dirty + save + 422 + nav-away | behaviour | `src/pages/Agents/__tests__/AgentEditPage.test.tsx` | Wave 0 |
| AGNT-05 | (smoke) — backend already verified Phase 5 | manual | n/a | n/a |
| Pitfall #15 | WS merge frame de-dup + snapshot-replace | unit | `src/hooks/__tests__/useConversationStream.test.ts` (mergeFrame pure-function tests) | Wave 0 |

### Sampling Rate

- **Per task commit:** `npm run test -- {changed file}.test.tsx` (single file, ≤ 5s)
- **Per plan completion:** `npm run test` (full FE suite, ~30s for ~30 test files)
- **Per wave merge:** Both FE suites + `make test` backend regression (catches CORS/env regressions if .env.example was touched)
- **Phase gate:** Both FE suites green before `/gsd-verify-work 7`

### Wave 0 Gaps

- [ ] User FE Vitest config (`services/user-frontend/vitest.config.ts`) — NEW; depends on `vitest@^4.1.5` install
- [ ] User FE test setup (`services/user-frontend/src/test/setup.ts`) — NEW
- [ ] Admin FE Vitest config (`services/admin-frontend/vitest.config.ts`) — NEW
- [ ] Admin FE test setup (`services/admin-frontend/src/test/setup.ts`) — NEW
- [ ] WS mock helper (admin) — `src/test/mockWebSocket.ts` — NEW; class with `dispatchEvent` + capture of `new WebSocket` calls for testing `useConversationStream`
- [ ] Test utility `renderWithQueryClient` (admin) — `src/test/renderWithQueryClient.tsx` — NEW
- [ ] Make targets: `make test-user-frontend`, `make test-admin-frontend`, `make test-frontends` — Phase 1 README placeholders, fill in Phase 7 deps-scaffold plans
- [ ] Container test command: `docker compose exec -T user-frontend npm run test` — Phase 1 D-08 container-as-canonical
- [ ] Framework install: `npm install -D vitest@^4.1.5 @testing-library/react@^16.3.2 @testing-library/jest-dom@^6.9.1 @testing-library/user-event@^14.6.1 jsdom@^29.1.1` (per FE)

---

## Security Domain

> Required because `security_enforcement: true` is set in `.planning/config.json` (verified line 31).

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | JWT in `localStorage`; `Authorization: Bearer`; 401 on every protected fetch redirects to `/login`. Phase 3 D-09 backend verifies HS256 + required claims. (Pitfall #13 grounded.) |
| V3 Session Management | yes | User FE: HttpOnly cookie sliding 1h (Phase 4 D-04). Admin FE: 12h JWT, no refresh, no denylist (Phase 3 D-09). Logout best-effort (D-43). |
| V4 Access Control | yes | Backend enforces `Depends(get_current_admin)` on every `/api/admin/*` (Phase 3 D-10). FE `<ProtectedRoute>` is defense-in-depth, NOT primary. |
| V5 Input Validation | yes | Pre-chat name: 1-50 chars + trim, Unicode-safe; backend re-validates. Login: zod schema. Agent edit: zod + server 422 detail. (Pitfall #5 server-side covered Phase 5.) |
| V6 Cryptography | n/a | FE never handles crypto primitives. JWT signing happens server-side. |
| V8 Data Protection | yes | `localStorage` JWT exposed to XSS — accepted risk per AUTH-05 lock + STACK.md trade-off; FE has no XSS sinks (no `dangerouslySetInnerHTML`; CodeMirror sanitizes). |
| V9 Communication | yes | HTTPS in production (nginx + Docker compose); cookie marked Secure in prod (Phase 4 D-04). WS over WSS in prod. |
| V10 Malicious Code | yes | All input rendered via React — auto-escapes HTML. Tool-call args/result shown as `<pre>` text content (no eval). |
| V11 Business Logic | yes | Login form rejects empty fields client-side; backend re-checks. Agent edit dirty guard prevents accidental overwrites. |
| V12 Files & Resources | yes | Pre-chat file upload — handled by ChatKit panel + backend Phase 4 D-06 + D-08 validation (filetype.py + size cap). |
| V13 API & Web Service | yes | Every `apiFetch` call goes through the wrapper. URL is fixed via env var (no user-supplied URLs). |
| V14 Configuration | yes | `.env.example` documents all env vars; `domain_pk_local_dev` flagged for prod swap (Pitfall #11). |

### Known Threat Patterns for Phase 7 (User FE + Admin FE)

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| XSS via user-submitted name in pre-chat → admin FE | Tampering | React auto-escapes; admin renders `user_name` as text content (NOT `dangerouslySetInnerHTML`). Server re-validates length. |
| XSS via tool-call args/result JSON | Tampering | Render via `<pre>{JSON.stringify(...)}</pre>` — text content; React escapes. |
| XSS via agent prompt instructions | Tampering | CodeMirror renders content in its own DOM (text-only); display in admin uses `<pre>`. |
| CSRF on admin REST | Tampering | JWT-in-localStorage + `Authorization` header is NOT cookie-based, so CSRF doesn't apply. (Trade-off accepted vs HttpOnly cookie alt.) |
| JWT theft via XSS in localStorage | Information Disclosure | Project lock — accepted risk for scaffold/internal-tool threat model. Mitigation: short TTL (12h, no refresh). |
| Session fixation on user FE cookie | Spoofing | Backend mints fresh cookie per session POST (Phase 4 D-04). FE has no role. |
| Replay of admin JWT after logout | Authentication Bypass | Logout is best-effort (D-43); JWT remains valid for TTL. Trade-off accepted; commercial forks add denylist. |
| Subprotocol JWT leak in WS handshake | Information Disclosure | `Sec-WebSocket-Protocol: Bearer.<jwt>` is sent in plaintext over the handshake but in WSS prod env is TLS-protected. Same posture as `Authorization` header over HTTPS. |
| Open redirect via `?redirect=...` after login | Tampering | Validate `redirect` is a relative path (starts with `/` AND not `//`). Login flow MUST sanitize: `if (!redirect.startsWith('/') || redirect.startsWith('//')) redirect = '/dashboard'`. |
| WS connection without JWT | Authentication Bypass | Backend Phase 6 D-46 returns 1008 close on missing/invalid bearer. FE never opens WS without `localStorage.jwt`. |
| User FE submits malicious `user_name` (e.g., 200kb string) | DoS | Backend validates 1-100 char (Phase 4 D-19); FE clamps to 50 client-side. |
| Tool-call result containing malicious URL → admin click hijacks | Tampering | Render result as `<pre>` text only (no auto-link extraction). If clickable URLs are added in Phase 8 polish, use a strict allowlist. |
| Open URL in admin via `window.location.href = redirect` | Tampering | See above; sanitize redirect param. |
| Insecure `decodeJwt` parses untrusted token | Information Disclosure | `decodeJwt` is FE-side only; we never trust its output for auth (server is authoritative). Used only for proactive expiry redirect. |

**Phase 7 security checklist (the planner schedules these as verification steps in plans):**

1. ✅ Login form does NOT submit credentials in URL.
2. ✅ JWT NEVER appears in URL query strings or fragments.
3. ✅ `?redirect=` param is sanitized to relative paths only.
4. ✅ All admin REST calls go through `apiFetch` (linted: no raw `fetch` outside `apiFetch.ts` and the Login form's pre-auth POST).
5. ✅ All user-submitted strings rendered via React text content (no `dangerouslySetInnerHTML`).
6. ✅ CodeMirror configured WITHOUT JS execution extensions.
7. ✅ Tool-call JSON rendered as `<pre>` (text content), not parsed-as-HTML.
8. ✅ WS connection only opens with valid JWT in localStorage.
9. ✅ 401 on any admin REST/WS clears JWT + redirects to /login.
10. ✅ User FE 401 on any `/api/chatkit*` returns to pre-chat name screen (D-21 + UFE-04).

---

## Sources

### Primary (HIGH confidence — verified against authoritative sources)

- **Backend contract** — verified by reading `services/backend/app/api/admin/schemas.py` (lines 47-365), `services/backend/app/agents/triage.py` (line 25 — `name="TriageAgent"`), `services/backend/app/agents/subagents/order_lookup.py` (line 29), `subagents/catalog.py` (line 21), `subagents/returns.py` (line 27).
- **Phase 4 contract** (`POST /api/chatkit/session {user_name}`, sliding-1h cookie, `credentials: 'include'`) — verified by reading `.planning/phases/04-chatkit-integration/04-CONTEXT.md` D-19 LOCKED + `04-RESEARCH.md` §6.
- **Phase 6 contract** (REST endpoints + WS subprotocol auth + envelope shape) — verified by reading `.planning/phases/06-admin-rest-websocket-live-stream/06-RESEARCH.md` Patterns 1-7.
- **`@openai/chatkit-react@1.5.0`** — verified by `npm view @openai/chatkit-react version` 2026-05-05.
- **`@openai/chatkit-react` API** — verified by reading customer-support sample's `ChatKitPanel.tsx` verbatim (https://github.com/openai/openai-chatkit-advanced-samples/blob/main/examples/customer-support/frontend/src/components/ChatKitPanel.tsx, fetched 2026-05-05).
- **TailAdmin free MIT React 19 + Tailwind v4** — verified by reading https://github.com/TailAdmin/free-react-tailwind-admin-dashboard/blob/main/package.json + LICENSE file confirmation.
- **TailAdmin AppLayout, SidebarContext, App.tsx** — verbatim verified at GitHub HEAD 2026-05-05.
- **All other npm package versions** — verified via `npm view {pkg} version` 2026-05-05.
- **React 19 + Vitest + RTL setup** — verified via Testing Library docs (https://testing-library.com/docs/svelte-testing-library/setup/) + Vitest config docs.
- **TanStack Query v5 + WS pattern** — TkDodo's blog (https://tkdodo.eu/blog/using-web-sockets-with-react-query) + adapted to our snapshot-replace requirement.
- **React Router 7 useBlocker** — official docs (https://reactrouter.com/how-to/navigation-blocking, https://reactrouter.com/api/hooks/useBlocker).
- **Recharts 3 + React 19 peerDependencies** — verified `npm view recharts peerDependencies` shows `react ^19.0.0`.
- **WebSocket subprotocol echo-back** — RFC 6455 §4.2.2 + Phase 6 D-46.

### Secondary (MEDIUM confidence — verified with multiple sources)

- ChatKit `useChatKit` API surface — official ChatKit JS docs (https://openai.github.io/chatkit-js/api/openai/chatkit-react/functions/usechatkit/) + sample code.
- Recharts 3.0 migration guide (https://github.com/recharts/recharts/wiki/3.0-migration-guide).
- WebSocket reconnect exponential backoff pattern — multiple WebSocket.org / dev.to sources cross-referenced.
- IntersectionObserver + chat auto-scroll pattern — multiple React community articles (Tuffstuff9 / dev.to).
- React Strict Mode + WS cleanup — react.dev useEffect docs + react-use-websocket README + dev.to articles.

### Tertiary (LOW confidence — flagged for verification at plan-write)

- A1: Recharts `<ResponsiveContainer>` works with React 19.2 in flexbox parents — tested anecdotally; verify in Wave 0 admin scaffold smoke test.
- A2: `useBlocker` shape (`{state, proceed, reset}`) in 7.14.2 — official docs but should be smoke-tested before Agent Edit plan.
- A4: `@uiw/react-codemirror@4.25.9` peer-deps + React 19 — peerDeps say `react >= 17`; smoke at install.

---

## Metadata

**Confidence breakdown:**
- ChatKit React fork (§1): HIGH — verbatim sample + verified API.
- TailAdmin scaffold (§2): HIGH — verbatim upstream + verified package.json.
- TanStack Query + WS pattern (§3): HIGH — pattern is industry-standard (TkDodo's blog) + adapted to Phase 6 snapshot-replace contract.
- Conversation Detail Live UX (§4): HIGH — IntersectionObserver pattern verified; verbatim cite of Phase 6 D-40 detail shape.
- Recharts dashboards (§5): MEDIUM — Recharts 3 + React 19 peer-deps verified; D-24 sparkline reconciliation requires backend extension (recommendation: option a).
- Filter chips + URL (§6): HIGH — `useSearchParams` from react-router 7 standard.
- Responsive (§7): HIGH — Pitfall #23 + Tailwind mobile-first conventions verified.
- Vite + React 19 (§8): HIGH — env vars verified in current `.env.example`.
- Admin auth (§9): HIGH — Phase 3 contract verified.
- Dynamic model dropdown (§10): HIGH — Phase 6 D-44 endpoint shipped.

**Research date:** 2026-05-05
**Valid until:** 30 days (npm packages stable for 30 days; OpenAI sample HEAD changes ~weekly but our fork is SHA-pinned at plan-write).

---

## RESEARCH COMPLETE
