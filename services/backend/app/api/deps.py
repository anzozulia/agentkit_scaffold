"""Shared FastAPI dependency aliases.

D-10: Phase 3 establishes SessionDep + AdminDep. Phase 6 sub-routers
(/conversations, /agents, /stats) import from here for consistency.

Definitions live in app/db.py (SessionDep) and app/auth/dependencies.py (AdminDep)
to avoid circular imports — this module is purely a re-export.
"""
from __future__ import annotations

from app.auth.dependencies import AdminDep
from app.db import SessionDep

__all__ = ["AdminDep", "SessionDep"]
