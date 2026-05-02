# AgentKit Scaffold

A multi-microservice AI chat-based customer-support solution. Built to serve two purposes:

1. **A polished sales demo** for prospective clients — a working agentic system they can interact with, not a slide deck.
2. **A reusable internal scaffold** to fork into commercial OpenAI engagements — clean foundation, no rip-and-replace required.

See [`.planning/PROJECT.md`](.planning/PROJECT.md) for the canonical project context.

## Quick Start

Prerequisites:
- Docker + Docker Compose v2 (no other languages need to be installed locally — every service runs in a container)
- `pre-commit` framework on the host (`pipx install pre-commit` or `brew install pre-commit`) for the FOUND-05 git hooks
- `git` ≥ 2.40

```bash
git clone <this-repo-url> agentkit-scaffold && cd agentkit-scaffold

cp .env.example .env             # operator fills real values; dev sentinels (e.g., `dev-change-me`) work locally
pre-commit install               # one-time per laptop; wires the lint/format/secret-scan hooks
make demo                        # builds + boots all 6 containers in production shape (~30-60s on cold first boot)
```

Once `make demo` reports all containers healthy:
- User chat:   <http://localhost:5173>
- Admin panel: <http://localhost:5174>
- Backend API: <http://localhost:8000>
- Dummy CRM:   <http://localhost:8001>

For hot-reload dev mode instead of production-shape demo, use `make dev` — it auto-merges `docker-compose.override.yml` to bind-mount source and run uvicorn `--reload` / Vite dev server.

Run `make help` to see every documented Make target.

## Services

| Service           | Port  | Role                                                                            | Phase implementing |
|-------------------|-------|---------------------------------------------------------------------------------|--------------------|
| `backend`         | 8000  | FastAPI + ChatKit server + Agents SDK; owns Postgres source-of-truth            | Phase 3-6          |
| `crm`             | 8001  | Dummy e-commerce CRM (catalog/orders/returns/FAQs); isolated DB schema          | Phase 2            |
| `user-frontend`   | 5173  | Vite + React 19 + `@openai/chatkit-react` + Tailwind 3.4 + pre-chat name screen | Phase 7 (UFE-01)   |
| `admin-frontend`  | 5174  | Vite + React 19 + TailAdmin (Login → Dashboard / Conversations / Agents)        | Phase 7 (AFE-01)   |
| `postgres`        | 5432  | PostgreSQL 17 — backend + CRM each get their own schema                         | infra              |
| `redis`           | 6379  | Redis 7 — cache / pubsub                                                        | infra              |

In Phase 1, every application service ships only a stub `GET /health` endpoint (Python services) or a placeholder page (FE services). The boot shape is final; the business logic lands in Phases 2-7.

## Conventions and Documentation

- [`docs/branching.md`](docs/branching.md) — branch + worktree conventions (trunk-based + GSD worktrees)
- [`docs/adr/0001-org-id-convention.md`](docs/adr/0001-org-id-convention.md) — single-tenant default with multi-tenancy migration recipe (`org_id` everywhere from day one)
- [`docs/testing/llm-mocking.md`](docs/testing/llm-mocking.md) — 4-layer LLM mocking strategy (Phase 1 ships strategy; implementation lands Phase 8)
- [`FORK_CHECKLIST.md`](FORK_CHECKLIST.md) — 5-section operator checklist for commercial forks
- [`CLAUDE.md`](CLAUDE.md) — project conventions for Claude Code (authoritative for stack/architecture rules)
- [`.planning/PROJECT.md`](.planning/PROJECT.md) — canonical project context

## Status

Phase 1 (Foundation & Build Harness) — see [`.planning/ROADMAP.md`](.planning/ROADMAP.md) for the 8-phase plan.
