"""DeclarativeBase + single-tenant sentinel per ADR 0001.

CRITICAL (Pitfall #14): This `Base` is SEPARATE from any future CRM `Base`.
NEVER imported by services/crm/. The architectural seam is verified by
tests/test_no_crm_import.py (Plan 10) — mirror of services/crm/tests/test_no_backend_import.py.
The SINGLE_TENANT_ORG_ID constant value is the SAME as the CRM's. If it ever
changes, that is a coordinated edit across services/backend/ and services/crm/.
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import DeclarativeBase

# The single-tenant sentinel from ADR 0001. The same value the CRM uses;
# coordinated edit if it ever changes.
SINGLE_TENANT_ORG_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


class Base(DeclarativeBase):
    """The backend's own DeclarativeBase. NEVER imported by services/crm/.
    Pitfall #14 verified by tests/test_no_crm_import.py.
    """
    pass
