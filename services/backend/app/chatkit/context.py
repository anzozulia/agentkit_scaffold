"""AgentKitContext — per-request dataclass threaded through ChatKitServer.process()
into Store + respond() (Pitfall #2 allowed wrapper / RequestContext role).

Per RESEARCH §4.2: ChatKit's Store generic-types over TContext. Whatever value the
request handler passes to ``await server.process(payload, context)`` is threaded by
chatkit-python into every Store call AND into ``respond()``. This dataclass IS that
value.

Phase 4 fields (3) — UNCHANGED:

- ``request``: FastAPI Request (used by AttachmentStoreImpl to build
  ``url_for("upload_attachment", ...)``).
- ``db_session``: request-scoped AsyncSession via SessionDep (committed by
  ``app/db.py`` async-generator on success).
- ``user_session``: decoded JWT cookie (UUID conversation_id + user_name; required
  claims enforced).

Phase 5 EXTENDED this dataclass with two more fields (D-19):

- ``bus``: ``ConversationBus`` (in-process pub/sub for admin WebSocket fan-out —
  OBS-05). Wired from ``request.app.state.bus`` (lifespan-bound singleton).
- ``crm``: ``CrmClient`` (httpx.AsyncClient bound to ``crm:8000`` — AI-03). Wired
  from ``request.app.state.crm_client`` (lifespan-bound singleton).

Phase 5 forward-compat: this dataclass uses ``slots=True`` and is intentionally
NOT frozen. A frozen dataclass would prevent future field additions; slots gives
memory-efficiency without locking the schema.

Pitfall #2 anti-patterns to AVOID (do not add to this file):

- ``ConversationContextService`` that wraps this dataclass — it MUST stay a pure
  dataclass with no service layer.
- Subclassing ``chatkit.agents.AgentContext`` — that's a SDK type instantiated
  INSIDE ``respond()`` in plan 04-07; ``AgentKitContext`` is the OUTER context
  the request handler builds.
- Adding business-logic methods to the dataclass — keep it as a passive data
  carrier.
"""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_session import UserSession
from app.crm.client import CrmClient
from app.pubsub.bus import ConversationBus


@dataclass(slots=True)
class AgentKitContext:
    """Per-request context — D-09 / RESEARCH §4.2.

    Phase 5 (D-19) EXTENDED this dataclass with ``bus`` and ``crm`` per the module
    docstring announcement above. Existing 3 fields stay UNCHANGED for forward compat.
    """

    request: Request
    db_session: AsyncSession
    user_session: UserSession
    bus: ConversationBus           # NEW Phase 5 (D-19)
    crm: CrmClient                 # NEW Phase 5 (D-19)
