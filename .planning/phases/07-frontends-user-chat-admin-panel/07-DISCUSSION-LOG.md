# Phase 7: Frontends — User Chat + Admin Panel - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-05
**Phase:** 07-frontends-user-chat-admin-panel
**Areas discussed:** Phase split & parallelism, Brand identity & theme, Conversation Detail — Live mode + metadata UX, Agent edit form ergonomics, Pre-chat name screen, Dashboard chart specifics

---

## Phase split & parallelism

### Q1: How should we attack the build sequence across both FEs?

| Option | Description | Selected |
|--------|-------------|----------|
| Parallel waves throughout | User FE plans and admin FE plans run as parallel waves from the start. Wave 0 deps + scaffold both. Wave 1: user pre-chat · admin Login+Layout. Wave 2: user ChatKit panel · admin Dashboard · Conversations List · Agents (parallel). Wave 3: admin Conversation Detail w/ Live WS last. Maximum parallelism. | |
| User FE first, then admin FE | Finish all UFE-* (small — 7 reqs) before touching admin. Hard checkpoint between the two. | ✓ |
| Admin FE first, then user FE | Build the dashboard story first; user FE last (mostly a fork → lands quickly). | |

**User's choice:** User FE first, then admin FE
**Notes:** Hard checkpoint between the two FEs; bounded user FE scope; clean fork story; one codebase at a time.

### Q2: Within each FE, how granular should plans be?

| Option | Description | Selected |
|--------|-------------|----------|
| Many small focused plans | Pattern from Phase 6 (6 plans / 12 reqs). For Phase 7: ~12-16 plans total. | ✓ |
| Medium plans grouped by feature | ~8-10 plans, balanced. | |
| Few larger plans per FE | ~5-6 plans; faster planning, harder to verify atomically. | |

**User's choice:** Many small focused plans (~12-16 total)
**Notes:** Atomic verifiability over planning overhead; mirrors prior backend phases.

### Q3: Test posture inside Phase 7?

| Option | Description | Selected |
|--------|-------------|----------|
| Tests bundled per plan | Each component-shipping plan ships its Vitest+RTL tests. Critical-path components get behaviour tests; presentational get smoke tests. | ✓ |
| Test wave at the end of each FE | Build all components first, then a test plan adds coverage. | |
| Defer all FE tests to Phase 8 (TEST-03) | Phase 7 ships untested FE; Phase 8 catches up. Fastest forward motion; delays the safety net. | |

**User's choice:** Tests bundled per plan
**Notes:** Phase 8 owns Playwright E2E (TEST-04) + cassette formalisation (TEST-05).

### Q4: Should the user FE be feature-complete before admin FE starts?

| Option | Description | Selected |
|--------|-------------|----------|
| Feature-complete user FE before admin FE | Full UFE-01..07 ships with green Vitest before admin scaffold deps are touched. | ✓ |
| User FE foundation only, then start admin in parallel | UFE plans 1-3 ship; remaining UFE polish runs in parallel with admin work. | |

**User's choice:** Feature-complete user FE before admin FE
**Notes:** Reinforces the Q1 hard-checkpoint stance.

---

## Brand identity & theme

### Q1: Accent colour & palette direction?

| Option | Description | Selected |
|--------|-------------|----------|
| Single shared accent (e.g. indigo or teal) | Two FEs share one accent colour, two configs (Tailwind v3 vs v4). Most cohesive. | |
| TailAdmin defaults (slate + sky-blue) | Admin = TailAdmin stock; user FE = ChatKit sample defaults. Two slightly different blues. Lowest effort. | ✓ |
| Custom palette tuned for demo | Define a small custom palette + supporting colour shared via CSS variables. More design work; unique brand. | |

**User's choice:** TailAdmin defaults (slate + sky-blue)
**Notes:** Reinforced by Q4 answer (visually independent FEs).

### Q2: Dark mode?

| Option | Description | Selected |
|--------|-------------|----------|
| Light + dark (toggle, default light) | Both FEs ship light + dark; admin has a toggle in topbar; user FE follows admin's choice. Default light. Most polished. | ✓ |
| Light + dark (system preference, no toggle) | prefers-color-scheme; no manual override. | |
| Light only in v1 | Skip dark mode; defer as v2 polish. | |

**User's choice:** Light + dark with toggle, default light
**Notes:** User FE follows ChatKit sample's own dark-mode handling; admin FE gets the explicit toggle.

