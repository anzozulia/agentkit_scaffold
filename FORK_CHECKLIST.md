# Fork Checklist

This file lists every change a commercial fork of AgentKit Scaffold must make. Walking
through it should take a fork operator under an hour for a typical engagement.

> **Phase 1 shipped this as a skeleton; Phase 8 (POL-05) finalised content alongside
> `docs/DEMO.md`.** All forks operating from this checklist apply the steps below
> top-to-bottom.

## 1. Replace the dummy CRM

The dummy CRM (`services/crm/`) exists to make the AI demo plausible. It is **designed
to be deleted** for commercial engagements where the client has a real CRM / ticketing
system / inventory API.

**Steps:**

- [ ] Delete `services/crm/` entirely.
- [ ] Delete the `crm:` block from `docker-compose.yml` and `docker-compose.override.yml`.
- [ ] Delete `make migrate-crm`, `make seed-crm`, `make test-crm`, `make lint-crm`,
      `make fmt-crm`, `make dev-crm` targets from the Makefile.
- [ ] In `services/backend/app/agents/tools/`, replace each `function_tool` definition
      pointing at `http://crm:8001/...` with the equivalent client API call:
      - `get_order_status` → client's order-status endpoint
      - `place_order` → client's order-create endpoint (or remove if read-only fork)
      - `cancel_order` → client's cancellation endpoint
      - `search_catalog` / `get_product` → client's catalog endpoint
      - `initiate_return` / `list_returnable_items` → client's returns endpoint
      - `get_faqs` → client's policy / KB endpoint
- [ ] Update `.env.example` to remove CRM-specific vars and add the client API
      base URL + auth.

## 2. Rotate secrets

The scaffold ships with explicit dev sentinels. Every one MUST be rotated before
any deployment beyond a single developer's laptop.

- [ ] `JWT_SECRET` — generate 32+ random bytes (`openssl rand -hex 32`).
- [ ] `ADMIN_PASSWORD` — generate strong password; store in your secret manager.
- [ ] `OPENAI_API_KEY` — use the client's key (or your engagement's key).
- [ ] `CHATKIT_DOMAIN_KEY` — register a real ChatKit domain in OpenAI's dashboard;
      the dev sentinel is `domain_pk_local_dev` and the backend startup check
      refuses to boot in production with that value.
- [ ] `GRAFANA_ADMIN_PASSWORD` — strong password.
- [ ] `POSTGRES_PASSWORD` — strong password.
- [ ] Verify: with `ENVIRONMENT=production` set, the backend startup check fails
      loudly if any of `JWT_SECRET`, `ADMIN_PASSWORD`, `OPENAI_API_KEY`,
      `CHATKIT_DOMAIN_KEY`, `USER_SESSION_SECRET` still equal the dev default,
      OR if `MOCK_LLM=1` is set. The check lives in
      `services/backend/app/settings.py::_refuse_dev_defaults_in_production`
      (Phase 3 BEND-08 + Phase 8 plan 08-01 MOCK_LLM extension).

## 3. Wipe demo data

The scaffold's seed data is fictitious and demo-grade. Replace before going live.

