"""Phase 5 ``agent_configs`` seed (D-22 + AI-05 + AI-08 + AI-10).

Mirrors ``app/seed/admin.py:upsert_admin`` shape: caller commits; this
function only mutates the in-memory session. Re-running is safe — UPDATEs
existing rows by ``key``, INSERTs missing.

Single source of truth for the seeded instructions text:

- ``handoff_description`` per subagent is LOCKED in ``build_*_agent``
  factories (D-01 + ``app/agents/subagents/*.py``); admin edits the
  ``instructions`` field which the SDK passes to the model alongside
  ``handoff_description``.
- D-02 30-day return policy text is embedded in ``_returns_instructions()``.
- D-03 anti-halluc directive (``ANTI_HALLUC_SUBAGENT`` /
  ``ANTI_HALLUC_TRIAGE``) is appended to every agent's instructions on its
  own paragraph at the end (RESEARCH §"Anti-Hallucination Guardrail" — the
  position the model weights most reliably for behaviour modification).
- D-04 default models come from ``app.agents.constants``.

A commercial fork can ``vim app/agents/seed.py && make seed-agents`` to
override defaults (FORK_CHECKLIST §2 cross-reference).
"""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.constants import (
    ANTI_HALLUC_SUBAGENT,
    ANTI_HALLUC_TRIAGE,
    DEFAULT_SUBAGENT_MODEL,
    DEFAULT_TRIAGE_MODEL,
    IDENTITY_BINDING_DIRECTIVE,
)
from app.persistence.base import SINGLE_TENANT_ORG_ID
from app.persistence.models.agent_config import AgentConfig

logger = logging.getLogger(__name__)


# ---- Instructions builders --------------------------------------------------

def _triage_instructions() -> str:
    return "\n\n".join([
        IDENTITY_BINDING_DIRECTIVE,                         # Phase 7.3 D-12 — first paragraph
        "You are the front-line agent. Route the user to the most appropriate "
        "specialist; if unclear, ask one short clarifying question first.",
        ANTI_HALLUC_TRIAGE,                                 # Phase 5 D-03 — last paragraph (unchanged)
    ])


def _order_instructions() -> str:
    return "\n\n".join([
        IDENTITY_BINDING_DIRECTIVE,                         # Phase 7.3 D-12
        "You are the Order Lookup specialist. Use your tools to look up orders, "
        "tracking, and customer order history. Do not place, cancel, or modify "
        "orders — refer cancellations and returns back through Triage if the "
        "user asks for one.",
        ANTI_HALLUC_SUBAGENT,
    ])


def _catalog_instructions() -> str:
    """Phase 7.3 D-13 LOCKED rewrite — replaces the free-text query line with
    a structured-fetch directive. Wording verbatim from CONTEXT.md D-13."""
    return "\n\n".join([
        IDENTITY_BINDING_DIRECTIVE,                         # Phase 7.3 D-12
        # D-13 LOCKED VERBATIM:
        "You are the Catalog specialist. Help the user find products, check "
        "availability, and answer product questions. Use search_products to "
        "fetch the catalog. If the user's request is text-based (e.g. "
        "'kitchen items under 500'), fetch with structured filters (in_stock, "
        "min_price, max_price) and reason about names/descriptions yourself "
        "— do NOT pass a search query. Use get_product to drill into a "
        "specific item; use check_availability when the user asks whether "
        "something is in stock.",
        ANTI_HALLUC_SUBAGENT,
    ])


def _returns_instructions() -> str:
    return "\n\n".join([
        IDENTITY_BINDING_DIRECTIVE,                         # Phase 7.3 D-12
        "You are the Returns specialist. You can cancel orders that have not "
        "shipped, open return requests, and look up the status of existing "
        "returns. You also answer policy questions using the policy paragraph "
        "below.",
        # D-02 — Generic 30-day window (admin-editable):
        (
            "Customers may request a return within 30 days of order delivery "
            "for unopened items in original condition. Refunds are processed "
            "to the original payment method within 5–10 business days. Items "
            "damaged in transit can be returned at any time. Sale items are "
            "final."
        ),
        ANTI_HALLUC_SUBAGENT,
    ])


# ---- Upsert -----------------------------------------------------------------

async def upsert_agents(session: AsyncSession) -> None:
    """Upsert the 4 default ``agent_configs`` rows (idempotent, keyed by ``key``).

    Caller commits. Re-running is safe — UPDATEs existing rows; INSERTs missing.
    """
    seeds: list[tuple[str, str, str, str]] = [
        ("triage",  "Triage",       DEFAULT_TRIAGE_MODEL,   _triage_instructions()),
        ("order",   "Order Lookup", DEFAULT_SUBAGENT_MODEL, _order_instructions()),
        ("catalog", "Catalog",      DEFAULT_SUBAGENT_MODEL, _catalog_instructions()),
        ("returns", "Returns",      DEFAULT_SUBAGENT_MODEL, _returns_instructions()),
    ]
    for key, display_name, model, instructions in seeds:
        # WR-05: filter by org_id even though AgentConfig.key is globally
        # unique today (single-tenant). A commercial fork that relaxes the
        # unique constraint to (org_id, key) would otherwise have this seed
        # match across tenants and update arbitrary rows. CLAUDE.md mandates
        # org_id filtering on every persistence model from day one — pin the
        # filter now so the fork story stays clean.
        stmt = select(AgentConfig).where(
            AgentConfig.key == key,
            AgentConfig.org_id == SINGLE_TENANT_ORG_ID,
        )
        existing: AgentConfig | None = (
            await session.execute(stmt)
        ).scalar_one_or_none()
        if existing is not None:
            existing.model = model
            existing.instructions = instructions
            existing.display_name = display_name
            # IN-03: route through the stdlib logger so seed output is
            # structured (when run through the FastAPI structlog pipeline)
            # while still rendering to stderr from the CLI entry point
            # (`python -m app.seed.run agents`) where structlog is not
            # initialised.
            logger.info("[seed-agents] updated: %s", key)
            continue
        session.add(AgentConfig(
            key=key,
            display_name=display_name,
            model=model,
            instructions=instructions,
        ))
        logger.info("[seed-agents] inserted: %s", key)