### Q3: Brand mark & app naming?

| Option | Description | Selected |
|--------|-------------|----------|
| Text-only "AgentKit" wordmark | Project name as simple text wordmark. Cleanest fork story. | |
| Generic icon + "AgentKit" wordmark | Add a generic lucide-react icon next to the wordmark. Visually richer. | ✓ |
| Custom SVG logo | Design a simple SVG mark. Most polished, most fork churn. | |

**User's choice:** Generic lucide-react icon + "AgentKit" wordmark
**Notes:** Researcher picks the specific icon (suggested: MessageSquare, Bot, or Sparkles).

### Q4: How tightly should the user FE and admin FE share visual style?

| Option | Description | Selected |
|--------|-------------|----------|
| Same accent + same fonts; respect each app's native shell | Cohesive without forcing duplicated layout primitives. | |
| Strict component sharing | Extract shared UI primitives. Strongest consistency; significant overhead. | |
| Visually distinct — each FE keeps its source-template's style | Lowest effort; clearest 'these are two different apps'. | |
| **(Other — user-typed)** | "Completely unrelated and dont share any styling files, etc. User FE is a fork of OpenAI demo, admin panel- its onw styling." | ✓ |

**User's choice:** Visually independent FEs — user FE = OpenAI ChatKit sample defaults; admin FE = its own TailAdmin styling. NO shared styling files at all.
**Notes:** Even stronger than the third option; explicitly bans any cross-FE design sharing. CONTEXT.md D-08 codifies.

---

## Conversation Detail — Live mode + metadata UX

### Q1: How should the per-AI-turn metadata expand (CONV-07)?

| Option | Description | Selected |
|--------|-------------|----------|
| Inline accordion under the AI message | Click chevron → collapsible section unfolds. Familiar pattern; multiple turns inspectable at once. Risk: long expansions push the chat down. | |
| Right-side details pane that swaps content | Click message → right info card swaps from 'overview' to 'turn detail'. Always visible; no chat-flow disruption. Only one turn inspectable at a time. | ✓ |
| Modal / drawer overlay | Modal pops over chat with full metadata. Maximum detail real-estate. Disruptive. | |

**User's choice:** Right-side details pane that swaps content
**Notes:** Back arrow returns to overview; chat-on-left always visible.

### Q2: Live mode default state and behaviour for ended conversations?

| Option | Description | Selected |
|--------|-------------|----------|
| Live ON by default for active, OFF and disabled for ended | Active: toggle ON, WS auto-connects. Ended: toggle disabled with tooltip 'Conversation ended — no live updates'. Clear signal. | ✓ |
| Live OFF by default everywhere; user opts in | Predictable; no surprise WS connections. Demo presenter has to remember. | |
| Live ON by default for both; ended just shows snapshot then idles | Simplest code; misleading UX for dead conversations. | |

**User's choice:** Live ON for active, OFF and disabled for ended

### Q3: Reconnect / connection-state UX during Live mode?

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-reconnect with backoff + status badge in topbar | Status pill 'Live'/'Reconnecting'/'Disconnected' + Retry button after N failures. Polished + self-healing. | |
| Auto-reconnect, silent (no badge) | Background reconnect; user only sees data updates. Fewer moving parts. Risk: confusing during demos. | ✓ |
| Manual reconnect on disconnect | 'Disconnected' + 'Reconnect' button. No auto-retry. Most predictable. | |

**User's choice:** Auto-reconnect, silent (no badge)
**Notes:** Trade-off accepted — permanent disconnect leaves stale data with no UI signal; mitigated by aggressive auto-retry. Console log only.

### Q4: Tool-call rendering inside the metadata view?

| Option | Description | Selected |
|--------|-------------|----------|
| Collapsible card per tool call: header + expand for args/result JSON | Tool name + duration + status badge always visible; click to expand JSON. | ✓ |
| Flat list with always-visible JSON | Tool + duration + args + result inline. Faster to scan; can get noisy. | |
| Tabbed view: Args / Result / Timing | Three tabs per tool call. Most structured; most clicks. | |

**User's choice:** Collapsible card per tool call

### Q5: How should handoffs be visualised in the chat thread?

