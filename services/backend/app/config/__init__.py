"""app.config — config-related constants used at runtime by the request hot path.

Currently holds:
- identity_guard: G1 forbidden-substring frozenset (Phase 7.4)

Future commercial forks will add more here (per-tenant config, fork-side
identity registries). Re-exports stay narrow on purpose; avoid wildcard
re-exports to keep import-time graphs auditable.
"""
from __future__ import annotations

from app.config.identity_guard import FORBIDDEN_IDENTITY_SUBSTRINGS

__all__ = ["FORBIDDEN_IDENTITY_SUBSTRINGS"]
