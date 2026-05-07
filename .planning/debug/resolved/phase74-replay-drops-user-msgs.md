---
slug: phase74-replay-drops-user-msgs
status: resolved
trigger: |
  Phase 7.4 run-history replay drops prior user messages between turns.
  In OpenAI Responses Logs, turn N's input array contains prior assistant
  messages + tool_call + tool_call_output items (Phase 7.4's intended fix
  is working for those), but ZERO prior user messages — only the current
  turn's user message appears.
created: 2026-05-07T13:50:00Z
updated: 2026-05-07T14:25:00Z
phase: 07.4
related_artifacts:
  - .planning/phases/07.4-full-agent-run-history-context-preservation-inserted/07.4-VERIFICATION.md
  - .planning/phases/07.4-full-agent-run-history-context-preservation-inserted/07.4-REVIEW.md
files_in_scope:
  - services/backend/app/chatkit/server.py
  - services/backend/app/persistence/repos/run_items.py
  - services/backend/tests/test_run_history_replay.py
---

# Debug Session: phase74-replay-drops-user-msgs

## Symptoms

**Expected behavior:**
After Phase 7.4, every input list passed to `Runner.run_streamed()` in a continuing
conversation must include the FULL ordered sequence of items from prior runs —
including prior user messages, prior assistant text, prior tool_call, and prior
tool_call_output. Per ROADMAP §"Phase 7.4" SC-2: "the next run sees the full sequence."

**Actual behavior:**
Turn N's input array contains prior assistant messages + tool_call + tool_call_output
items but ZERO prior user messages. Only the current turn's user message appears.
Prior user prompts are silently lost between runs.

**Reproduction:**
1. Drive a multi-turn conversation against the running backend (e.g. 3 turns:
   "hi" → "tell me about your products" → "thx").
2. Inspect OpenAI Responses Logs for turn 3's request: prior user messages
   ("hi", "tell me about your products") are absent from `input=[...]`.
3. Verified at the DB layer against conversation
   `255aefc0-b8e5-42c9-bb73-bf5bcb16ea76`:
   - `chatkit_items` has 3 user_message rows + 3 assistant_message rows.
   - `run_items` has 5 rows (assistant + tool_call + tool_call_output) and
     ZERO user_message rows.

**Error messages:** None. Silent context loss — model just behaves as if it
had no prior user prompts.

**Timeline:** Started immediately after Phase 7.4 wave 4 completion. Was
NOT caught by the existing test
`test_run_history_replay.py::test_turn_two_input_contains_turn_one_function_call_items`
because that test only asserts `b"function_call" in captured_bytes` —
never asserts the prior user message text is present.

## Initial Hypothesis (from user-provided context — to be VERIFIED, not assumed)

The SDK's `result.new_items` only contains items the model PRODUCES during a run,
never the input that triggered it. So `bulk_insert(result.new_items)` at
`services/backend/app/chatkit/server.py:411-418` persists assistant text + tool
calls + outputs but NOT the user message that triggered the run.

`build_input_for_run` then loads only `run_items` (no user msgs) via
`load_for_replay`, and appends ONLY the current user message via
`simple_to_agent_input`. Prior user messages are therefore never replayed.

## Candidate Fixes (from user-provided context — to be evaluated)

- **Option A**: persist user_message to `run_items` at start of `respond()`
  BEFORE `Runner.run_streamed` (violates D-01 success-only invariant unless
  carved out)
- **Option B**: load prior user msgs from `chatkit_items` in
  `build_input_for_run` and merge with `run_items` by `created_at`
  (medium complexity; ordering races on equal timestamps)
- **Option C** (recommended): prepend current `user_message` to
  `result.new_items` before `bulk_insert` post-stream (smallest diff,
  preserves D-01 success-only invariant — user msg persisted only on
  successful run completion alongside the rest of new_items)

## Current Focus

hypothesis: SDK Runner's `result.new_items` excludes the input user message; the post-stream `bulk_insert(result.new_items)` therefore never persists prior user messages, and `build_input_for_run`'s `load_for_replay` returns no user messages.
test: Inspect SDK `RunResult.new_items` source to confirm it excludes input items; query DB to confirm `run_items` for a real conversation contains zero user_message rows; run a focused integration test asserting turn N+1's input bytes contain turn N's user message text (this test is expected to FAIL).
expecting: SDK source confirms input is not in new_items; DB query shows 0 user_message rows in run_items; failing test demonstrates the bug deterministically.
next_action: Read `Runner.run_streamed` / `RunResult.new_items` SDK definitions to confirm input exclusion. Then write a failing test in `test_run_history_replay.py` that asserts turn 1's user message text is present in turn 2's captured input bytes.