| Option | Description | Selected |
|--------|-------------|----------|
| Inline divider line with text: 'Connecting you with Returns specialist…' | Horizontal line + small italic agent label. UFE-05 wording. | |
| Agent badge above each AI message | Pill above each AI message; handoffs visible because badge changes. Subtle. | |
| Both: divider + agent badge | Most informative; slightly busy. | |
| **(Other — user-typed)** | "User should not see any handoffs indicators or any metadata- only pure messaging like in OpenAI demo. For admin- Every AI message shows the agent name in a pill above it… Handoffs visible because the badge changes. No explicit divider." | ✓ |

**User's choice:** User FE — no handoff indicator, no agent metadata. Admin FE — agent-name pill above each AI message; pill change communicates handoffs; no divider.
**Notes:** **THIS SUPERSEDES REQUIREMENTS.md UFE-05.** CONTEXT.md D-13 codifies the user FE removal; D-14 codifies the admin pill. Planner schedules a Wave-N spec amendment.

### Q6: Auto-scroll & jump-to-latest button placement (CONV-10)?

| Option | Description | Selected |
|--------|-------------|----------|
| Floating pill at bottom-centre that appears when scrolled up | Standard chat-app pattern (Slack, Discord). | ✓ |
| Floating arrow at bottom-right corner | FAB-style; less prominent. | |
| Inline notice banner at top: 'X new messages — jump to latest' | More informative; more moving parts. | |

**User's choice:** Floating pill at bottom-centre

---

## Agent edit form ergonomics

### Q1: Where does the agent edit experience live?

| Option | Description | Selected |
|--------|-------------|----------|
| Dedicated edit page at /agents/:key | Full-page form with breadcrumb. URL-shareable. Most space for prompt editor. | ✓ |
| Side drawer slides in from the right | Slide-in overlay; agents list stays visible behind. Snappy. | |
| Inline expand within the row | Expandable table row. Compact; awkward for multi-line prompt. | |
| Modal dialog overlay | Standard CRUD pattern. Less editor space; modal fatigue. | |

**User's choice:** Dedicated edit page at /agents/:key

### Q2: Prompt instructions editor type?

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-resizing plain textarea | Low cognitive load; easiest to ship. | |
| Monaco-style code editor (@monaco-editor/react) | Polished; large dep ~500 KB. Overkill for short prompts. | |
| CodeMirror 6 with markdown highlighting | Lighter ~150 KB; markdown highlighting; impressive. Middle ground. | ✓ |

**User's choice:** CodeMirror 6 with markdown highlighting

### Q3: Model selector style?

| Option | Description | Selected |
|--------|-------------|----------|
| Searchable combobox | Type-ahead; useful if /v1/models returns 50+ models. | |
| Native HTML <select> | Zero deps, accessible, mobile-friendly. | |
| Custom styled dropdown matching TailAdmin's design system | Reuse TailAdmin's free-template select component. Fits the look. | ✓ |

**User's choice:** Custom styled dropdown matching TailAdmin's design system

### Q4: Save flow & change confirmation?

| Option | Description | Selected |
|--------|-------------|----------|
| Explicit Save button + dirty-state guard | Disabled until dirty; toast on success; navigation-away confirm. Standard CRUD. | ✓ |
| Save with explicit confirm dialog | Click Save → confirm dialog. Two clicks; communicates production-ish nature. | |
| Instant save (debounced autosave) | Lowest friction; risk of accidental overwrites. | |

**User's choice:** Explicit Save button + dirty-state guard

---

## Pre-chat name screen

### Q1: Pre-chat name screen layout?

| Option | Description | Selected |
|--------|-------------|----------|
| Centered card on a soft background | Small max-w-md card; title + tagline + input + button. Compact, conversion-focused, mobile-friendly. | ✓ |
| Full-page hero with split layout | Left: hero + form. Right: illustration. More 'product landing page' feel. | |
| Minimal: input + button only, no card | Most like a quick-prompt; matches OpenAI sample's minimalism. Risk: feels unfinished. | |

**User's choice:** Centered card on a soft background

### Q2: Name validation & 'remember me' behaviour?

| Option | Description | Selected |
|--------|-------------|----------|
| Trim + 1-50 chars; auto-skip if name in sessionStorage | Skip the screen on subsequent visits; sliding-1h cookie expiry re-prompts via 401. | |
| Trim + 1-50 chars; always show the screen | No sessionStorage cache; cleaner mental model; one extra step per visit. | ✓ |
| Trim + 1-100 chars; auto-skip if cached; 'Use a different name' link | Looser cap; cached name with 'Continue as X' option. Most polished. | |

