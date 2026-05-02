"""Re-export every model module so alembic/env.py picks up Base.metadata.

DO NOT remove unused-import warnings here — these imports are load-bearing
for Alembic autogenerate (Plan 05). Task 3 of Plan 04 finalises the export list
once order.py and return_.py exist.
"""
from __future__ import annotations

from app.models import customer, product  # noqa: F401  (Plan 04 Task 3 adds: order, return_)
from app.models.base import SINGLE_TENANT_ORG_ID, Base

__all__ = ["Base", "SINGLE_TENANT_ORG_ID", "customer", "product"]
