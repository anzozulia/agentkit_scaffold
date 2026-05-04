"""Phase 6 admin repos package — D-49.

Holds the SQL behind the admin REST + WS surface:

- ConversationRepo (list + detail)        — REST-01 / REST-02 / D-26..D-30 / D-40
- StatsRepo (overview aggregations)        — REST-05 / D-31..D-34 / D-54..D-55
- AgentRepo (stays at app/agents/repo.py)  — extended in plan 06-04 with list_all/
                                              get_by_key/update_by_key methods.
                                              Re-exported here for symmetry only;
                                              no Phase 5 churn (researcher recommendation).

Each repo follows the single-SELECT-fat-repo pattern from app/agents/repo.py:
- Constructor takes `AsyncSession`
- Private `_db` attr; methods build statements with `select(...)`
  + `.where(org_id == SINGLE_TENANT_ORG_ID)`
- ADR 0001 filter on EVERY SELECT/UPDATE
"""
from __future__ import annotations

from app.agents.repo import AgentRepo  # extend-in-place per researcher D-49
from app.persistence.repos.conversation import ConversationRepo
from app.persistence.repos.stats import StatsRepo

__all__ = ["AgentRepo", "ConversationRepo", "StatsRepo"]
