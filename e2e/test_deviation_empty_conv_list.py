"""Phase 8 SC#3 / Pitfall #16 — Deviation: admin sees empty conversation list pre-seed.

Pre-condition: backend running, but conversations table is empty (or seed not
yet run). Expected: admin Conversations page renders an empty-state with no
JavaScript console errors and no full-page crash.

WARNING 3 (revision) — Sync API (consistent with conftest + happy_path).
"""

from __future__ import annotations

from playwright.sync_api import Page, expect


def test_admin_empty_conv_list_does_not_crash(
    page: Page, admin_frontend_url: str
) -> None:
    console_errors: list[str] = []

    def _collect_console_error(msg) -> None:  # type: ignore[no-untyped-def]
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("console", _collect_console_error)

    page.goto(admin_frontend_url)

    # Admin login — dev defaults.
    page.get_by_label("Email").fill("admin@example.com")
    page.get_by_label("Password").fill("admin-change-me")
    page.get_by_role("button", name="Sign in").click()

    # Navigate to Conversations (sidebar link).
    page.get_by_role("link", name="Conversations").click()

    # Empty state — either an empty-table message or a zero-row table; both
    # acceptable as long as the page does not throw. We assert on the URL
    # change rather than a specific empty-state string (the latter would
    # be brittle across admin-frontend copy revisions).
    expect(page).to_have_url(
        lambda url: "/conversations" in url, timeout=5_000
    )

    # No console errors fired during navigation + render.
    assert not console_errors, f"Console errors fired: {console_errors}"
