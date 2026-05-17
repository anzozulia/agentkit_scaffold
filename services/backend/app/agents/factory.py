"""AgentFactory — per-request agent graph rebuild (D-17 + AI-05).

Created per-request inside ``AgentKitServer.respond()`` (the swap point in
plan 05-08). NO process-level cache — admin edits via Phase 7 AGNT-03 take
effect on the very next user message (AI-05 SC3).

Quick-260517-i8g branching: ``build_triage()`` returns a mono Ukrainian
``SupportAgent`` (all 11 CRM tools, no handoffs) when only the ``triage``
``agent_configs`` row is seeded; otherwise it returns the original 4-agent
triage graph (``TriageAgent`` + 3 specialist handoffs). The multi-agent code
paths (``app/agents/triage.py`` + ``app/agents/subagents/*.py``) are preserved
byte-identical so commercial forks re-seeding 4 rows revert to the original
graph without code changes.

Cost: ~1.5ms per call (single SELECT + 1..4 ``Agent`` constructions).
"""
from __future__ import annotations

from agents import Agent
from chatkit.agents import AgentContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.repo import AgentRepo
from app.agents.subagents.catalog import build_catalog_agent
from app.agents.subagents.order_lookup import build_order_agent
from app.agents.subagents.returns import build_returns_agent
from app.agents.triage import build_triage_agent
from app.chatkit.context import AgentKitContext

# Quick-260517-i8g + quick-260517-k7a: the 11 CRM tools that the mono
# ``SupportAgent`` binds directly. The 9-tool baseline is the SAME set the
# 3 Phase 5 subagent factories use (one per subagent); quick-260517-k7a
# appends ``place_order`` (in ``order.py``) + ``get_my_customer_info`` (new
# ``customer.py``).
from app.crm_tools.catalog import (
    check_availability,
    get_product,
    search_products,
)
from app.crm_tools.customer import get_my_customer_info
from app.crm_tools.order import (
    get_order_status,
    get_order_tracking,
    list_my_orders,
    place_order,
)
from app.crm_tools.returns import (
    cancel_order,
    create_return,
    get_return_status,
)

_MULTI_AGENT_KEYS: frozenset[str] = frozenset({"order", "catalog", "returns"})


class AgentFactory:
    """Per-request agent-graph factory (AI-05 / D-17).

    Quick-260517-i8g: branches mono vs multi based on which
    ``agent_configs`` rows are present. Multi-agent code paths are preserved
    byte-identical for forks — see module docstring.
    """

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def build_triage(self) -> Agent[AgentContext[AgentKitContext]]:
        """Read live ``agent_configs`` rows and build the appropriate graph.

        Quick-260517-i8g branching:

        - Mono path (demo posture): when only ``triage`` is seeded, returns a
          single ``Agent(name="SupportAgent", tools=<all 9>, handoffs=[])``
          carrying the Ukrainian instructions verbatim from the seed row.
        - Multi-agent path (fork posture): when all 4 keys are seeded
          (``triage`` + ``order`` + ``catalog`` + ``returns``), returns the
          original ``TriageAgent`` with 3 handoff entries — code byte-
          identical to the Phase 5 implementation.

        Raises ``RuntimeError`` for any partial multi-agent state (e.g.
        ``{triage, order}`` only) so operators see the inconsistency
        immediately rather than silently degrading to the wrong graph.
        """
        cfgs = await AgentRepo(self._db).get_all_by_key()
        present = set(cfgs.keys())
        if present == {"triage"}:
            # Mono path — Ukrainian SupportAgent with all 11 CRM tools
            # (9 baseline + quick-260517-k7a's place_order + get_my_customer_info).
            # Agent.name is the structural identifier ("SupportAgent",
            # ASCII) used by the Agents SDK + admin Phase 6 observability;
            # the human-facing label is the DB ``display_name`` ("Підтримка")
            # which is NOT passed to ``Agent(name=...)``.
            triage_cfg = cfgs["triage"]
            return Agent[AgentContext[AgentKitContext]](
                name="SupportAgent",
                model=triage_cfg.model,
                instructions=triage_cfg.instructions,
                handoffs=[],
                tools=[
                    get_order_status,
                    list_my_orders,
                    get_order_tracking,
                    search_products,
                    get_product,
                    check_availability,
                    cancel_order,
                    create_return,
                    get_return_status,
                    place_order,
                    get_my_customer_info,
                ],
            )
        missing_multi = _MULTI_AGENT_KEYS - present
        if missing_multi:
            raise RuntimeError(
                "agent_configs has partial multi-agent rows: expected "
                "exactly {triage} OR {triage, order, catalog, returns}, "
                f"got {sorted(present)}. Run `make wipe-agents` to reset "
                "to the mono demo or `make seed-agents` after the full "
                "seed entry is restored.",
            )
        # Multi-agent path (byte-identical to Phase 5 implementation).
        order = build_order_agent(
            cfgs["order"].model, cfgs["order"].instructions,
        )
        catalog = build_catalog_agent(
            cfgs["catalog"].model, cfgs["catalog"].instructions,
        )
        returns = build_returns_agent(
            cfgs["returns"].model, cfgs["returns"].instructions,
        )
        return build_triage_agent(
            cfgs["triage"].model,
            cfgs["triage"].instructions,
            order=order,
            catalog=catalog,
            returns=returns,
        )
