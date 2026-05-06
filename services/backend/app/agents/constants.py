"""Phase 5 agents constants — D-06 max_turns, D-03 anti-hallucination directives,
D-04 default seed model IDs.

DO NOT change MAX_TURNS_PER_RUN without re-discussion; user-locked at D-06.
DO NOT change the anti-halluc directive wording without re-discussion (D-03 user-locked).
DO NOT change the default model IDs without re-discussion (D-04 user-locked).

These constants are the single source of truth — ``app/agents/seed.py`` reads them
to build seeded ``AgentConfig.instructions``; ``app/chatkit/server.py`` reads
MAX_TURNS_PER_RUN inside ``respond()`` via the plan-05-08 swap.
"""
from __future__ import annotations

__all__ = [
    "ANTI_HALLUC_SUBAGENT",
    "ANTI_HALLUC_TRIAGE",
    "DEFAULT_SUBAGENT_MODEL",
    "DEFAULT_TRIAGE_MODEL",
    "IDENTITY_BINDING_DIRECTIVE",
    "MAX_TURNS_PER_RUN",
]

# D-06 user-locked. Applied via Runner.run_streamed(..., max_turns=MAX_TURNS_PER_RUN).
MAX_TURNS_PER_RUN: int = 20

# D-03 anti-hallucination directive — appended verbatim to every subagent's
# instructions. Soft-instruction-at-the-end position is what OpenAI's
# prompt-engineering guidance flags as the position the model weights most
# reliably for behaviour modification.
ANTI_HALLUC_SUBAGENT: str = (
    "If you don't know an answer or the tools don't return the data needed, "
    "say so plainly — do not invent order IDs, prices, customer names, or "
    "return policies."
)

# D-03 triage variant — different failure mode (wrong-routing rather than
# fact-fabrication).
ANTI_HALLUC_TRIAGE: str = (
    "If you're unsure which specialist should handle the request, ask one "
    "short clarifying question rather than guess."
)

# D-04 default seed model IDs — referenced by app/agents/seed.py (plan 05-04)
# and the D-14 fallback list in app/main.py lifespan (plan 05-06).
DEFAULT_TRIAGE_MODEL: str = "gpt-5.4"
DEFAULT_SUBAGENT_MODEL: str = "gpt-5.4-mini"


# D-12 (Phase 7.3) user-locked identity-binding directive — prepended to every
# seeded agent's instructions on its own paragraph at the START. Co-exists with
# the Phase 5 D-03 ANTI_HALLUC_* tail at the END.
#
# Wording is verbatim from CONTEXT.md D-12; do NOT paraphrase. Adjusting this
# constant requires a re-discussion (D-12 is LOCKED).
IDENTITY_BINDING_DIRECTIVE: str = (
    "You are responding on behalf of the user you are chatting with. "
    "Their identity is bound to this conversation automatically — your "
    "tools already know who is asking. Do NOT ask the user for their "
    "name, customer id, or any field that identifies them, and do NOT "
    "include such fields when calling tools. For example, do not say "
    "'What is your name?' or 'Can I have your customer id?' — call "
    "list_orders or place_return directly. You may still ask about a "
    "specific order id when the user mentions an order they did not "
    "place themselves."
)
