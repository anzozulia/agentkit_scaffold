---
status: partial
phase: 04-chatkit-integration
source: ["04-VERIFICATION.md", "04-REVIEW.md"]
started: "2026-05-03T22:30:00Z"
updated: "2026-05-03T23:15:00Z"
---

## Current Test

[awaiting human browser-side cookie audit; items 1 and 3 resolved by code-review fix pass]

## Tests

### 1. End-to-end chat: real OpenAI session round-trip
expected: User sends a message via the chat UI; `AgentKitServer.respond()` invokes `Runner.run_streamed` against the configured `ECHO_STUB_MODEL` and returns a streaming `text/event-stream`; `chatkit_threads` grows by 1, `chatkit_items` by ≥2.
result: resolved-by-code (CR-03 fixed in commit `6cdcf6a` — `ECHO_STUB_MODEL` default flipped from fictional `gpt-5.4-mini` to real `gpt-4o-mini`). Phase 5 still deletes this field; a real-OpenAI smoke is recommended but no longer blocking commit-merge.

### 2. Cookie attribute audit in browser dev-tools
expected: `POST /api/chatkit/session` in dev (`ENVIRONMENT=development`) sets `agentkit_user_session` cookie with `HttpOnly=true, SameSite=Lax, Secure=false, Path=/api/chatkit, Max-Age=3600`. In production (`ENVIRONMENT=production`) `Secure=true`. (Cookie observability is browser-side; httpx test client reports the bare value but not the live posture. RESEARCH §10 calls this out as needing a manual browser audit before Phase 7 hand-off.)
result: [pending]

### 3. Cross-conversation thread-id attack regression test
expected: User A with cookie A submits a ChatKit-protocol body that references `thread_id == B`'s conversation. `PgChatKitStore` raises `NotFoundError` because the cookie's `conversation_id` does not match `thread_id`.
result: resolved-by-code (CR-02 fixed in commit `c26a032` — `_enforce_thread_owner` guard added to all 8 `PgChatKitStore` methods that accept `thread_id`; `NotFoundError` raised on mismatch to avoid leaking thread existence; new automated regression test `test_load_thread_rejects_cross_conversation_thread_id` covers this path).

## Summary

total: 3
passed: 0
issues: 0
pending: 1
skipped: 0
blocked: 0
resolved_by_code: 2

## Gaps
