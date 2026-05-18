# AgentKit Scaffold — Demo Walkthrough

**Audience:** Sales engineer presenting to a prospective client
**Duration:** 3-5 minutes
**Prerequisites:** `make demo` complete, all containers healthy, `make seed` run (~55 conversations + CRM products live)

> **Demo persona:** Ukrainian mono-agent customer support (post-quick-260517-i8g).
> Commercial forks enable multi-agent handoff by reseeding `agent_configs` —
> the by-agent Grafana panels (Plan 02 D-03) populate automatically.

## Scene 1 — User side (~30s)

Open the user frontend at `http://localhost:5173`. The pre-chat screen asks
for a name (no email, no password — name is the entire identity surface in v1,
per Phase 7.3 UFE-02). Type `Оксана` and press Enter.

The ChatKit panel mounts. Tell the audience:

> This is OpenAI's ChatKit, self-hosted. No vendor-managed sessions — every
> write goes through Postgres. We forked the customer-support sample and
> added only the pre-chat name screen. The fork story stays clean.

## Scene 2 — Tool flow (~60s)

Type a message:

> Де мій останній заказ?
> *(Where is my last order?)*

The agent calls `get_order_status` (visible in admin Conversation Detail later)
and streams a response. Show the audience the response feels natural — no
Loading… spinner, just streamed tokens.

Now demonstrate a deviation:

> Скасуйте мій заказ ORD-9999.
> *(Cancel my order ORD-9999.)*

Order ORD-9999 doesn't exist. The agent calls `cancel_order`, the CRM returns
a 404-shape, and the agent responds gracefully: "На жаль, заказ ORD-9999 не
знайдено в системі." This is one of the planted outliers (seed index 4 per
`services/backend/app/seed/conversations.py`).

Tell the audience:

> That's the deviation test — non-existent order. The agent doesn't crash,
> doesn't hallucinate a tracking number. The CRM error path is handled in
> the function-tool signature (Phase 5 AI-04, concrete typed fields with
> `extra='forbid'`).

## Scene 3 — Admin panel (~30s)

Switch to the admin frontend at `http://localhost:5174`. Log in with
`admin@example.com` / the password from `.env`. The Conversations list opens —
55 seeded conversations across 30 days plus the two you just had.

Click the conversation containing Оксана's order question. The Conversation
Detail page shows:

- Left card: the chat history (user messages left, AI messages right)
- Right card: conversation metadata — start time, total messages, agents involved
- Click any AI message to expand its turn detail: tool calls with args + result
  + latency, per-turn timings, token usage (prompt + completion)

Tell the audience:

> Every turn the AI takes lands here as a normalised row. PersistRunHooks is
> the single observability seam (Phase 5 OBS-01). One swap to Redis pub/sub
> and this same surface scales horizontally — the interface is already
> defined (`app/pubsub/bus.py::ConversationBusProtocol`, Phase 6 D-39).

## Scene 4 — Grafana (~30s)

Open `make grafana` from the terminal. The dashboard opens at
`http://localhost:3000/dashboards`. Sign in with `admin` / the password from
`.env`. Open "AgentKit Overview." The 5 admin-mirror panels show 30 days
of seeded data:

- Volume by agent (single stripe today — Ukrainian mono-agent)
- Latency p50/p95 by agent
- Tool-usage breakdown by tool
- Duration / messages distribution
- KPI strip

Plus the ops row: per-service uptime, HTTP request rate by route, 4xx/5xx
rate, DB-pool gauge, AI-turn duration histogram.

Tell the audience:

> **Commercial forks enable multi-agent handoff via seeded `agent_configs`** —
> the by-agent stripes populate automatically. No JSON edits required.
> The dashboard JSON lives at `infra/grafana/dashboards/agentkit-overview.json`,
> committed alongside the provisioning YAML. Operators get reproducible
> observability with `make demo`.

## Scene 5 — Wrap (~30s)

Open `FORK_CHECKLIST.md` in the editor. Show the 6 sections:

1. Replace the dummy CRM
2. Rotate secrets
3. Wipe demo data
4. Adjust security and posture
5. Frontend re-fork (or pin) decisions
6. Grafana / ops dashboard

Tell the audience:

> That's one hour of work to go from demo to commercial deployment. The
> AI is OpenAI-native — no LangChain, no custom wrappers — so your team
> or our team plugs into commercial OpenAI engagements without ripping
> anything out.

---

**Demo-stop deviations** to walk through if time permits — see
`docs/DEMO-DEVIATIONS.md`. The first two (empty conversation list pre-seed,
CRM down during a tool call) are codified as Playwright E2E tests.

**Docker troubleshooting** — see `docs/DOCKER-TROUBLESHOOTING.md`.

**Layered LLM mocking** — see `docs/testing/llm-mocking.md` (offline `make test`
runs the full suite without external network).
