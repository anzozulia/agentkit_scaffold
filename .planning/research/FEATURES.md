# Feature Research

**Domain:** AI-powered customer-support scaffold + sales demo (multi-microservice, single-tenant, ChatKit + Agents SDK + admin panel + dummy e-commerce CRM)
**Researched:** 2026-05-01
**Confidence:** HIGH for ChatKit/Agents SDK surface area (verified against OpenAI docs); MEDIUM-HIGH for admin/dashboard conventions (multi-source verified); MEDIUM for visual-polish specifics (taste-driven, inspirational rather than authoritative).

---

## Reading Notes

This project has unusual constraints versus a generic AI-support product:

- **Demo, not commercial v1.** Polish ceiling matters more than breadth. A 3-5 minute walkthrough must feel sharp.
- **Forkable scaffold.** Every feature must be lift-and-shift portable into a client engagement. No bespoke abstractions.
- **ChatKit + Agents SDK are load-bearing.** Anything those libraries already do, we don't reimplement.
- **User's metric set is fixed.** v1 dashboard widgets = volume + trends, latency p50/p95, durations, avg messages/chat, tool usage breakdown. We do NOT smuggle in cost/token dashboards (kickoff §4.7 explicitly excludes them at dashboard level; per-turn token usage still surfaces at conversation-detail level).
- **No human handoff in v1.** Don't drift into ticketing, agent-takeover, or moderation queues.

This file is structured by *area of the system* (user FE / admin dashboard / admin conversations / admin agents / dummy CRM / multi-agent AI / cross-cutting polish) rather than one flat list — because the demo is multi-surface and what's "table stakes" for the chat is irrelevant for the dashboard and vice versa.

---

## Area 1 — End-User Chat Experience (ChatKit-based)

### What ChatKit Gives Us Out-of-Box

