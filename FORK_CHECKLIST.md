# Fork Checklist

This file lists every change a commercial fork of AgentKit Scaffold must make. Walking
through it should take a fork operator under an hour for a typical engagement.

> **Phase 1 ships this as a skeleton.** Phase 8 (POL-05) finalises content alongside
> `docs/DEMO.md`. TODOs marked `<!-- TODO: Phase 8 -->` are placeholders for content
> that depends on the actual final shape of the seeded data, the chosen domain key,
> the production env-check messages, etc.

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
      loudly if any of the above still equal their dev defaults. <!-- TODO: Phase 3 wires the check; FORK_CHECKLIST cites the exact env var → check mapping after Phase 3 -->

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
- [ ] <!-- TODO: Phase 8 — list specific tables to truncate alongside the actual
      seed scripts. -->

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
      with the client's brand. Centralised in `services/{user,admin}-frontend/src/`
      tailwind config / theme tokens; <!-- TODO: Phase 7 — list exact files
      to edit. -->
- [ ] **Logo / favicons** — replace `public/logo.svg`, `public/favicon.ico` in
      both frontends.
- [ ] **Demo seed walkthrough** — drop `docs/DEMO.md` (it documents the demo
      story; not relevant to a commercial fork).

---

If you finish all five sections and the deployment still feels demo-shaped, run
through `docs/testing/llm-mocking.md` and confirm the test posture matches the
fork's CI policy. Forks that add CI need to wire the appropriate Make targets
into their pipeline — the scaffold has no CI by design (Pitfall #26 / kickoff §6).