## Evidence

- timestamp: 2026-05-07T13:48:00Z | observation: DB query against conversation 255aefc0-b8e5-42c9-bb73-bf5bcb16ea76 confirms `chatkit_items` contains 3 user_message rows ("hi", "tell me about your products", "thx") while `run_items` contains 0 user_message rows (only 3 message_output_item + 1 tool_call_item + 1 tool_call_output_item).
- timestamp: 2026-05-07T13:48:00Z | observation: User reports OpenAI Responses Logs show prior user messages are missing from turn N's input array (assistant+tool items ARE present, confirming Phase 7.4's intended replay path is otherwise working).
- timestamp: 2026-05-07T14:05:00Z | observation: SDK source confirms hypothesis. `agents/result.py:181-183` declares `new_items: list[RunItem]` with docstring "The new items generated during the agent run. These include things like new messages, tool calls and their outputs, etc." `input` is a SEPARATE field at line 174 documented as "The original input items i.e. the items before run() was called." Conclusion: the input user message is NEVER in new_items.
- timestamp: 2026-05-07T14:08:00Z | observation: `agents/items.py` enumerates 14 RunItem subclasses but NO `UserMessageItem` — `MessageOutputItem` wraps `ResponseOutputMessage` (assistant only). User messages are NOT RunItem objects in the SDK; they live in `RunResult.input` as `TResponseInputItem` dicts. Implication: Option C as literally stated ("prepend user_message to result.new_items") is type-mismatched. Refined fix: synthesize a SimpleNamespace stub with a synthetic discriminator `"user_message_item"`, raw_item = the TResponseInputItem dict that `simple_to_agent_input` produces.
- timestamp: 2026-05-07T14:11:00Z | observation: `agents/run_internal/items.py:66-82` `run_item_to_input_item` falls back to `cast(TResponseInputItem, run_item.raw_item)` when `getattr(run_item, "to_input_item", None)` returns None. Existing `build_input_for_run` already wraps each row in `SimpleNamespace(type=..., raw_item=...)` (server.py:248-251) and that namespace has no `to_input_item` method, so the helper passes raw_item through unchanged. Implication: persisting the projected user_message dict as raw_item is sufficient — no changes needed in `RunItemRepo.project_for_persistence` or `build_input_for_run`.
- timestamp: 2026-05-07T14:18:00Z | observation: New failing test `test_turn_two_input_contains_turn_one_user_message_text` confirmed RED for the exact reason hypothesised — after turn 1, `run_items` types are `['tool_call_item', 'tool_call_output_item', 'message_output_item']` with NO `user_message_item` row. Committed as 0cc3414.
- timestamp: 2026-05-07T14:21:00Z | observation: Fix applied to `services/backend/app/chatkit/server.py` (commit d231c99). 48-line diff: add `USER_MESSAGE_RUN_ITEM_TYPE` constant + module-doc-style comment block + 11-line splice in the `try:` block of `respond()` between `async for event in stream_agent_response(...)` and `bulk_insert(...)`. Builds `items_to_persist = [user_msg_stubs..., *result.new_items]` and uses that for both `bulk_insert(items=...)` and the M3 metric loop. New test now passes; existing test still passes.
- timestamp: 2026-05-07T14:23:00Z | observation: Full backend test suite re-run: 331 passed, 1 skipped, 0 failed. Prior baseline was 330 + 1 new test = 331 — no regressions.

## Eliminated Hypotheses

