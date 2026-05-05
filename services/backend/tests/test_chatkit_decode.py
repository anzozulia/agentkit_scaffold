"""Direct unit tests for ``app.chatkit.decode._derive_role`` — Phase 7.1 Plan 05.

Closes Gap 6 backend half (CONTEXT D-6). The hot-fix landed `_derive_role`
as a closure inside ``ConversationRepo.get_full_detail``; this plan extracts
it to ``app.chatkit.decode`` so the helper is unit-testable directly.

The 8 cases below cover all 5 ChatKit ``data.type`` → admin Detail role
branches plus the legacy role-fallback semantics, defensive non-dict input,
empty-dict input, and a focused regression for the canonical
``user_message`` branch (which was the load-bearing UAT-failing path).
"""
from __future__ import annotations

import pytest

from app.chatkit.decode import _derive_role


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"type": "user_message"}, "user"),
        ({"type": "assistant_message"}, "assistant"),
        ({"type": "system_message"}, "system"),
        # Legacy role-only payload (no `type` key) — falls through to
        # data.get("role", "unknown"). Covers shapes from before ChatKit
        # standardised on `type`.
        ({"role": "user"}, "user"),
        # Unrecognised type strings collapse via the legacy fallback to
        # data.get("role", "unknown") — neither `type` nor `role` known →
        # "unknown".
        ({"type": "weird_message"}, "unknown"),
        # Empty dict has neither `type` nor `role` → "unknown".
        ({}, "unknown"),
    ],
)
def test_derive_role_parametrized(data: dict[str, object], expected: str) -> None:
    """All 5 type → role branches + legacy role fallback + empty dict."""
    assert _derive_role(data) == expected


@pytest.mark.parametrize("non_dict", ["hello", None, 42, ["list"], 3.14])
def test_derive_role_non_dict_input(non_dict: object) -> None:
    """Defensive type check — non-dict inputs return "unknown".

    Without this guard, calling ``data.get(...)`` on a non-dict would raise
    AttributeError at admin Detail render time. The fallback keeps the admin
    page rendering even when ChatKit pushes a malformed payload.
    """
    assert _derive_role(non_dict) == "unknown"


def test_derive_role_user_message_is_canonical_user_path() -> None:
    """Regression: the UAT-failing branch must map ``user_message`` → ``user``.

    Phase 7 UAT (Gap 6, 2026-05-05) found every ChatKit item rendering with
    role="unknown" because the original code expected ``data["role"]`` but
    ChatKit writes ``data["type"]``. The admin Detail page filters
    ``it.role === "user"``, so a regression here makes user messages silently
    invisible — never throws, just disappears. This test pins the canonical
    user_message → "user" mapping with an explanatory failure message.
    """
    canonical_user_message = {
        "type": "user_message",
        "content": [{"type": "input_text", "text": "Where is my order?"}],
    }
    assert _derive_role(canonical_user_message) == "user", (
        "Gap 6 regression: ChatKit user_message MUST map to role='user'. "
        "Admin Detail filters it.role === 'user'; a regression here makes "
        "user messages silently invisible. Owner: app/chatkit/decode.py."
    )
