"""ChatKit subsystem (Phase 4 — D-06 / D-09 / D-19).

Phase 4 adds the four "allowed wrappers" per Pitfall #2:

- ``app.chatkit.server.AgentKitServer`` — subclass of ``chatkit.server.ChatKitServer``
- ``app.chatkit.store.PgChatKitStore`` — subclass of ``chatkit.server.Store``
- ``app.chatkit.attachments.AttachmentStoreImpl`` — subclass of
  ``chatkit.server.AttachmentStore``
- ``app.chatkit.context.AgentKitContext`` — per-request dataclass (RequestContext role)

NOTHING ELSE in this package. No ``ConversationService``, no ``IChatKitGateway``,
no ``MyAgent`` — the fork story depends on this discipline (CLAUDE.md
"Don't wrap ChatKit/Agents primitives").

Plan 04-05 lands the foundational two files (context + store). The remaining
two (server + attachments) land in plans 04-07 + 04-06 respectively.
"""
from __future__ import annotations
