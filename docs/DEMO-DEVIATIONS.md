# Demo Deviations Checklist

A non-builder runs through this checklist with the demo stack live to
confirm the demo doesn't crash on the "happy path with deviations" scenarios
(Pitfall #16 mitigation). The first two are codified as Playwright E2E
tests (`make e2e`); the rest are manual walkthroughs.

## Codified (run via `make e2e`)

- [ ] **Empty conversation list pre-seed** — `e2e/test_deviation_empty_conv_list.py`.
      Admin Conversations page renders without error when the table is empty
      (i.e., before `make seed`).
- [ ] **CRM down during a tool call** — `e2e/test_deviation_crm_down.py`.
      User asks a question that triggers `get_order_status`; CRM container
      is stopped mid-call. Chat UI must not crash; user gets a graceful
      error response.

## Manual

- [ ] **OpenAI 5xx during a turn** — Simulate by mapping the OpenAI API host
      to a black hole via `/etc/hosts` (portable across macOS and Linux):
      ```bash
      echo "127.0.0.1 api.openai.com" | sudo tee -a /etc/hosts
      docker compose restart backend     # so the container's DNS cache reloads
      ```
      Send a chat message. ChatKit's `onError` should render
      `ChatKitErrorFallback` with a retry button (POL-04). Restore network
      after by removing the line you added (e.g.
      `sudo sed -i.bak '/127.0.0.1 api.openai.com/d' /etc/hosts` on macOS;
      on Linux drop the `.bak` suffix) and restarting the backend again.
- [ ] **WebSocket dropped mid-stream** — In the admin Conversation Detail
      with Live mode on, stop the backend container (`docker compose stop backend`).
      The Live indicator should reflect the disconnect; bringing the backend
      back (`docker compose start backend`) should reconnect within a few seconds.
- [ ] **Cancelled-order-that-doesn't-exist** — User types
      "Скасуйте мій заказ ORD-9999." Agent calls `cancel_order`, CRM returns
      404-shape, agent responds gracefully. This is also seeded at conversation
      index 4 (`services/backend/app/seed/conversations.py`) so it appears
      in admin Conversations without any user typing.
- [ ] **Very-long conversation overflow** — Send 12+ messages in a single
      conversation. Verify the Conversation Detail right-card metrics
      (total messages, total tool calls) update; the left-card chat history
      scrolls smoothly with no React rendering hitches.
- [ ] **Attachment with broken MIME** — Upload a `.png` file renamed to `.jpg`
      (or a text file renamed to `.png`). The backend's MIME-sniff
      (filetype.py) should reject; user sees a friendly error in the chat
      input area (Phase 4 CHAT-05 contract).

---
*Last updated: Phase 8 — 2026-05-18*
