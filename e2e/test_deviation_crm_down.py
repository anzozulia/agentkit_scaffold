"""Phase 8 SC#3 / Pitfall #16 — Deviation: CRM container stopped mid-tool-call.

Operator action: ``docker compose stop crm`` before running this test (handled
by the ``crm_down`` fixture below). Expected: user FE chat receives an error
response (handled gracefully), the ChatKitErrorFallback may or may not render
depending on whether the failure surfaces at the SDK boundary; no full-page
crash either way.

WARNING 3 (revision) — Sync API (consistent with conftest + other e2e tests).

BLOCKER 3 (Pitfall #20): no hard-coded Playwright timeouts (the forbidden
``page.wait`` function with a numeric literal) and no synchronous sleeps with
a numeric literal anywhere in this suite. Restart waits use Compose v2.18+
``up --wait`` polling on the CRM healthcheck; the chat-side error assertion
uses an auto-waiting ``expect(...).to_be_visible(timeout=...)`` over a union of
error locators.
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterator

import pytest
from playwright.sync_api import Page, expect


@pytest.fixture
def crm_down() -> Iterator[None]:
    """Stop the CRM container for the duration of the test, then restart it.

    Pitfall #20: the teardown uses ``docker compose up -d --wait crm`` to
    block on the CRM healthcheck (Compose v2.18+); no hard-coded sleeps.
    """
    subprocess.run(
        ["docker", "compose", "stop", "crm"], check=True, timeout=30
    )
    try:
        yield
    finally:
        # Restart and block on the healthcheck (Compose --wait).
        subprocess.run(
            ["docker", "compose", "start", "crm"], check=True, timeout=30
        )
        subprocess.run(
            ["docker", "compose", "up", "-d", "--wait", "--no-recreate", "crm"],
            check=True,
            timeout=60,
        )


def test_user_chat_handles_crm_down_gracefully(
    page: Page, user_frontend_url: str, crm_down: None
) -> None:
    console_errors: list[str] = []

    def _collect_console_error(msg) -> None:  # type: ignore[no-untyped-def]
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("console", _collect_console_error)

    page.goto(user_frontend_url)
    page.locator('[data-testid="prechat-name-input"]').fill("Тест")
    page.locator('[data-testid="prechat-submit"]').click()
    expect(
        page.locator('[data-testid="chatkit-panel-ready"]')
    ).to_be_visible(timeout=15_000)

    chat_input = page.locator('[role="textbox"]').first
    chat_input.fill("Де мій останній заказ?")
    page.keyboard.press("Enter")

    # BLOCKER 3 (Pitfall #20): no hard-coded Playwright timeouts — use an
    # auto-waiting locator assertion. Either the ChatKit error fallback
    # renders OR the panel's data-msg-status moves to "complete" with an
    # in-chat error surface; both acceptable. The union locator + 15s
    # timeout lets Playwright auto-wait without a hard-coded sleep call.
    error_fallback = page.locator('[role="alert"]')
    assistant_err = page.locator('[data-msg-status="complete"]')
    expect(error_fallback.or_(assistant_err)).to_be_visible(timeout=15_000)

    # Page must not be blank (catches full-page crashes — a different
    # failure mode than the graceful in-chat error path above).
    body_text = page.locator("body").inner_text()
    assert len(body_text) > 0, "Page is blank — deviation crashed the UI"

    # WR-01 (Phase 8 gap closure): the crm_down scenario deliberately breaks
    # network to the CRM container, so network-shaped console errors are
    # expected. Anything else (React runtime errors, ChatKit SDK assertions,
    # unhandled-promise rejections from the user-FE) IS the deviation
    # crashing the UI — fail loudly. Mirrors the assertion pattern in
    # ``e2e/test_deviation_empty_conv_list.py``.
    network_markers = ("Failed to fetch", "NetworkError", "net::")
    non_network_errors = [
        e for e in console_errors
        if not any(m in e for m in network_markers)
    ]
    assert not non_network_errors, (
        f"Unexpected non-network console errors during CRM-down: "
        f"{non_network_errors}"
    )
