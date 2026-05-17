## 1. Project Overview

I want to build a **multi-microservice AI chat-based customer support solution**.

This is **not** a commercial project. It serves two purposes:

1. **Technical demo / reference** — something we can show to potential clients to demonstrate our capabilities.
2. **Scaffold** — an internal foundation that can be reworked with low effort into commercial solutions, and serve as a technical reference for the team when starting similar projects.

The solution combines:
- A **front-end interface** for end users to interact with (chat).
- An **admin panel** for admins to monitor conversations, view metrics, and manage AI behaviour.
- A **dummy demo API** for the AI to interact with — we want the AI part to be as realistic and technically accurate as possible, so we implement a dummy API to call against.


## 2. Architecture

The project consists of **four microservices**:

1. **User-facing frontend** — chat interface.
2. **Main backend** — core service: all logic, persistent storage, AI orchestration, integration glue.
3. **Admin panel** — frontend-only React app.
4. **Dummy CRM API** — dummy e-commerce API the AI calls.

The overall shape is a **"hexagonal microservice architecture"** with the main backend as the core. All persistent data and core logic lives in the backend; everything else either talks to it or is talked to by it.

**Repo structure: monorepo.**

**Inter-service communication:**
- Most service-to-service and frontend-to-backend communication is **REST**.
- **WebSocket is used only for live chat history streaming** (admin watching a conversation in real time). Everything else — agent management, dashboard data, conversations list/filters, etc. — is plain REST.


## 3. Tech Stack

- **Python 3** as the main backend language.
- **FastAPI** for HTTP APIs.
- **React** for api frontend.
- **Tailwind CSS** as the styling engine for admin panel.
- **PostgreSQL + Redis** (if needed for caching, JWT tokens, etc.) as the data layer.
- **AI**: OpenAI's **ChatKit** (server-hosted) and **Agents SDK**. The whole AI portion is built around these — keep usage idiomatic so it ports cleanly into commercial projects.
- **Models**: target the current OpenAI flagship family GPT-5. The exact model used by each agent must be **configurable per-agent from the admin panel**.

---

## 4. Service Specifications

### 4.1 Main Backend

This is the core of the solution and the most complex service.

Responsibilities:
- The only place persistent data lives.
- Hosts and runs the agentic AI solution (ChatKit server + Agents SDK orchestration).
- Provides integration interfaces for the other services:
  - Serves the **ChatKit server** for the user ChatKit frontend.
  - Provides a **REST API** for the admin panel.
  - **Integrates with the Dummy CRM** (implements intergation with it, calls its API with agent tools on AIs request).
- Provides a **WebSocket interface** for the admin panel to stream live chat history.

Auth:
- Admin access uses **JWT, with a seeded admin user** (credentials provisioned via env).

### 4.2 User Frontend

The app the end user interacts with.

- **Based on OpenAI's self-hosted ChatKit demo.**(Search for it on github) Don't over-engineer — this part will be reworked for each commercial project, so it's intentionally minimal- just the chat hat integrates with backend.
- The only addition on top of the ChatKit demo: a **login screen** that appears before the chat opens. It contains a single input — the user's name. That name is later shown to the admin in the admin panel in the conversation details.

### 4.3 Admin Panel

A **React + Tailwind frontend** app. It stores no data of its own — everything is fetched and mutated through the main backend's API.

**Visual direction:**
- Use a default dashboard-style layout as a base. **TailAdmin** is a good reference.
- Make it feel responsive and lively — borders and actions on hover, colour accents, optional minimal gradients. **Don't make it too formal.** The whole point of the solution is to simplify support by introducing AI; the admin panel should translate that sense of *ease* into the experience for admins (our clients) using it.
- Make the layout itself responsive (works well across viewport sizes)- especially on mobile.

**Required screens:**

- **Login** — admin authentication (JWT).
- **Default app layout** — sidebar on the left, main content on the right. Sidebar must contain at minimum: **Dashboard**, **Conversations**, **Agents settings**.

- **Dashboard** — main stats, graphs, charts, etc (whatever feels like a good fit, your call).

- **Conversations** — table of conversations with key info. **Filters at the top.** Clicking a row opens the **conversation details** page, which has two main cards:
  - **Left card — chat history**, styled to mimic a real chat interface: user messages on the left, AI messages (on our behalf) on the right. Each AI message must have an **expandable detailed metadata** view showing at minimum: tool calls made during that turn (if any), timings, and ideally token usage as well.
  - **Right card — conversation info / details.**

- **Agents management** — a table of agents with main info per agent. Clicking opens an **agent edit form** where the admin can change agent settings — at minimum **model** and **prompt instructions**.

### 4.4 Dummy CRM API

A dummy e-commerce API used so the AI has something realistic to call. It will be **deleted in commercial forks** and instead we will use the client's real APIs and other integrations.

- Implements basic e-commerce operations: listing the catalog, placing an order, canceling an order, checking order status, etc.
- Exact endpoints are **not critical** — they exist purely to make the AI part of the demo complete.
- I provided the parser used on another project here in api_products_maslotom.py file. The dummy CRM's data model and the seed/population mechanism should be **designed around what that parser produces**, so analyze it before designing the API in detail. Noth taht this psrser is form completely different django project- just use it as a reference for ypur own parser and data models design of this dummy API.

---

## 5. AI Architecture

- **Multi-agent setup**: a **triage agent** plus a few specialised subagents that it hands off to. Keep this **relatively simple** — the goal here is a clean, idiomatic foundation that's easy to modify per commercial project, not an elaborate agent topology.
- **Models per agent are configurable from the admin panel**.
- **Media handling**: support **images and documents** as inputs — limited to types OpenAI's models support natively. The integration must use ChatKit's and the Agents SDK's native media handling.

---

## 6. Cross-Cutting Concerns

**Containerisation & orchestration**
- Dockerize everything.
- **Docker Compose** orchestrates all services.
- Docker is used for **both local development and production** setups.

**Configuration**
- All configuration via **`.env`** files.

**Project management**
- The whole project is managed through a **Makefile** — all common dev and ops actions (run, build, test, migrate, seed, lint, etc.) are exposed as Make targets.

**Observability**
- Structured logs + **Prometheus metrics** + a **Grafana** dashboard. This is part of the demo polish — it should look good when shown to clients.

**CI/CD**
- **No CI pipelines for now.** Local Makefile targets only. Can be added later.

**Testing**
- Thorough testing of all main components: unit tests, integration tests, and frontend tests (Vite, Playwright, etc.).