Verified against [ChatKit.js docs](https://openai.github.io/chatkit-js/), [ChatKit guide](https://developers.openai.com/api/docs/guides/chatkit), and [advanced samples](https://github.com/openai/openai-chatkit-advanced-samples). Treat this as **already built** — do not re-implement:

| Built-in Feature | Notes |
|------------------|-------|
| Streaming responses (SSE) | Token-by-token rendering of assistant turns |
| Typing / progress indicators | "Searching…" / "Loading…" states fed by `ProgressUpdateEvent` |
| Stop generating / response cancellation | First-class API |
| Retry & regenerate | First-class message actions |
| Copy message | First-class message action |
| File / image attachments | Direct upload OR signed-URL two-phase upload; preview included |
| Thread persistence | Via `Store` interface; we plug Postgres in |
| Source / citation annotations | `entity` annotations on assistant messages render natively |
| Tool-call / chain-of-thought visualisation | Tool invocations and reasoning steps shown inline |
| Widgets in chat | Cards, forms, lists, buttons rendered by agent server events |
| Theming (light/dark, accent colour, density, rounded corners) | Configured at the React mount |
| Auto / dark / light mode | Three-way toggle supported |
| Composer @-mentions | Configurable, opt-in |
| Model picker (in composer) | Opt-in; we will likely keep OFF in user FE — model selection is admin-side, not user-side |

### What We Add on Top (User FE)

Kickoff calls for a "single pre-chat screen capturing the user's name." Beyond that, the user FE is intentionally minimal — it gets reworked per-client engagement.

| Feature | Why | Complexity |
|---------|-----|------------|
| Pre-chat name-capture screen | Required by kickoff; binds the chat session to a display name surfaced in admin | S |
| Session bootstrap that posts `{ name }` and gets a ChatKit client secret | Plumbing only | S |
| Brand accent colour + light theme on ChatKit | Translates the "lively, not formal" instruction into the user surface so the demo feels coherent across user FE and admin | S |
| Welcome / discovery prompt on empty state ("Try: 'Where's my order #1234?'") | [Empty-chat anti-pattern](https://www.neuronux.com/post/ux-design-for-conversational-ai-and-chatbots) — users don't know what to ask. 2-4 example prompts solve this. | S |

### Table Stakes (User FE) — All Free via ChatKit

| Feature | Why Expected | Complexity (for us) | Notes |
|---------|--------------|---------------------|-------|
| Streaming responses | Industry standard since 2023 | NONE — built-in | Just don't break it |
| Typing / "thinking" indicator | Standard | NONE — built-in | Surfaces tool progress events |
| Retry on failure | Standard | NONE — built-in | |
| Regenerate last response | Standard | NONE — built-in | |
| Copy message | Standard | NONE — built-in | |
| Conversation persistence across reloads | Standard | LOW — we implement `Store` against Postgres | The persistence is ours; the UX is ChatKit's |
| Image / document attachments with preview | Kickoff requires images + docs (OpenAI-supported types) | LOW — `FileStore` impl + size validation; UI is ChatKit's | |
| Tool-call visualisation / "AI is searching the catalog…" | Demo gold — shows the AI doing real work | NONE — built-in via `ProgressUpdateEvent` | Just emit progress from agent tools |
| Citations / source links | Standard for RAG-style answers | NONE — built-in `entity` annotations | If we add RAG. May not be in v1 demo. |
| Stop generating button | Standard | NONE — built-in | |

**Decision:** Treat ChatKit as a black-box product. Do NOT wrap, do NOT reimplement, do NOT add a custom message renderer. The only customisation is `theme` props + a wrapper login screen.

### Differentiators (User FE)

These elevate the demo without breaching scope:

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Inline rich widgets for order details | "AI shows the order card, not just describes it" — visible wow in 30 seconds. Use ChatKit widget primitives (cards, lists). | M | Agent's `Order Lookup` tool returns widget data; ChatKit renders it natively |
| Brand-coloured accent + tasteful gradient on header / send button | Translates "lively, not formal" | S | Theme prop only |
| Suggested follow-up chips after an AI turn | "Track this order", "Cancel this order" — converts a chat into a guided flow | M | Server emits suggestion entities; ChatKit's actions API renders clickable affordances |
| Empty-state with 3-4 demo-ready example prompts | Solves "users don't know what to ask"; lets sales engineer hit consistent demo paths quickly | S | Static content above the composer until first message |
| Subtle "AI handing off to specialist" inline indicator | Demo story: "watch — when you ask about returns, the triage agent hands off to the Returns specialist." Showcases the multi-agent architecture in the user surface, not just admin. | M | Agents SDK emits handoff events; surface as a soft inline event in the chat thread (e.g. "Connecting you with our Returns specialist…") |

### Anti-Features (User FE) — Do Not Build

| Anti-Feature | Why Tempting | Why Avoid | Alternative |
|--------------|--------------|-----------|-------------|
| Custom message renderer / chat bubble component | "We can make it look prettier" | Throws away ChatKit's polish, breaks fork story (every client engagement re-does it), risks losing streaming/retry/regenerate edge cases | Use theming props |
| Voice input / TTS | "Modern AI products have voice" | Out of scope per kickoff (text + image + doc only). Adds OpenAI Realtime API + audio plumbing for zero demo value vs. cost. | Defer to v2 |
| User accounts / login / OAuth | "Real apps have logins" | Kickoff explicitly: name input only. Real auth is a per-client concern. | Single-field name screen, session cookie only |
| Conversation history sidebar (multiple past chats) | "ChatGPT has it" | The demo is one fresh conversation per session. Adds complexity to the user FE that has no demo value. | Single active thread; admin sees all historical conversations server-side |
| Persistent user identity across sessions | "It would feel real" | Single-tenant demo doesn't model real users. Name-only is correct minimum. | Display-name-per-session |
| Custom emoji / reactions / message editing | Generic chat-app feature | Not relevant to a customer-support demo and not native to ChatKit | — |
| Real-time translation | Trend-chasing | Not in scope; OpenAI does this implicitly anyway if you ask | — |
| Confidence scores shown to user | "Show the AI's uncertainty" | [Surfacing confidence to end users almost always erodes trust](https://yuma.ai/blogs/ai-hallucinations-in-customer-service-why-quality-control-architecture-matters), and the right escalation behaviour is "ask a human" not "show 67%" — and we have no human to escalate to in v1 | — |

---

## Area 2 — Admin Panel: Dashboard

User's locked v1 metric set: **volume + trends, latency p50/p95, durations, avg messages/chat, tool usage breakdown.** Everything below is calibrated to that set — no cost dashboards, no satisfaction scores.

### Table Stakes (Dashboard)

These widgets and controls are what every analytics dashboard ships in 2026. Missing any of them makes the dashboard feel under-built when shown to a client.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| **KPI tiles row at top** — Total conversations, Total messages, Avg messages/chat, Avg conversation duration, Avg latency (or p50) | Industry-standard "scoreboard" layout — first thing any dashboard user looks for | S | 4-6 tiles, value + delta vs previous period (see comparison feature below) |
| **Volume over time line chart** | The "are we busy?" question — universal. | S | X = time bucket, Y = conversation count or message count |
| **Latency percentile chart** — overlaid p50 and p95 lines | Standard SRE/AI-observability widget; matches user's locked metric set | M | Two series on one chart; tooltip shows both values; [P50 vs P95 explainer](https://oneuptime.com/blog/post/2025-09-15-p50-vs-p95-vs-p99-latency-percentiles/view) |
| **Tool usage breakdown** — horizontal bar chart by tool name, count + maybe avg latency per tool | Locked in user's metric set; tells the demo story "watch which tools the AI uses most" | S | Sourced from the `tool_calls` table in Postgres |
| **Duration distribution** — histogram or box plot of conversation durations | Shows whether conversations are short (good) or long (bad — AI struggling) | M | Box-plot is visually richer; histogram is faster to build |
| **Time-range picker** — pre-sets (Today, Last 24h, Last 7d, Last 30d, Custom) | Standard control; everything on the dashboard scopes to it | S | Use a library; do not hand-roll date math |
| **Granularity toggle** — auto/hour/day/week | Below 1 day → hourly; 1-30 days → daily; >30 days → weekly. Auto is the right default | S | Drives the bucket size of the time-series charts |
| **Empty / loading / error states for every widget** | Polish marker — clients notice when widgets show "NaN" or skeletons forever | S each | Skeleton loaders, "no data in this range" placeholders, retry on error |

### Differentiators (Dashboard)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| **Period-over-period comparison on KPI tiles** — "↑ 12% vs prior 7d" | Industry-leading dashboards (DashThis, Kaltura, Datadog) all do this. [Period comparisons](https://www.inetsoft.com/info/chart-time-period-comparisons/) make a dashboard feel "smart" rather than just "showing numbers" | M | Two queries per tile (current range, prior range of same length); render delta + arrow + colour |
| **Click-through from tool-usage bar to filtered conversations list** | Demo gold: "watch, I click 'order_lookup' and it takes me to all conversations that used it." Shows admin tools work together. | M | URL-encoded filter state on the conversations page |
| **"Live" pulse indicator** — small dot in header showing connection status when any conversation is active | Subtle visual that says "this dashboard is alive, not a static report" | S | WebSocket connection status |
| **Subtle accent gradient on KPI tiles + hover state on charts** | Translates "lively, not formal" into the dashboard. TailAdmin already provides these patterns. | S | CSS only |
| **Auto-refresh toggle** — "Refresh every 30s" with a visible last-updated timestamp | Standard ops-dashboard affordance; helps the demo feel live without forcing constant WebSocket complexity | S | `setInterval` + cancel on unmount |

### Anti-Features (Dashboard)

| Anti-Feature | Why Tempting | Why Avoid | Alternative |
|--------------|--------------|-----------|-------------|
| **Cost / token-spend dashboard widgets** | Trendy in AI-ops products | Explicitly excluded from v1 metric set per kickoff §4.7. Per-turn token usage still surfaces at conversation-detail. | Capture token usage in DB; surface in conversation detail only |
| **Customer satisfaction (CSAT/NPS) widget** | Standard support metric | Explicitly out of scope per kickoff. We don't capture user feedback. | — |
| **Drag-and-drop dashboard layout customisation** | "Tableau-like" feel | Massive UX surface for zero demo value. Forking clients will have very different metric needs anyway. | One opinionated layout |
| **Funnel / cohort analysis** | "Real product analytics" | Wrong product category; this is an ops/observability dashboard, not a product analytics dashboard | — |
| **Custom widget builder / SQL editor** | "Power users want it" | Demo trap; would dwarf actual feature work | — |
| **Real-time streaming charts with sub-second updates** | "Looks impressive" | Latency p50/p95 over time doesn't change meaningfully sub-minute. Adds WebSocket complexity outside its sanctioned use (live chat history). 30s polling is fine. | 30s `setInterval` refresh |
| **Drilldown to per-token cost ROI** | Ops-team interest | Same cost-dashboard exclusion as above | — |
| **Audit logs of admin changes to agent settings** | "Compliance feature" | Explicitly out of scope per kickoff §4.7 | — |

**Notes for layout:** TailAdmin's "Analytics" or "SaaS" layout variant maps cleanly onto this — sidebar, header with time-range picker, top row of KPI tiles, two columns of charts below. Do not invent a custom layout.

---

## Area 3 — Admin Panel: Conversations

### 3a. Conversations List (Table)

Per [filter-UX research](https://www.eleken.co/blog-posts/filter-ux-and-ui-for-saas) and [PatternFly filters](https://www.patternfly.org/patterns/filters/design-guidelines/), the convention is "1-3 essential filters always visible at the top, plus a search box; secondary filters in a 'More filters' panel."

#### Table Stakes (Conversations List)

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Sortable, paginated table | Standard data grid | M | Pick a single React table library and stick to it (TanStack Table is the modern default) |
| Columns: User name, Started at, Last activity, # messages, # tool calls, Status (active/ended), Duration, Agents involved (badge list) | Convention from Zendesk/Intercom + relevance to this product specifically | S | "Agents involved" is genuinely interesting because of the multi-agent setup |
| Quick-filter row above table — Status, Agent, Date range, Free-text search | [Quick filters convention](https://www.eleken.co/blog-posts/filter-ux-and-ui-for-saas): top-3 most-used filters always visible | M | Date range = same picker as dashboard |
| Active-filter chips below the toolbar — `Status: Active ×` `Date: Last 7d ×` | [In-context filter tags pattern](https://smart-interface-design-patterns.com/articles/complex-filtering/); always-visible, single-click to remove | S | |
| Free-text search across user name + conversation content | Universal expectation | M | Postgres full-text search is enough for v1 — don't pull in Elastic |
| Row click opens detail page | Universal | S | |
| Empty-state ("No conversations match these filters") | Polish marker | S | |

#### Filter Set (Conversations List)

| Filter | Type | Notes |
|--------|------|-------|
| Date range | Picker (presets + custom) | Defaults to "Last 7 days" |
| Status | Multi-select | active / ended (and maybe `errored` if any turn errored) |
| Agent | Multi-select chips | Triage / Order Lookup / Catalog / Returns — checkbox list of which agents handled the conversation |
| Has tool calls | Boolean toggle | Quick filter to surface "interesting" conversations |
| Search | Free text | User name OR message content |
| Min messages | Numeric | "Show conversations with ≥ N turns" — useful for finding longer interactions in a demo |

#### Differentiators (Conversations List)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Saved filter presets | "Show only conversations that hit Returns" — quick demo paths | M | Local-storage only — no need for server-side persistence in v1 |
| URL-encoded filter state | Shareable demo links: "look at this conversation list" | S | Every filter change updates `?status=active&agent=returns` |
| Per-row inline preview on hover (last 2 messages) | "Sneak peek" without clicking through | M | Tooltip card or expanding row |
| Conversation tags / badges (auto-derived: `escalation`, `tool-heavy`, `long`) | Visual scanning aid | M | Computed in query, not stored |

#### Anti-Features (Conversations List)

| Anti-Feature | Why Avoid |
|--------------|-----------|
| Bulk actions (delete many, export many) | We have no real moderation flow; bulk anything implies workflow that v1 doesn't have |
| Assigning conversations to admins | No human-handoff in v1 — there's no admin to assign to |
| Custom column configuration (show/hide columns, reorder) | Demo-flavour padding; clients fork and customise their own |
| Real-time row insertion (new conversations pop into the list live) | Sounds cool, adds WebSocket scope outside sanctioned use; refresh + auto-poll is fine |
| Conversation tagging by admin (manual labels) | Implies a workflow we don't have; defer to v2 |

### 3b. Conversation Detail Page

Per [PatternFly Primary-Detail pattern](https://www.patternfly.org/patterns/primary-detail/design-guidelines/), the kickoff's own spec, and the convention in modern admin panels (Zendesk, Intercom, Webex AI Agent Studio): two columns — chat-history primary + info-card detail.

#### Table Stakes (Conversation Detail — Chat History, Left Card)

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Chat-bubble UI mimicking real chat (user left, AI right) | Kickoff-required | M | Hand-built component (cannot use ChatKit here — different mode: read-only historical viewer, expandable per-turn metadata, not live composer) |
| Expandable per-AI-turn metadata block — tool calls, tool args, tool latency, tool result preview, total turn latency, prompt + completion token usage | Kickoff-required | L | The single most demo-relevant component on the admin side. Spend disproportionate care on this. |
| Tool-call timeline within an AI turn (gantt-bar style) when multiple tools called | "Look — the AI called these 3 tools in parallel in 240ms" | M | Optional but high signal |
| Per-message timestamps | Standard | S | |
| Visual distinction for handoff events (small inline event in the chat: "Triage handed off to Returns Specialist") | Demo-required to showcase multi-agent | S | Render handoff events from the agent run as inline non-message rows |
| Tool-call status icon (success / error) | Standard | S | |
| Image / document attachments rendered inline | If user attached one, admin should see it | S | |
| Inter-message duration indicator ("23s pause before AI responded") | Optional but useful | S | |

#### Table Stakes (Conversation Detail — Info Card, Right)

Per kickoff spec and convention from modern AI-support admin panels:

| Field | Source | Notes |
|-------|--------|-------|
| User display name | From session start | |
| Started at | DB | Absolute + relative ("2 hours ago") |
| Last activity at | DB | Absolute + relative |
| Status (active / ended / errored) | DB | Coloured badge |
| Total messages | DB count | |
| Agents involved | Distinct list from turns | Badges, not text |
| Total tool calls | DB count | |
| Total tokens used (prompt + completion) | DB sum across turns | This is the per-conversation place where token usage IS exposed (kickoff §4.7 carve-out) |
| Conversation duration | Computed | |
| Models used | Distinct | "gpt-5", "gpt-5-mini" — interesting when admin has tweaked per-agent models |
| Avg turn latency | Computed | |
| Conversation ID | DB primary key | Copy-to-clipboard affordance |

**Do NOT include in v1:** Cost in dollars (carve-out from §4.7), CSAT/NPS, sentiment scores, audit log entries.

#### Live-Streaming Mode (Conversation Detail)

The single sanctioned WebSocket use case. UX patterns from [Smashing Magazine — streaming content](https://www.smashingmagazine.com/2026/04/designing-stable-interfaces-streaming-content/) and [intuitive scrolling for chat streaming](https://tuffstuff9.hashnode.dev/intuitive-scrolling-for-chatbot-message-streaming):

| Feature | Why | Complexity | Notes |
|---------|-----|------------|-------|
| "LIVE" pulse badge in header when conversation is active and WS is connected | Says "this is real time, not stale" | S | Coloured dot + animated pulse |
| Auto-scroll while at-bottom; suspend when user scrolls up | The standard "follow tail" pattern (Slack, Discord, GitHub Actions logs) | M | IntersectionObserver on a bottom anchor element — proven implementation |
| "Jump to latest ↓" floating button when auto-scroll is suspended | Universal pattern | S | |
| Toggle Live ↔ Static | Lets admin pin a moment without WS noise. Also fallback when conversation has ended (no live mode possible). | S | Just tears down/sets up the WS subscription |
| Live indicator on the new-message animation (subtle slide-in) | Polish | S | CSS keyframe |

**Anti-pattern:** Force-scrolling the user out of an earlier message because new content arrived. Auto-scroll only at-bottom.

#### Differentiators (Conversation Detail)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Per-turn metadata is collapsed by default but reveals on click — clean by default, deep-dive when needed | The demo story: "by default it's a clean chat view; click any AI message and you see exactly what tools it called and how long they took" — this is *the* moment of the admin walkthrough | S | Already in kickoff spec; just emphasise polish |
| "Replay this turn" / "Re-run with different model" affordance per AI turn | Genuinely useful for demos and per-client tuning ("watch what happens with GPT-5-mini vs flagship") | L | Stretch goal; defer to v1.x if time-pressured |
| Export conversation as JSON or markdown | Light moderation/handoff need without full ticketing | S | Single button |
| Copy any tool-call payload (request / response) | Engineering audience loves this | S | "Copy JSON" button on the metadata block |
| Highlight slow turns or errored turns visually in the chat history | Quick visual scan for problems | S | Coloured left-border on the message bubble |

#### Anti-Features (Conversation Detail)

| Anti-Feature | Why Avoid |
|--------------|-----------|
| Admin-side reply-as-AI / takeover composer | Human-handoff explicitly out of v1 |
| Conversation tagging / categorisation | No workflow, no place where tags get used |
| Annotate AI responses for fine-tuning datasets | Out of scope; would imply a labelling pipeline |
| Edit conversation history | Destructive, no clear use case in v1 |
| Multi-conversation comparison view | Premature; build single-conversation polish first |

---

## Area 4 — Admin Panel: Agents Settings

Per kickoff: "table of agents; clicking opens an edit form to change at minimum **model** and **prompt instructions**."

### Table Stakes (Agents List)

| Column | Why | Notes |
|--------|-----|-------|
| Name | Identification | "Triage", "Order Lookup", "Catalog Q&A", "Returns/Cancel" |
| Role / Description | One-line summary | "Routes incoming messages to specialists" |
| Model | Currently configured | "gpt-5", "gpt-5-mini" — badge |
| Tools available | Count or chip list | "5 tools" or chips |
| Last edited at + by | Standard audit hint | "2h ago by admin@demo.com" |
| Status | active / draft | If we add drafts (see differentiators) |
| Conversations handled (last 7d) | Activity signal | Numeric |
| Avg turn latency (last 7d) | Performance signal | Numeric ms |

### Table Stakes (Agent Edit Form)

Aligning with kickoff minimum + [LLM-settings conventions](https://www.promptingguide.ai/introduction/settings) + [agent best practices](https://www.arthur.ai/blog/best-practices-for-building-agents):

| Field | Why | Complexity | Notes |
|-------|-----|------------|-------|
| **Model** (dropdown of allowed GPT-5 family) | Kickoff-required minimum | S | List of available models loaded from backend; default is the kickoff default |
| **Instructions / system prompt** (multi-line, monospace, big) | Kickoff-required minimum | S | Use a code-style editor (e.g. CodeMirror with markdown) — far better than a `<textarea>` for prompt engineering |
| **Tool allowlist** (multi-select against the registered tool catalogue) | Conventional; matches Agents SDK's per-agent tool config | M | Checkboxes; show tool description on hover |
| **Handoff config** (which other agents this agent can hand off to) | Critical for multi-agent setup; idiomatic per Agents SDK | M | Triage agent will have many; specialists typically only hand back to triage. UI: multi-select of other agents. |
| **Temperature** (slider 0-2, default 0.7) | LLM-tuning convention | S | OpenAI Agents SDK accepts this directly |
| **Max output tokens** (number input, optional) | Convention; some agents (e.g. Returns) want short outputs | S | Optional; empty = model default |
| **Top-P** (slider, advanced section) | Convention but rarely tuned in production | S | Hide under "Advanced" disclosure |
| **Save / Cancel** with dirty-state guard | Universal | S | "Discard unsaved changes?" modal |
| **Validation** — instructions max length, model required, at least one tool selected (for non-triage), at least one valid handoff target (for triage) | Polish marker | S | Inline field errors |
| **"Reset to default"** | Lets demo recover from a botched edit live | S | |

### Differentiators (Agents Settings)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| **Test prompt panel** — paste a user message, click "Test", see the agent's response inline (ephemeral, doesn't save a conversation) | Single most demo-relevant differentiator: "let me show you what happens when I tweak the Returns agent's prompt — *click* — see, it's now more empathetic." Also genuinely useful when forking. | M-L | Use Agents SDK directly; bypass ChatKit; render result in a side panel |
| **Version history** — last N saved versions of instructions, with revert | Convention from prompt-management products (Langfuse, PromptLayer); easy to demo "see, we can roll back" | M | Append-only `agent_versions` table; UI shows diff between current and selected past version |
| **Prompt diff view** — side-by-side or inline diff between current and saved versions | Engineering audience loves diff views | M | Use `diff-match-patch` or similar |
| **Markdown / template-variable highlighting in instructions editor** | Visible polish on the most-edited field | S | CodeMirror with markdown mode |
| **Tool catalogue browser** — clickable tool names show description, input schema, output schema in a side drawer | Helps the admin understand what each tool does without reading code; aligns with "scaffold for forking" — clients use this to grok what's available | M | Read schemas from the tool registrations |
| **Agent diagram / topology view** — tiny graph showing triage → 3 specialists, with handoff edges | Killer 5-second visual for the demo. Lets the prospect see the multi-agent architecture instantly. | M | A simple SVG/React Flow rendering of the agent graph from the configured handoffs |

### Anti-Features (Agents Settings)

| Anti-Feature | Why Avoid |
|--------------|-----------|
| Full A/B test framework (assign % traffic to v1 vs v2 prompts) | High-engineering, low-demo-value at v1; v2 candidate. The "Test prompt" panel is the v1 substitute. |
| Audit log of every change | Out of scope per §4.7 |
| Approval workflows / draft-vs-published | No team workflow in v1 |
| Custom tool registration from the UI | Scaffold concern, not a runtime concern; tools are code |
| Importing / exporting agent configs as JSON | Cute but unnecessary; `git` already does this for the scaffold |
| Roles / permissions on who can edit which agent | Single seeded admin per kickoff — no permissioning |
| Forking / branching agents | Reads as enterprise feature; out of scope |
| Live RAG / knowledge-base management UI | Significant scope explosion; if knowledge bases enter the demo, they enter via a single tool not a UI surface |

---

## Area 5 — Dummy CRM (E-commerce)

Per kickoff: dummy CRM exists "purely to make the AI part of the demo complete." Data model should be designed around what the reference parser (`api_products_maslotom.py`) produces. Endpoints are NOT critical — what matters is they support a believable AI demo.

### Table Stakes (CRM Endpoints)

The endpoint set must let each subagent answer common questions plausibly. Mapped to the three specialists in `PROJECT.md`:

| Endpoint | Used By | Why |
|----------|---------|-----|
| `GET /catalog?q=...&category=...&page=...` | Catalog/Product Q&A | Search / browse |
| `GET /catalog/categories` | Catalog/Product Q&A | "What categories do you have?" |
| `GET /products/{id}` | Catalog/Product Q&A, Order Lookup | Detail lookup |
| `GET /products/{id}/availability` | Catalog/Product Q&A | "Is this in stock?" |
| `POST /orders` | (Out of scope for chat — orders are pre-seeded; no purchase flow in chat) | Used only by seed script |
| `GET /orders/{id}` | Order Lookup | "Where's my order #1234?" |
| `GET /orders?user_name=...` | Order Lookup | "What are all my orders?" |
| `GET /orders/{id}/tracking` | Order Lookup | "Where is it now?" |
| `POST /orders/{id}/cancel` | Returns/Cancel | "I want to cancel" |
| `POST /returns` | Returns/Cancel | "I want to return" |
| `GET /returns/{id}` | Returns/Cancel | "Status of my return" |
| `GET /faqs?topic=...` | Returns/Cancel, Catalog Q&A | Returns policy, shipping policy lookups (avoids hallucinated policies — see anti-features in chat) |

### What Makes the AI's Behaviour Feel Sophisticated

| Behaviour-Enabling Feature | Why | Complexity |
|---------------------------|-----|------------|
| Realistic product data (real-looking titles, descriptions, images, prices, multiple categories) — sourced via the reference parser | Differentiates from generic "Test Product 1" demos; viewer immediately registers it as believable | M (data work, not API work) |
| Latency realism (each endpoint sleeps a small random amount, e.g. 50-200ms) | Makes the streaming "Searching catalog…" indicators meaningful | S |
| Stable seed data (same demo run produces the same demo answers) | Sales engineers can rehearse the demo | S |
| Pre-seeded orders, returns, tracking events for the demo persona "Anton" | Deterministic story: "Show me order #1001 — it's in transit." | M |
| Pagination and filtering on `/catalog` so the AI can "narrow down" | Shows multi-step tool use: "Searched 142 results, filtered to category=shoes, found 12, showing top 3" | S |
| Returns policy / shipping policy as a `/faqs` endpoint (not hallucinated) | The single most important anti-hallucination move (see [Yuma research](https://yuma.ai/blogs/ai-hallucinations-in-customer-service-why-quality-control-architecture-matters)): the agent's policy answers come from a real source | M (content work) |
| Slight failure injection toggle (env var) — "occasionally one endpoint returns 503" | Shows resilience: the AI gracefully reports the issue rather than hallucinating | S |

### Differentiators (CRM)

| Feature | Value Proposition | Complexity |
|---------|-------------------|------------|
| Per-product image URLs that actually resolve (use a CDN or seeded local images) | Lets the user-FE chat render real product cards via ChatKit widgets | M |
| Order status that progresses on a timeline ("placed → packed → shipped → out_for_delivery → delivered" with realistic timestamps) | Demoable: "let me check again — it's now 'out for delivery'" | M |
| `GET /products/{id}/related` | Lets the AI upsell: "Customers also viewed…" — shows AI doing complex multi-tool composition | S |
| OpenAPI spec (FastAPI gives this for free) browsable at `/docs` | Helps the team forking the scaffold understand what's available | None — FastAPI default |

### Anti-Features (CRM)

| Anti-Feature | Why Avoid |
|--------------|-----------|
| Real authentication on CRM endpoints | Demo CRM is internal-only; backend → CRM is trusted |
| Webhooks / event streams from CRM | Out of scope; AI uses request/response tools only |
| Admin UI for the CRM itself | We already have an admin panel for the AI; CRM is a black box |
| Inventory management, stock decrements, real cart logic | All overkill for a demo CRM that gets thrown away |
| Multi-currency / i18n | YAGNI for a single-tenant English demo |
| Recommendations engine / ML scoring | The AI is the intelligence layer; CRM is dumb data |

---

## Area 6 — Multi-Agent AI Behaviour

Per kickoff: triage + 3 specialists (Order Lookup / Catalog & Product Q&A / Returns & Cancel), kept simple and idiomatic. Verified against [OpenAI Agents SDK handoffs guide](https://openai.github.io/openai-agents-python/handoffs/), [orchestration guide](https://developers.openai.com/api/docs/guides/agents/orchestration), and [agent orchestration patterns](https://team400.ai/blog/2026-04-openai-agent-orchestration-handoffs-guide).

### Table Stakes (Behaviour)

| Behaviour | Why | Complexity | Notes |
|-----------|-----|------------|-------|
| Triage agent classifies and hands off using the SDK's native `handoff()` | Idiomatic; OpenAI's recommended pattern for customer-service triage | S | One handoff per destination |
| Each specialist owns its domain prompt + tool subset | Best practice from OpenAI's [agent guide](https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/): "narrow job per specialist" | S | |
| Specialists can hand back to triage (or to another specialist) on out-of-scope queries | Prevents getting stuck in the wrong specialist | S | E.g., user starts asking about returns mid-conversation while talking to Catalog → Catalog hands back to Triage which routes to Returns |
| Per-conversation session memory via Agents SDK `Session` | Idiomatic, [OpenAI cookbook recommendation](https://cookbook.openai.com/examples/agents_sdk/session_memory) | S | The SDK handles context-window management |
| Parallel tool calls when independent | The SDK supports this via `asyncio.gather`; ChatKit displays them well | M | E.g., "What's my order status and is the gym shoe in stock?" → both tools fire concurrently |
| Structured outputs for handoff metadata | "I'm handing off because: returns request, order_id 1234" — visible in admin and useful for routing | S | Use `input_type` on handoffs |
| Progress events from tool calls (`ProgressUpdateEvent`) | Drives the "Searching catalog…" indicators in user FE; aligns with kickoff's polish bar | S | |

### Differentiators (Behaviour)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Soft policy guardrails: "If you're not 100% sure, say 'I don't know — let me check' rather than guessing" | Industry-recognised anti-hallucination pattern — directly cited by [Yuma](https://yuma.ai/blogs/ai-hallucinations-in-customer-service-why-quality-control-architecture-matters), [Genesys](https://www.genesys.com/article/ai-hallucination-why-it-happens-and-how-to-prevent-it-in-the-age-of-agentic-ai). Demoable: "even when I ask a vague question, the AI doesn't make things up" | S | Bake into each specialist's instructions |
| Default per-agent models tuned for cost: triage on `gpt-5-mini`, specialists on `gpt-5` | Demo-friendly: "we use the right model for the right job — fast routing, smart specialists" | S | Default config; admin can override |
| Conversation summary memory: when conversation gets long, summarise older turns | Practical for demo (long demo conversations don't degrade) | M | Cookbook pattern; can be deferred to v1.x |
| Tool error handling pattern: tools wrap exceptions in a structured `ToolError` and the agent decides "report to user" vs "retry" | Resilience demo: "watch what happens when the CRM returns an error" | M | |

### Anti-Features (Behaviour)

| Anti-Feature | Why Avoid |
|--------------|-----------|
| 5+ specialists | Kickoff: pinned to 3. Each new specialist multiplies surface area without proportional demo value |
| Manager-pattern (agents-as-tools) instead of handoffs | Handoff is the right pattern for customer-support triage per OpenAI's own guide; manager pattern is for "manager calls specialist for a subtask, manager replies." Don't mix. |
| Agent self-modification / autonomous re-prompting | Adds complexity, behavioural unpredictability, and audit-trail concerns we're not equipped for |
| Long-term cross-conversation memory | Not in scope; per-conversation memory only |
| RAG against a vector DB | Adds infra (vector store, embedding pipeline, ingestion) for unclear demo value. The dummy CRM already provides facts. |
| Custom guardrails framework (NeMo Guardrails-style) | Overkill for single-tenant demo; instructions-level guardrails are enough |
| Voice-mode (Realtime API) | Out of scope per kickoff |
| Streaming function arguments (`tool_call_delta`) special handling in admin metadata | ChatKit / Agents SDK already handle this; just persist final tool args on completion |

---

## Area 7 — Cross-Cutting Polish (Demo-Sharpening Layer)

These aren't features per se; they're a polish budget the project should set aside time for. Without them, individual features feel competent but the demo feels generic.

### Differentiators (Cross-cutting Polish)

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Cohesive accent colour + minimal gradient on key surfaces (sidebar header, primary buttons, KPI tiles) | Translates kickoff's "lively, not formal" into a visible, consistent brand | S | One accent colour token in Tailwind config; gradients applied via existing classes |
| Hover states everywhere (rows, buttons, cards) — soft shadow, slight scale, accent border | The single most impactful "polish" investment per dollar | S | TailAdmin already has these; don't disable them |
| Page-transition fade / slide animations | Reduces "page jumped" feeling | S | Tailwind `transition-opacity` or Framer Motion |
| Subtle loading skeletons on every async surface (lists, cards, charts) | Modern apps' default; absence is jarring | S each | Tailwind `animate-pulse` |
| Empty states with illustrations + helpful next-action text | Polish marker; first-impression-shaping for clients trying things mid-demo | S | A small illustration set is enough |
| Toast notifications for save / error / live events | Standard | S | Pick one library (sonner / react-hot-toast) |
| Keyboard shortcuts on the admin (e.g. `/` focuses search, `g d` goes to dashboard) | Subtle, engineering-audience-pleasing | S | Use a small library (`react-hotkeys-hook`) |
| Responsive layout that genuinely works on mobile (sidebar collapses, tables become stacked cards) | Kickoff requires this and most "responsive" admin templates fail at it | M | Test on viewport widths 375 / 768 / 1280 |
| Typography hierarchy with one display font + one body font, consistent spacing scale | Foundational; if this is bad, everything looks bad | S | Tailwind's defaults + Inter / Geist for body |
| Dark mode | Modern admin standard; TailAdmin includes it | S | Make sure it actually works with the chart library |
| Polished login screen for admin (subtle gradient, big logo, single CTA) | First thing the prospect sees | S | |
| Polished login screen for user (single name input, friendly copy, accent gradient) | First thing the user sees in the demo | S | |
| "Demo data" seed loaded on first run with realistic, story-ready conversations | Eliminates "empty admin panel" first-impression for sales engineers | M | Seed script run via Makefile target |
| Grafana dashboard polish — pre-built panels for the same metric set as the admin dashboard, plus per-service uptime/error-rate panels | Per kickoff: "polished enough to be part of the demo." Sells the engineering audience on the observability story. | M | One dashboard JSON in the repo, autoloaded |

### Demo-Story-Aligned Behaviours (Specific to "Lively, Not Formal")

| Touch | Where | Notes |
|-------|-------|-------|
| Send-button has a subtle accent-coloured glow on focus | User FE | Pure CSS |
| KPI tiles' delta arrows are coloured (green ↑ / red ↓) and animate-in on first render | Admin Dashboard | Framer Motion or pure CSS |
| Conversation row hover lifts the row by 1-2px with a subtle accent left-border | Admin Conversations | Tailwind `hover:` variants |
| The "LIVE" badge gently pulses | Admin Conversation Detail | CSS keyframe |
| Agent topology graph has subtle hand-drawn-feel on edges (or uses React Flow's default) | Admin Agents | React Flow handles this |
| Page header uses a gentle horizontal accent gradient line under the title | All admin pages | Tailwind `bg-gradient-to-r` |

### Anti-Features (Polish)

| Anti-Feature | Why Avoid |
|--------------|-----------|
| Heavy animations everywhere (page-load spinners, full-page transitions) | Looks dated; polish is restraint |
| Custom-designed icon set | Lucide / Heroicons covers everything; designing icons is a sinkhole |
| Dark mode AND multiple themes AND brand customisation | One light + one dark + one accent colour is enough |
| Sound effects on interactions | Demo-killer in any room with people; opt-out at minimum |
| Confetti / celebration animations | Does not fit "customer support" tone |
| Marketing-style hero sections / testimonials inside the admin | Wrong product; this is an ops console |

---

## Feature Dependencies

```
[Postgres turn/tool/token persistence]
     └──required-by──> [Admin Conversation Detail metadata]
     └──required-by──> [All Admin Dashboard widgets]
     └──required-by──> [Conversations list table]
     └──required-by──> [Live streaming WS]
     └──required-by──> [Grafana dashboards]

[ChatKit Store backed by Postgres]
     └──required-by──> [User FE message persistence]
     └──required-by──> [Admin live streaming WS]

[Agent run produces handoff + tool-call events to DB]
     └──required-by──> [Conversation Detail expandable per-AI-turn metadata]
     └──required-by──> [Tool usage breakdown chart]
     └──required-by──> [Inline handoff indicators in user FE chat]

[WebSocket subscription per-conversation]
     └──required-by──> [Live streaming detail page]
     └──enhances──> [Admin Conversation Detail "LIVE" badge]
     └──conflicts──with──> [Real-time row insertion in conversations list]   <-- DON'T do this; keep WS scoped

[Time-range picker + granularity toggle component]
     └──required-by──> [All Admin Dashboard time-series widgets]

[Period-over-period comparison]
     └──requires──> [Time-range picker]

[Click-through from Tool Usage chart to Conversations list]
     └──requires──> [URL-encoded filter state on Conversations list]

[Agent edit form save]
     └──enhances──> [Version history]
     └──enhances──> [Test prompt panel]

[Multi-agent handoff topology configured per agent]
     └──required-by──> [Agent topology graph differentiator]
     └──required-by──> [Inline handoff indicators in chat]

[Dummy CRM `/faqs` endpoint with returns/shipping policies]
     └──prevents──> [Returns agent hallucinating policies]   <-- table-stakes guardrail

[Dummy CRM stable seed data]
     └──required-by──> [Repeatable demo runs]
     └──required-by──> [Sales-engineer-rehearsable demo path]
```

### Dependency Notes

- **Postgres persistence is the foundational dependency.** Conversation observability, the entire admin panel, and Grafana all hang off it. ChatKit treated as transport per kickoff §5.
- **WebSocket scope must NOT proliferate beyond the conversation-detail live stream.** Multiple research sources flag this as common drift; the kickoff explicitly scopes it.
- **The dummy CRM `/faqs` endpoint is non-negotiable** — without it, the Returns agent will hallucinate refund windows. Cheapest hallucination guardrail in the project.
- **Per-agent token usage MUST be persisted** even though we don't show a cost dashboard, because the per-conversation info card requires it (kickoff carve-out).
- **Time-range picker is a shared component** — the dashboard, conversations list, and (eventually) any other date-scoped surface all consume the same component; build once.

---

## MVP Definition (v1 = the demo deliverable)

### Launch With (v1)

User Frontend:
- [ ] Pre-chat name screen
- [ ] ChatKit-default chat (streaming, retry, regenerate, copy, attachments, typing indicator, persistence — all built-in)
- [ ] Themed accent colour + light/dark
- [ ] Empty-state with 3-4 example prompts
- [ ] Inline handoff indicator when triage hands off
- [ ] Order/return result rendered as ChatKit widget (card)

Admin Login:
- [ ] JWT login screen, polished

Admin Dashboard:
- [ ] KPI tiles row (5-6 tiles, with period-over-period delta)
- [ ] Volume-over-time line chart
- [ ] Latency p50/p95 overlay chart
- [ ] Tool-usage horizontal bar chart (clickable)
- [ ] Duration distribution chart
- [ ] Time-range picker + granularity toggle
- [ ] Auto-refresh toggle

Admin Conversations List:
- [ ] Table with required columns
- [ ] Quick filters (status, agent, date, has-tool-calls, search)
- [ ] Active-filter chips
- [ ] URL-encoded filter state
- [ ] Empty / loading / error states

Admin Conversation Detail:
- [ ] Two-column layout (chat history + info card)
- [ ] Chat-bubble UI with handoff event indicators
- [ ] Expandable per-AI-turn metadata (tool calls, args, latencies, token usage)
- [ ] Info card (name, started, last activity, status, totals, agents, models, tokens, duration)
- [ ] Live mode: WS subscription, LIVE pulse badge, auto-scroll-at-bottom + jump-to-latest, Live↔Static toggle
- [ ] Export conversation as JSON

Admin Agents Settings:
- [ ] Agents list table with required columns
- [ ] Edit form: model, instructions (CodeMirror), tool allowlist, handoff config, temperature, max tokens, top-P (advanced)
- [ ] Validation, dirty-state guard, reset-to-default
- [ ] Agent topology graph
- [ ] Test prompt panel (single-shot, ephemeral)

Dummy CRM:
- [ ] Catalog endpoints (list, search, categories, detail, availability, related)
- [ ] Order endpoints (list-by-user, get, tracking, cancel)
- [ ] Returns endpoints (create, get)
- [ ] FAQs endpoint (returns/shipping policies as content)
- [ ] OpenAPI docs at `/docs` (FastAPI default)
- [ ] Realistic seeded data parsed via the reference parser pattern
- [ ] Latency injection (50-200ms)
- [ ] Stable seed for repeatable demos

Multi-agent AI:
- [ ] Triage + 3 specialists (Order Lookup, Catalog Q&A, Returns/Cancel)
- [ ] Native Agents SDK handoffs with structured input metadata
- [ ] Per-agent tool subsets
- [ ] Per-conversation Session memory
- [ ] Parallel tool calls when independent
- [ ] Anti-hallucination soft guardrail in instructions ("don't guess; if unclear, say so")
- [ ] Triage on `gpt-5-mini`, specialists on flagship `gpt-5` by default

Cross-cutting polish:
- [ ] Cohesive accent colour + Tailwind tokens
- [ ] Hover states + transitions everywhere
- [ ] Skeleton loaders + empty states
- [ ] Toast notifications
- [ ] Responsive layout (mobile + desktop)
- [ ] Dark mode
- [ ] Demo-data seed loaded by Makefile target
- [ ] Grafana dashboard with same metric set + service health

### Add After Validation (v1.x)

- [ ] "Replay this turn" / re-run-with-different-model on conversation detail (high-value but high-effort)
- [ ] Saved filter presets on conversations list
- [ ] Per-row inline message preview on conversations list
- [ ] Conversation summary memory for long conversations
- [ ] Suggested follow-up chips after AI turns in user FE
- [ ] Prompt diff view in agent version history
- [ ] Markdown / template-variable highlighting in instructions editor
- [ ] Tool catalogue browser drawer
- [ ] Slight failure injection in CRM (env-toggled)
- [ ] Keyboard shortcuts in admin

### Future Consideration (v2+)

- [ ] Human handoff / takeover (deferred per kickoff)
- [ ] CSAT / NPS / sentiment scoring (out of scope)
- [ ] Cost/token-spend dashboard widgets (out of scope per §4.7)
- [ ] Audit log of admin changes (out of scope per §4.7)
- [ ] Multi-tenancy (per-client fork concern)
- [ ] Voice / audio modalities (out of scope)
- [ ] Real CRM integrations (per-client fork concern)
- [ ] CI/CD (deferred per kickoff)
- [ ] Full A/B test framework (Test prompt panel is the v1 substitute)
- [ ] Long-term cross-conversation memory
- [ ] RAG / vector-store knowledge bases
- [ ] User accounts / OAuth on the user FE
- [ ] Conversation tagging / categorisation by admins

---

## Feature Prioritisation Matrix

| Feature | Demo Value | Implementation Cost | Priority |
|---------|-----------|---------------------|----------|
| ChatKit defaults working end-to-end (streaming, retry, attachments, persistence) | HIGH | LOW (built-in, just plumb Store) | P1 |
| Pre-chat name screen | HIGH | LOW | P1 |
| Postgres persistence of turns / tool-calls / tokens | HIGH | MEDIUM | P1 (foundational) |
| KPI tile row with period-over-period | HIGH | MEDIUM | P1 |
| Latency p50/p95 chart | HIGH | MEDIUM | P1 |
| Tool-usage breakdown chart | HIGH | LOW | P1 |
| Volume-over-time chart | HIGH | LOW | P1 |
| Conversations list with filters | HIGH | MEDIUM | P1 |
| Conversation detail two-column with expandable per-turn metadata | HIGH | HIGH | P1 (the demo's centerpiece) |
| Live streaming with auto-scroll + LIVE badge | HIGH | MEDIUM | P1 |
| Agent edit form (model + instructions + tools + handoffs + temperature) | HIGH | MEDIUM | P1 |
| Test prompt panel on agent edit | HIGH | MEDIUM-HIGH | P1 |
| Agent topology graph | HIGH | MEDIUM | P1 |
| Dummy CRM endpoint set | HIGH | MEDIUM | P1 |
| FAQ endpoint with policies (anti-hallucination) | HIGH | LOW | P1 |
| Stable seeded demo data | HIGH | MEDIUM | P1 |
| Anti-hallucination instruction in agents | HIGH | LOW | P1 |
| Cohesive accent colour + hover states + skeletons | HIGH | LOW | P1 |
| Responsive mobile layout | MEDIUM | MEDIUM | P1 (kickoff-required) |
| Grafana dashboard parity | MEDIUM-HIGH | MEDIUM | P1 |
| Click-through tool-usage → filtered conversations | MEDIUM | LOW | P1 |
| Inline handoff indicator in user-FE chat | MEDIUM-HIGH | LOW | P1 |
| URL-encoded filter state | MEDIUM | LOW | P1 |
| Dark mode | MEDIUM | LOW | P1 |
| Suggested follow-up chips | MEDIUM | MEDIUM | P2 |
| Saved filter presets | LOW | LOW | P2 |
| Prompt version history with diff | MEDIUM | MEDIUM | P2 |
| Conversation export as JSON | LOW | LOW | P2 |
| Tool catalogue browser drawer | LOW | MEDIUM | P2 |
| "Replay this turn with different model" | HIGH (if it works) | HIGH | P2 |
| Keyboard shortcuts | LOW | LOW | P3 |
| Failure injection toggle | LOW | LOW | P3 |
| Cost dashboards | n/a | n/a | OUT OF SCOPE (kickoff §4.7) |
| Human handoff | n/a | n/a | OUT OF SCOPE |
| Voice mode | n/a | n/a | OUT OF SCOPE |
| Multi-tenancy | n/a | n/a | OUT OF SCOPE |

**Priority key:**
- **P1**: Must have for the demo to be credible end-to-end and in the v1 scope set by kickoff
- **P2**: Should have if time allows; raises polish ceiling
- **P3**: Nice to have; defer freely if pressed

---

## Competitor / Reference Feature Cross-Check

| Feature | Reference (open / dashboard) | Reference (admin/observability) | Our Approach |
|---------|------------------------------|---------------------------------|--------------|
| Chat UI features | OpenAI ChatKit defaults | — | Use ChatKit defaults as-is, theme only |
| Multi-agent topology | OpenAI Agents SDK examples (cookbook orchestration) | — | Idiomatic SDK handoffs, no wrapping |
| Dashboard layout | TailAdmin Analytics / SaaS variants | Datadog / Grafana | TailAdmin-based, opinionated single layout, locked metric set |
| Conversation list filters | PatternFly filter design + Eleken SaaS filter patterns | Zendesk Explore / Intercom Inbox conventions | Quick filters + chips + URL state |
| Conversation detail (primary-detail) | PatternFly drawer pattern | Zendesk / Intercom side panel | Two-column, kickoff-spec |
| Agent edit form | OpenAI Playground LLM settings panel + Langfuse / PromptLayer prompt management | OpenAI Agent Builder | Form with model + instructions + tools + handoffs + temperature; CodeMirror; Test panel; version history |
| Live streaming UX | Slack / Discord / GitHub Actions log "follow tail" | — | Auto-scroll-at-bottom + jump-to-latest + LIVE badge |
| Tool-call visualisation | OpenAI Agents SDK tracing / advanced ChatKit samples | Langfuse traces / Arize Phoenix | Per-turn metadata expansion in admin; native progress events in user FE |
| Demo CRM | DummyJSON / FakeStoreAPI patterns | — | FastAPI service designed around the reference parser's data shape |
| Visual polish | TailAdmin defaults + accent gradient | Vercel admin patterns | Lean on TailAdmin, accent-colour + tasteful gradient + hover states |
| Anti-hallucination | Yuma / Genesys / Siena best practices | — | Soft guardrail in instructions + FAQ endpoint as ground truth |

---

## Sources

### ChatKit / Agents SDK (HIGH confidence — official OpenAI sources)

- [ChatKit guide — OpenAI Developers](https://developers.openai.com/api/docs/guides/chatkit)
- [Advanced integrations with ChatKit](https://platform.openai.com/docs/guides/custom-chatkit)
- [ChatKit.js](https://openai.github.io/chatkit-js/)
- [chatkit-js GitHub](https://github.com/openai/chatkit-js)
- [openai-chatkit-starter-app](https://github.com/openai/openai-chatkit-starter-app)
- [openai-chatkit-advanced-samples](https://github.com/openai/openai-chatkit-advanced-samples)
- [chatkit-python concepts: Thread stream events](https://openai.github.io/chatkit-python/concepts/thread-stream-events/)
- [chatkit-python: Storage Interfaces](https://deepwiki.com/openai/chatkit-python/3.2-storage-interfaces)
- [OpenAI Agents SDK — Handoffs](https://openai.github.io/openai-agents-python/handoffs/)
- [OpenAI Agents SDK — Multi-agent orchestration](https://openai.github.io/openai-agents-python/multi_agent/)
- [Agents SDK orchestration guide](https://developers.openai.com/api/docs/guides/agents/orchestration)
- [Agents — A practical guide](https://openai.com/business/guides-and-resources/a-practical-guide-to-building-ai-agents/)
- [OpenAI Cookbook — Orchestrating Agents: Routines and Handoffs](https://cookbook.openai.com/examples/orchestrating_agents)
- [OpenAI Cookbook — Short-term memory with sessions](https://cookbook.openai.com/examples/agents_sdk/session_memory)

### Admin / Dashboard / Filter UX (MEDIUM-HIGH confidence)

- [PatternFly — Filters design guidelines](https://www.patternfly.org/patterns/filters/design-guidelines/)
- [PatternFly — Primary-Detail design guidelines](https://www.patternfly.org/patterns/primary-detail/design-guidelines/)
- [PatternFly — Drawer design guidelines](https://www.patternfly.org/components/drawer/design-guidelines/)
- [Eleken — Filter UX/UI for SaaS](https://www.eleken.co/blog-posts/filter-ux-and-ui-for-saas)
- [Smart Interface Design — Complex filters UX](https://smart-interface-design-patterns.com/articles/complex-filtering/)
- [Smashing Magazine — Designing stable interfaces for streaming content](https://www.smashingmagazine.com/2026/04/designing-stable-interfaces-streaming-content/)
- [Intuitive scrolling for chatbot message streaming](https://tuffstuff9.hashnode.dev/intuitive-scrolling-for-chatbot-message-streaming)
- [TailAdmin — React dashboard template](https://tailadmin.com/react)
- [P50 vs P95 vs P99 latency explained](https://oneuptime.com/blog/post/2025-09-15-p50-vs-p95-vs-p99-latency-percentiles/view)
- [InetSoft — Chart time-period comparisons](https://www.inetsoft.com/info/chart-time-period-comparisons/)
- [Kaltura — Analytics date-picker and time-period comparisons](https://knowledge.kaltura.com/help/analytics-date-picker-and-time-period-comparisons)

### Customer-Support AI / Anti-Hallucination (MEDIUM confidence — multi-source agreement)

- [Yuma AI — AI hallucinations in customer service: why QC architecture matters](https://yuma.ai/blogs/ai-hallucinations-in-customer-service-why-quality-control-architecture-matters)
- [Genesys — AI hallucination prevention in CX](https://www.genesys.com/article/ai-hallucination-why-it-happens-and-how-to-prevent-it-in-the-age-of-agentic-ai)
- [Gorgias — AI hallucinations and prevention](https://www.gorgias.com/blog/ai-hallucinations)
- [Siena AI — Preventing hallucinations](https://www.siena.cx/blog/preventing-ai-hallucinations-in-customer-support-a-practical-approach)
- [Inkeep — AI B2B customer support 2026](https://inkeep.com/blog/ai-b2b-customer-support-platforms-2026)
- [Assembled — Best AI chat agents 2026](https://www.assembled.com/blog/ai-chat-agents-customer-support)

### Visual Polish / Demo / Anti-Patterns (MEDIUM confidence — taste-driven, multiple sources)

- [PixelFreeStudio — Micro-interactions for AI-driven interfaces](https://blog.pixelfreestudio.com/how-to-design-micro-interactions-for-ai-driven-interfaces/)
- [Lazarev — Chatbot UI examples done right](https://www.lazarev.agency/articles/chatbot-ui-examples)
- [HatchWorks — Agent UX patterns: chat-first fails](https://hatchworks.com/blog/ai-agents/agent-ux-patterns/)
- [NeuroNUX — UX for conversational AI](https://www.neuronux.com/post/ux-design-for-conversational-ai-and-chatbots)
- [Smart Interface Design — Complex filtering](https://smart-interface-design-patterns.com/articles/complex-filtering/)

### Dummy CRM References (MEDIUM confidence)

- [DummyJSON — Products / Carts](https://dummyjson.com/docs/products)
- [FakeStoreAPI](https://fakestoreapi.com/)
- [Mockoon — E-commerce mocks](https://mockoon.com/mock-samples/category/ecommerce/)

### Observability / Grafana (MEDIUM confidence)

- [Grafana — AI observability for agents](https://grafana.com/blog/ai-observability-for-agents-in-grafana-cloud/)
- [Grafana — Tempo service-graph metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/service_graphs/metrics-queries/)

### Prompt Management / A/B (MEDIUM confidence — for differentiator and "what we are NOT building" justification)

- [Langfuse — A/B testing prompts](https://langfuse.com/docs/prompt-management/features/a-b-testing)
- [Arthur — Best practices for building agents (prompt management)](https://www.arthur.ai/blog/best-practices-for-building-agents-part-2-prompt-management)

---
*Feature research for: AI-powered customer-support scaffold + sales demo*
*Researched: 2026-05-01*
