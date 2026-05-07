"""G1 identity-leak runtime guardrail (AI-SPEC §6 G1).

Canonical source for the forbidden-substring frozenset used by:
- ``services/backend/app/chatkit/server.py::build_input_for_run`` (production
  runtime BLOCK — raises ValueError + increments
  phase74_input_shape_violations_total{reason="identity_leak"} if any
  substring appears in the assembled replay payload).

Phase 7.4 scope (4-entry field-name substrings) — DOES NOT yet replace the
inline copies in:
- ``services/backend/tests/test_phase_7_3_identity_e2e.py:56-64`` (Phase 7.3
  regression test — keeps its inline copy unchanged)
- ``services/backend/tests/test_phase_7_4_identity_regression.py`` (Phase 7.4
  regression test — keeps its inline copy because the test verifies
  independence from production code per the canonical separation-of-test-
  and-production-state pattern; if production code accidentally diverged
  from "the 4 forbidden field names", the test would still catch it
  because the test's own inline set is what's swept against the persisted
  payload — this is intentional belt-and-suspenders, NOT drift)

DEFERRED-PHASE-8: per_customer_foreign_identifier_sweep — AI-SPEC §6 G1
also specifies a per-customer foreign-identifier sweep (``customer_email``,
``order_id`` of customers OTHER THAN the current request's
RequestContext.customer_id). That richer sweep requires per-request
enumeration of "all-customer identifiers EXCEPT mine" and is OUT OF
Phase 7.4 scope — single-tenant demo has no foreign customers, so the
runtime risk is zero. Forks running multi-tenant production extend the
sweep at fork-time per FORK_CHECKLIST.md.
"""
from __future__ import annotations

# Phase 7.4 scope: the 4 field-name substrings hoisted verbatim from
# ``services/backend/tests/test_phase_7_3_identity_e2e.py:56-64``. These are
# the forbidden field names that must NEVER appear in ``function_call_item``
# arguments (Phase 7.3 D-12 / D-14 invariant). DO NOT modify entries; do NOT
# extend; AI-SPEC §5 fixture #4's "12 entries" expectation is future-extension
# scope, NOT Phase 7.4 scope (W4).
FORBIDDEN_IDENTITY_SUBSTRINGS: frozenset[str] = frozenset({
    "customer_id",
    "customer_name",
    "user_id",
    "user_name",
})
