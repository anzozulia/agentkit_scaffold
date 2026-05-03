---
status: partial
phase: 04-chatkit-integration
source: ["04-VERIFICATION.md"]
started: "2026-05-03T22:30:00Z"
updated: "2026-05-03T22:30:00Z"
---

## Current Test

[awaiting human testing]

## Tests

### 1. End-to-end chat: real OpenAI session round-trip
expected: User sends a message via the chat UI; `AgentKitServer.respond()` invokes `Runner.run_streamed` against the configured `ECHO_STUB_MODEL` and returns a streaming `text/event-stream`; `chatkit_threads` grows by 1, `chatkit_items` by ≥2. (Mitigates CR-03 — `gpt-5.4-mini` default model ID is fictional; this manual smoke confirms the echo path streams against a real model, or surfaces the need to flip `ECHO_STUB_MODEL` to a valid id like `gpt-4o-mini`. Phase 5 deletes this field; Phase 4's demo path needs sanity check before commit-merge.)
result: [pending]

### 2. Cookie attribute audit in browser dev-tools
expected: `POST /api/chatkit/session` in dev (`ENVIRONMENT=development`) sets `agentkit_user_session` cookie with `HttpOnly=true, SameSite=Lax, Secure=false, Path=/api/chatkit, Max-Age=3600`. In production (`ENVIRONMENT=production`) `Secure=true`. (Cookie observability is browser-side; httpx test client reports the bare value but not the live posture. RESEARCH §10 calls this out as needing a manual browser audit before Phase 7 hand-off.)
result: [pending]

### 3. Cross-conversation thread-id attack regression test (manual or new test)
expected: User A with cookie A submits a ChatKit-protocol body that references `thread_id == B`'s conversation. Either: (a) `PgChatKitStore` raises `NotFoundError` because the cookie's `conversation_id` does not match `thread_id`; OR (b) the threat is documented and explicitly accepted as out-of-scope for v1. (Code review CR-02 identified this as a BLOCKER. `PgChatKitStore.add_thread_item / save_item / load_thread / load_thread_items / load_item / delete_thread / delete_thread_item` all accept `thread_id` from the SDK without checking against `context.user_session.conversation_id`. SC1 single-write-path is satisfied but the architectural intent — D-17 per-conversation auth, T-04-05 mitigation parity for thread/item operations — is missing. Defer to user: accept as v1 risk, or block phase commit until guard added.)
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
