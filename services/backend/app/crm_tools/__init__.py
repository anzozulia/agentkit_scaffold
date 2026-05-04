"""CRM coupling boundary (Pitfall #14 deletable seam).

This package is the ONLY allowed wrapper area for CRM coupling per CLAUDE.md
"Conventions". Each module here defines ``function_tool``-decorated callables
that wrap ``ctx.context.request_context.crm.<method>(...)`` calls (D-15) — the
LLM-visible tool surface for the 3 specialist subagents.

Per D-13 + AI-03:

- ``order.py`` — 3 read-only tools (Order Lookup specialist).
- ``catalog.py`` — 3 read-only tools (Catalog specialist).
- ``returns.py`` — 3 tools (2 mutating + 1 read; ONLY mutating subagent —
  Pitfall #10).

A commercial fork that swaps the dummy CRM for a real one rewrites THIS
package alone (Phase 1 FORK_CHECKLIST §1). The agents themselves stay
unchanged.
"""
from __future__ import annotations
