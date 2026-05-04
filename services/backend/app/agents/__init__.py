"""Phase 5 agents package — Triage + 3 specialist subagents using OpenAI Agents SDK
natively (no wrappers per CLAUDE.md). Submodules:

- ``constants`` — D-06 max_turns, D-03 anti-halluc directives, D-04 default model IDs.
- ``subagents/{order_lookup,catalog,returns}`` — per-subagent factory functions (plan 05-04).
- ``triage`` — Triage agent factory (plan 05-04).
- ``repo`` — AgentRepo (single SELECT for the 4 agent_configs rows) (plan 05-04).
- ``factory`` — AgentFactory (per-request rebuild, AI-05 SC3) (plan 05-04).
- ``seed`` — upsert_agents (D-22 idempotent batch upsert) (plan 05-04).
- ``hooks`` — PersistRunHooks (single observability seam, OBS-01..OBS-03) (plan 05-05).
"""
from __future__ import annotations
