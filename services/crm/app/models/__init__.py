"""Re-export every model module so alembic/env.py picks up Base.metadata.

DO NOT remove unused-import warnings here — these imports are load-bearing
for Alembic autogenerate (Plan 05). The `__all__` makes intent explicit.
"""
from __future__ import annotations

from app.models import customer, order, product, return_  # noqa: F401
from app.models.base import SINGLE_TENANT_ORG_ID, Base

__all__ = ["Base", "SINGLE_TENANT_ORG_ID", "customer", "order", "product", "return_"]
