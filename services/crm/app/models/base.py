"""DeclarativeBase + single-tenant sentinel per ADR 0001.

CRITICAL (Pitfall #14): This `Base` is SEPARATE from any future backend `Base`.
NEVER imported by services/backend/. The architectural seam is verified by
tests/test_no_backend_import.py (Plan 10).
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import DeclarativeBase

# The single-tenant sentinel from ADR 0001. The same value the backend uses;
# document this in the file so any change is a coordinated edit across services.
SINGLE_TENANT_ORG_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class Base(DeclarativeBase):
    """The CRM's own DeclarativeBase. NEVER imported by services/backend/.
    Pitfall #14 verified by tests/test_no_backend_import.py.
    """
    pass