- (Option A: write user msg to run_items at start of respond()) — rejected: violates D-01 success-only invariant ("rows written ONLY on stream-completion success") without an explicit carve-out, and would persist user messages for cancelled / errored / cap-aborted runs that never produced any model output.
- (Option B: merge chatkit_items + run_items at replay time in build_input_for_run) — rejected: introduces ordering races on equal-millisecond `created_at` between two tables, doubles the read cost on every turn, and couples the replay assembler to two persistence shapes (run_items raw_item dicts AND chatkit_items typed envelopes). Higher complexity, no benefit over Option C-prime.
- (Option C as literally stated: prepend user_message to result.new_items) — rejected on type grounds: `result.new_items` is `list[RunItem]` and a `UserMessageItem` ChatKit type is NOT a RunItem subclass. Refined into Option C-prime: prepend SimpleNamespace stubs (the same shim shape already used at load time) carrying the SDK-projected TResponseInputItem dict as raw_item.

## Resolution

**root_cause:**
The OpenAI Agents SDK's `RunResult.new_items` field contains ONLY items the
model produces during a run (assistant text, tool_call, tool_call_output,
reasoning, handoff_call, handoff_output) — never the input items that
triggered the run. Verified against `agents/result.py:181-183` (Pydantic
field docstring) and `agents/items.py` (14 RunItem subclasses; no
UserMessageItem). Phase 7.4's post-stream
`bulk_insert(items=result.new_items, ...)` at
`services/backend/app/chatkit/server.py:412` therefore persisted assistant
+ tool items but ZERO user messages. `build_input_for_run`'s
`load_for_replay` returned only those non-user items, so prior user prompts
were silently dropped between turns. The Phase 7.4 multi-turn integration
test missed the regression because it only asserted
`b"function_call" in captured_bytes` — it never asserted that turn 1's
user-message text was present in turn 2's captured input.

**fix:**
After the successful stream loop in `AgentKitServer.respond()` and BEFORE
`bulk_insert(items=...)`, project this turn's `user_message` via the
existing SDK-canonical helper `simple_to_agent_input([user_message])` to
get the same `TResponseInputItem` dict shape `build_input_for_run` already
uses. Wrap each result in
`types.SimpleNamespace(type="user_message_item", raw_item=<dict>)` — the
same duck-typed shim shape `build_input_for_run` uses at load time
(`server.py:248-251`) — and prepend to `result.new_items` to form
`items_to_persist`. Pass `items_to_persist` to `bulk_insert` AND to the M3
per-item_type counter loop. On replay,
`run_items_to_input_items` sees the synthetic SimpleNamespace stub, finds
no `to_input_item` method, and falls into its
`cast(TResponseInputItem, run_item.raw_item)` passthrough branch — the
projected Message dict round-trips into the next turn's `input=` argument
verbatim. D-01 success-only invariant preserved (path runs only after
clean stream completion). D-04 YAGNI extended to a 7th SYNTHETIC subtype
not emitted by the SDK; `RunItemRepo.project_for_persistence` requires no
change because the existing `isinstance(raw, dict)` branch handles it.

**verification:**
- New test `tests/test_run_history_replay.py::test_turn_two_input_contains_turn_one_user_message_text`
  was RED before the fix (asserted `b"Find me LED desk lamps"` in turn-2
  captured input bytes; failed with `run_items types: ['tool_call_item',
  'tool_call_output_item', 'message_output_item']`).
- Same test is GREEN after the fix.
- Existing test `test_turn_two_input_contains_turn_one_function_call_items`
  still passes.
- Full backend suite: **331 passed, 1 skipped, 0 failed** (was 330 + 1
  new test).
- SDK contract verified by reading source:
  `/app/.venv/lib/python3.13/site-packages/agents/result.py:174-183`
  (input vs new_items field docstrings) and
  `/app/.venv/lib/python3.13/site-packages/agents/run_internal/items.py:66-82`
  (run_item_to_input_item fallback branch).

**files_changed:**
- `services/backend/app/chatkit/server.py` — added module constant
  `USER_MESSAGE_RUN_ITEM_TYPE = "user_message_item"` + 11-line splice in
  `respond()` post-stream block. Net: +48 / -3 lines. Commit d231c99.
- `services/backend/tests/test_run_history_replay.py` — added new test
  `test_turn_two_input_contains_turn_one_user_message_text` that drives a
  2-turn conversation and asserts turn 1's user-message text appears in
  turn 2's captured input bytes (regression guard against silent
  user-message drop). Net: +96 / 0 lines. Commit 0cc3414.

**commits:**
- `0cc3414 test(07.4): add failing regression test for dropped user messages`
- `d231c99 fix(07.4): persist turn user_message to run_items so replay sees prior prompts`