**User's choice:** Trim + 1-50 chars; always show the screen
**Notes:** **UX consequence:** each page reload starts a fresh `/api/chatkit/session` POST → new Conversation row. Researcher: this is intended for v1; resume-existing-cookie is deferred (v2) unless discovery surfaces friction.

---

## Dashboard chart specifics

### Q1: Chart-type-per-metric on the Dashboard?

| Option | Description | Selected |
|--------|-------------|----------|
| Line for volume + dual-line for latency p50/p95 + horizontal bars for tool usage + histogram bars for duration | Standard, readable, classic dashboard. | ✓ |
| Area for volume + Area-stacked for latency + donut for tool usage + density curve for duration | Visually rich; less precise. | |
| Bar for volume + dual-line for latency + horizontal bars for tool usage + bars for duration | Volume-as-bars makes time-bucket boundaries explicit. Slightly busier. | |

**User's choice:** Line + dual-Line + horizontal-Bar + vertical-Bar histogram

### Q2: Time range + granularity controls (DASH-02)?

| Option | Description | Selected |
|--------|-------------|----------|
| Pill-button group for range + pill-button group for granularity | Two pill toggles; Custom opens popover with date pickers. Clean and obvious. | |
| Single dropdown that combines range+granularity presets | One control fewer; less flexible (custom range pairing is awkward). Simpler header. | ✓ |
| Range pills only; granularity auto from range | Cleanest UI; less power. | |

**User's choice:** Single dropdown of preset combos
**Notes:** Custom range option opens a popover with date pickers + explicit hour/day toggle.

### Q3: KPI tile layout (DASH-01)?

| Option | Description | Selected |
|--------|-------------|----------|
| Horizontal row: big number + delta arrow + previous-period subtext | Classic dashboard look. Fastest to build. | |
| Cards with mini-sparkline embedded | Number + delta + 60px sparkline. Richer; needs extra series data per metric. | ✓ |
| Mixed: 3 'headline' + 3 secondary tiles | Hierarchy signals importance ranking. More design effort. | |

**User's choice:** KPI tiles WITH mini-sparklines embedded
**Notes:** **Backend reconciliation flagged in CONTEXT.md D-24:** Phase 6 D-31 `/stats/overview` shape doesn't carry per-KPI bucketed series. Researcher must reconcile (extend endpoint vs scope down vs split endpoint).

### Q4: Delta colour semantics (per-metric context)?

| Option | Description | Selected |
|--------|-------------|----------|
| Context-aware: 'up = good' for volume; 'up = bad' for latency | Most accurate signal. | ✓ |
| Neutral: always grey arrow + delta_pct number | Safest; least visually rich. | |
| Naive: 'up = green' always | Misleading. | |

**User's choice:** Context-aware delta colours per metric
**Notes:** Per CONTEXT.md D-25 — green ↑ for `total_conversations` + `total_messages`; red ↑ for p50/p95 latency; neutral grey for `avg_messages_per_conversation` + `avg_duration_ms`; "—" for null delta.

---

## Claude's Discretion

CONTEXT.md sections D-26..D-43 capture delegated implementation details (routing config, TanStack Query setup, WS hook pattern, table column choices, filter chip + URL state encoding, chat history rendering, conversation info card layout, login screen specifics, layout shell, loading + empty + error states, form validation library choice, build/dev workflow, .env.example additions, TailAdmin license posture, user FE base, mobile pass per page, test posture per plan, logout behaviour). Researcher and planner work within the locked decisions above.

## Deferred Ideas

See CONTEXT.md `<deferred>` section for the full list — 30+ items captured for v2, future phases (Phase 8 mostly), or per-fork concerns.

Notable explicitly-rejected items (researcher MUST NOT slip these in):
- 'Live' / 'Reconnecting' / 'Disconnected' status badge during WS reconnect (D-11).
- User FE handoff indicator or any agent metadata (D-13 — supersedes UFE-05).
- Inline divider line between handoff turns in admin FE (D-14).
- Modal/drawer for agent edit (D-16).
- Plain textarea or Monaco for prompt editor (D-17).
- Searchable combobox or native `<select>` for model selector (D-18).
- Instant debounced autosave for agent edit (D-19).
- Sparkline-less KPI tiles (D-24).
- Naive 'up = always green' delta colour (D-25).
- Shared design system / monorepo packages between FEs (D-08).
- Parallel `/api/admin/stats/sparklines` endpoint (D-24 reconciliation option (c) explicitly rejected).
