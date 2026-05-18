"""Phase 8 TEST-04 — happy-path E2E.

User name → ChatKit panel ready → user message → assistant streamed response
→ completion-signal DOM attribute → admin sees the new conversation in the list.

Pitfall #20 mitigation: completion-signal assertion via Playwright auto-waiting
assertions (``expect(...).to_have_attribute(...)``); no hard-coded Playwright
timeouts (the forbidden ``page.wait`` function with a numeric literal) anywhere.

WARNING 3 (revision) — Sync API: this file uses ``playwright.sync_api`` (NOT
async). Default ``pytest-playwright`` ``page`` fixture is sync; mixing async
would require ``pytest-playwright-asyncio`` (which we deliberately do NOT install
— see ``e2e/pyproject.toml``).

Selectors come from plan 08-06 Task 1's data-testid additions in
``services/user-frontend/src/components/`` + Probe 1's completion-signal
decision documented in ``docs/testing/llm-mocking.md`` §"Phase 8 Wave 0 Probes".

The admin login form uses email + password fields; default dev credentials live
in ``.env`` (matching ``.env.example``). Production deploys rotate these via the
FORK_CHECKLIST §2 prod-secret guard.
"""

from __future__ import annotations

from playwright.sync_api import Page, expect


def test_happy_path_user_to_admin(
    page: Page, user_frontend_url: str, admin_frontend_url: str
) -> None:
    # 1. Pre-chat name screen
    page.goto(user_frontend_url)
    page.locator('[data-testid="prechat-name-input"]').fill("Оксана")
    page.locator('[data-testid="prechat-submit"]').click()

    # 2. Wait for ChatKit panel mount (skeleton → ChatKit DOM)
    expect(
        page.locator('[data-testid="chatkit-panel-ready"]')
    ).to_be_visible(timeout=15_000)

    # 3. Send a message via the ChatKit input. The SDK renders its own composer;
    #    we query by role (no testid on SDK-internal DOM). If multiple textboxes
    #    are present, the chat composer is the first one inside the panel.
    chat_input = page.locator('[role="textbox"]').first
    chat_input.fill("Де мій останній заказ?")
    page.keyboard.press("Enter")

    # 4. Completion-signal assertion — Pitfall #20.
    # MOCK_LLM=1 backend emits ResponseCompletedEvent deterministically after
    # ~600 ms (5 word deltas × 50 ms + 200 ms tool call); a 10s timeout has
    # ample slack. The DOM attribute is set in ChatKitPanel.tsx via the
    # @openai/chatkit-react onResponseEnd callback (Probe 1 decision).
    panel_wrapper = page.locator('[data-testid="chatkit-panel-ready"] [data-msg-status]')
    expect(panel_wrapper).to_have_attribute(
        "data-msg-status", "complete", timeout=10_000
    )

    # 5. Admin sees the conversation in a fresh browser context.
    admin_context = page.context.browser.new_context() if page.context.browser else None
    assert admin_context is not None, "browser context unavailable"
    admin_page = admin_context.new_page()
    admin_page.goto(admin_frontend_url)

    # Admin login — credentials from .env (dev defaults). Adjust the selectors
    # if the admin login form deviates from the standard email/password fields.
    admin_page.get_by_label("Email").fill("admin@example.com")
    admin_page.get_by_label("Password").fill("admin-change-me")
    admin_page.get_by_role("button", name="Sign in").click()

    # The new conversation should appear in the list (user name "Оксана"
    # surfaces in the conversation row).
    expect(admin_page.get_by_text("Оксана").first).to_be_visible(timeout=10_000)
    admin_context.close()
