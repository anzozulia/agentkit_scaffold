"""Per-subagent factory modules (AI-01).

Each module exposes a single ``build_<name>_agent(model, instructions)`` function
returning a native :class:`agents.Agent`. The Triage factory
(``app/agents/triage.py``) wires them via ``handoffs=[...]`` for one-way
topology (AI-02).
"""
from __future__ import annotations
