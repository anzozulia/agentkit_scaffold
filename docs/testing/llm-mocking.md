# Layered LLM Mocking Strategy

- **Status:** Accepted (strategy only — implementation lands in Phase 8)
- **Date:** 2026-05-02
- **Phase:** Foundation (Phase 1) — strategy; concrete tooling + fixtures in Phase 8 (TEST-05)
- **Source:** Pitfall #19 (`PITFALLS.md`)

## Why this is a strategy doc, not a code patch

The trap with "mock vs real" is a binary choice. Either over-mock (CI green, prod broken)
or under-mock (CI flaky, costs money, gated on someone's API key). The right answer is
**three layers, each catching different failures**, plus a manual smoke layer. This
document specifies the layers; Phase 8 (TEST-05) wires the actual fixtures, cassettes,
and Make targets.

## The four layers

### Layer 1 — Unit tests with mocked OpenAI client (the bulk of the suite)

**What:** Mock `openai.AsyncOpenAI` (or whatever the SDK exposes — verify in Phase 5 whether
to mock the OpenAI client directly or the `Runner` from `openai-agents`).

**Catches:** Bugs in *our* code. Fast (sub-second), deterministic, no API key required, no
network. Target ~80% of the test suite.

**Phase 8 will provide:** A pytest fixture (`mock_openai_client`) in `services/backend/tests/conftest.py`
that yields a fully-stubbed AsyncMock. Patches `openai.AsyncOpenAI` for the test's lifetime.

### Layer 2 — Tool-schema integration tests with real Pydantic / `function_tool`

**What:** Don't mock the SDK plumbing — exercise the schema generation, strict-mode validation,
and handoff routing with real `function_tool` decorations and a stubbed `Runner.run`.

**Catches:** Pitfall #5 (Pydantic / OpenAI strict-schema mismatch). The kind of bug where
`Dict[str, Any]` works in dev and 4xx's in production.

**Phase 8 will provide:** `make test-tool-schemas` target plus the test cases that import every
`function_tool` and assert no banned constructs (`additionalProperties: true`, anonymous
`dict`, bare arrays, `Optional[Union[A,B,C]]`) appear in the generated JSON schema.

### Layer 3 — VCR cassette tests (recorded real-OpenAI interactions, replayed)

**What:** Use `pytest-recording` (or `vcrpy`) to record a real OpenAI call once,
commit the cassette, replay forever after. Re-record on intentional model upgrades.

**Catches:** Real OpenAI response shape changes. Real streaming chunk boundaries. Real
error formats.

**Critical hygiene rule:** Cassettes MUST redact `Authorization` headers before commit.
`pytest-vcr` does NOT do this by default; the Phase 8 fixture wires a `before_record_response`
filter that strips `Authorization`, `OpenAI-Organization`, `OpenAI-Project`, and
`Set-Cookie`. **Pre-commit secret-scan (gitleaks) is the second line of defence** — any
cassette with `sk-…` in it gets blocked at commit.

**Phase 8 will provide:** `tests/cassettes/` directory, the redaction fixture, a `make test-cassettes`
target. Each cassette tagged with the SDK + model version it was recorded against.

### Layer 4 — Manual smoke (run on demand, not in CI / `make test`)

**What:** A handful of tests that hit real OpenAI. Run manually before a release or
when "did the OpenAI API break?" is the question. Marked `@pytest.mark.smoke` and excluded
from `make test`.

**Catches:** Deprecations, model retirements, breaking response shape changes between
recording the cassettes and now.

**Phase 8 will provide:** `make test-smoke` target. Deliberately requires `OPENAI_API_KEY`
to be set or the suite refuses to run.

## Which layer goes where

| Test scenario | Layer |
|---------------|-------|
| Agent factory rebuilds graph from DB rows correctly | Layer 1 |
| `PersistRunHooks` writes one Turn row per agent run | Layer 1 |
| `function_tool`-decorated `cancel_order` produces valid strict JSON schema | Layer 2 |
| End-to-end: user message → triage → handoff → tool call → DB row | Layer 3 (cassette) |
| "Does GPT-5.5 still exist?" / "Does the Responses API still stream this way?" | Layer 4 (smoke) |
| Playwright streaming UI (deterministic) | Layer 1 + `MOCK_LLM=1` env (forward-declared in `.env.example`) |

## What `make test` runs in v1

`make test` runs Layers 1, 2, and 3 — fully offline. Layer 4 is opt-in via `make test-smoke`.

## Phase 1's contract

Phase 1 commits this strategy document. It does **not** commit fixtures, cassettes, or
test code — those land in Phase 8. The reason this is a Phase 1 deliverable is that the
test posture decision propagates through every later phase's plan: "you have three
mocking layers available, pick the right one per test" is a constraint the planner
needs to know about from Phase 5 onwards.
