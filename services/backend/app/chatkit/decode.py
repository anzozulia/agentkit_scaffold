"""ChatKit payload decoders — Phase 7.1 Plan 05 (Gap 6 extraction).

Per CONTEXT D-6 (locked): ChatKit items store messages with ``data.type ∈
{"user_message", "assistant_message", "system_message"}`` (NOT a top-level
``data.role`` field — that was a Phase 5 plan-spec drift discovered during
Phase 7 UAT, 2026-05-05). The admin Detail page filters ``it.role === "user"``,
so a regression in this mapping makes user messages silently invisible.

This module hosts the ChatKit-payload-shape decoders. Co-located with the
existing ``app.chatkit`` package (``store.py``, ``attachments.py``,
``context.py``, ``server.py``) where other ChatKit-payload code lives.

Style note: ``_derive_role`` is a private (single-underscore prefix),
module-level function — matches the existing ``_derive_status`` style in
``app/persistence/repos/conversation.py``. NOT a class method (per
CONTEXT ``<specifics>``: "Gap 6's ``_derive_role`` extracted to a helper
should match the existing ``_open`` / ``_kpi_sparklines`` style — private
function, not a class method").

The function originally lived as a closure inside
``ConversationRepo.get_full_detail`` (lines 346-356); extraction to
module-level makes it directly unit-testable without DB fixtures.
"""
from __future__ import annotations


def _derive_role(data: dict[str, object] | object) -> str:
    """Map ChatKit ``data.type`` → admin Detail ``role`` string.

    ChatKit items store messages with ``data["type"] ∈ {"user_message",
    "assistant_message", "system_message"}``. Admin Detail rendering needs a
    ``role`` string ("user" | "assistant" | "system" | "unknown") — this
    helper performs that mapping.

    Legacy fallback: if ``data`` has no ``type`` key (or an unrecognised one),
    return ``str(data.get("role", "unknown"))`` so pre-Phase-5 payloads with a
    ``role`` field round-trip cleanly. Non-dict inputs (defensive guard for
    malformed JSONB) return ``"unknown"`` rather than raising.
    """
    if not isinstance(data, dict):
        return "unknown"
    t = data.get("type")
    if t == "user_message":
        return "user"
    if t == "assistant_message":
        return "assistant"
    if t == "system_message":
        return "system"
    return str(data.get("role", "unknown"))