- [ ] Drop the seeded admin user from the `admin_users` table (or leave it active
      after #2 password rotation if the admin UI will use it).
- [ ] Truncate `conversations`, `turns`, `tool_calls` (the demo seed of 50+
      conversations is for screenshots, not real history).
- [ ] If the dummy CRM was kept (uncommon for commercial forks): truncate its
      `products`, `orders`, `customers`, `returns` tables and re-seed from the
      client's data.
- [ ] Wipe `agent_configs` to default values and have the client team adjust
      prompts via the admin UI rather than carrying demo prompts to production.
- [ ] Truncate post-fork (in this order to respect FKs):
      - Backend (`services/backend/app/persistence/models/`):
        `tool_calls`, `run_items`, `turns`, `chatkit_items`,
        `chatkit_attachments`, `chatkit_threads`, `conversations`,
        `agent_configs`, `admin_users` *(keep admin_users if you rotated
        its password via §2 — drop only if the demo admin must vanish)*.
      - Dummy CRM (only if `services/crm/` is retained on the fork):
        `returns`, `order_items`, `orders`, `customers`, `products`.
      - Verify post-truncate counts via:
        ```
        docker compose exec -T postgres psql -U $POSTGRES_USER -d $POSTGRES_DB -c \
          "SELECT 'conversations' AS tbl, count(*) FROM conversations
           UNION ALL SELECT 'turns', count(*) FROM turns
           UNION ALL SELECT 'tool_calls', count(*) FROM tool_calls;"
        ```

## 4. Adjust security and posture

The scaffold is single-tenant + name-only end-user identity. Most commercial forks
need to layer something else on top of this.

- [ ] **Multi-tenancy:** Follow `docs/adr/0001-org-id-convention.md` (the `org_id`
      column convention) §"Migration pattern for forks layering multi-tenancy."
      Add a `Tenant` table; replace the `SINGLE_TENANT_ORG_ID` constant with a
      request-scoped dependency.
- [ ] **Real end-user auth:** Replace the user-frontend's name-only screen with
      the client's auth flow (OAuth / SSO / magic link / etc.). Mint the ChatKit
      session token on the backend after auth, propagate the user identity into
      `AgentContext`.
- [ ] **Rate limiting:** Add per-tenant or per-user OpenAI rate limits. The
      scaffold has none in v1 (Pitfall #26).
- [ ] **CORS / CSP:** Tighten beyond the demo's permissive defaults.
- [ ] **HttpOnly cookies for the JWT** if the threat model warrants it. The
      scaffold uses `localStorage` (kickoff demo posture); production may want
      to switch.

## 5. Frontend re-fork (or pin) decisions

The scaffold ships forks of two upstream projects. Each fork can be kept, replaced,
or trimmed.

- [ ] **User frontend** — fork of OpenAI's `customer-support` ChatKit sample.
      Decide: keep the sample's polish, replace with a custom ChatKit integration,
      or trim further if the engagement only needs the chat panel.
- [ ] **Admin frontend** — fork of TailAdmin (free MIT React 19 + Tailwind v4).
      The free version permits commercial use. If the engagement wants TailAdmin
      Pro components, purchase a license appropriate for the use case (Starter /
      Business / Extended) — Pitfall #25.
- [ ] **Theme tokens** — replace the demo's accent colour / dark-mode tokens
      with the client's brand. Files to edit:
      - `services/user-frontend/src/index.css` (CSS custom properties for accent + dark mode)
      - `services/user-frontend/tailwind.config.js` (Tailwind 3.4 theme extension — user FE)
      - `services/admin-frontend/src/index.css` (Tailwind v4 CSS-based config — admin FE has no
        `tailwind.config.*`; theme tokens live entirely in `index.css`)
      - Any lucide icon colour values in component-level `className` props
        (use `grep -rE 'text-blue-|bg-blue-' services/{user,admin}-frontend/src/` to find).
- [ ] **Logo / favicons** — replace `public/logo.svg`, `public/favicon.ico` in
      both frontends.
- [ ] **Demo seed walkthrough** — drop `docs/DEMO.md` (it documents the demo
      story; not relevant to a commercial fork).

## 6. Grafana / ops dashboard

Phase 8 provisions Prometheus + Grafana in `docker-compose.yml`. The committed
dashboard JSON at `infra/grafana/dashboards/agentkit-overview.json` is read-only
(allowUiUpdates: false). Forks adapt as follows:

- [ ] **Rotate `GRAFANA_ADMIN_PASSWORD`** in `.env` (already covered in §2 — call
      out separately because ops teams may rotate on a different cadence than
      application secrets). **Important:** Grafana persists the admin password
      to its own DB on first start; the env var is ignored thereafter. After
      rotating the value, run `make grafana-reset-password` to re-sync the DB
      with `.env`. See `docs/DOCKER-TROUBLESHOOTING.md` §"Papercut #3".
- [ ] **Decide dashboard scope:** the existing dashboard's by-agent panels
      (Latency, Tool-usage, Volume) automatically populate when a fork
      re-enables multi-agent handoff via seeded `agent_configs`. No JSON
      edits are needed for the multi-agent transition. Forks staying mono-agent
      can hide the per-agent panels via Grafana's row-visibility toggle (UI-side;
      does not modify the committed JSON).
- [ ] **Close compose-published ports for production:** the demo publishes
      `9090:9090` (Prometheus) and `3000:3000` (Grafana). Production forks
      should remove the `ports:` blocks from `docker-compose.yml` (services
      remain accessible inside the compose network) and route external Grafana
      access via a reverse proxy or internal-only network.
- [ ] **Retention adjustment:** Prometheus is configured with
      `--storage.tsdb.retention.time=${PROMETHEUS_RETENTION:-7d}` (Phase 8 plan
      08-09 fix). To change retention, set `PROMETHEUS_RETENTION=30d` in `.env`
      and re-run `make demo` — Compose env-interpolates the value at start time;
      no `docker-compose.yml` edit needed.

## 6b. Frontend build-time configuration

The user-FE and admin-FE are Vite apps; their build process bakes `VITE_*`
env vars directly into the JS bundle. The default ships an EMPTY
`VITE_BACKEND_URL`, which makes the bundle emit relative `/api/...` paths
that each frontend's nginx proxies to `backend:8000` on the compose network.
This works for the demo and for any fork that serves the FE + backend from
the same origin.

- [ ] **Custom backend origin?** Set `VITE_BACKEND_URL=https://api.example.com`
      in `.env` BEFORE `make demo --build`. The value is consumed via
      `docker-compose.yml` `build.args` → Dockerfile `ARG`. Changing it
      after the image is built has no effect — you must rebuild.
- [ ] **ChatKit domain key:** `VITE_CHATKIT_DOMAIN_KEY` is baked into the
      user-FE bundle the same way. Set it via `CHATKIT_DOMAIN_KEY` in `.env`
      (the user-FE expands `${CHATKIT_DOMAIN_KEY}`) before `make demo --build`.

---

If you finish all five sections and the deployment still feels demo-shaped, run
through `docs/testing/llm-mocking.md` and confirm the test posture matches the
fork's CI policy. Forks that add CI need to wire the appropriate Make targets
into their pipeline — the scaffold has no CI by design (Pitfall #26 / kickoff §6).
