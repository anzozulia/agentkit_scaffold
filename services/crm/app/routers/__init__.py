"""Re-exports of FastAPI routers for app/main.py.

Stub routers landed in Plan 06; full endpoint bodies in Plan 07.
"""
from __future__ import annotations

from app.routers import customers, health, orders, products, returns

__all__ = ["customers", "health", "orders", "products", "returns"]
