"""Re-exports of Pydantic schemas for /api routers.

Importers can do `from app.schemas import OrderRead, ReturnRead` etc.
"""
from __future__ import annotations

from app.schemas.customers import CustomerRead
from app.schemas.orders import OrderCreate, OrderItemCreate, OrderItemRead, OrderRead
from app.schemas.pagination import Page
from app.schemas.products import ProductRead
from app.schemas.returns import ReturnCreate, ReturnRead

__all__ = [
    "CustomerRead",
    "OrderCreate",
    "OrderItemCreate",
    "OrderItemRead",
    "OrderRead",
    "Page",
    "ProductRead",
    "ReturnCreate",
    "ReturnRead",
]
