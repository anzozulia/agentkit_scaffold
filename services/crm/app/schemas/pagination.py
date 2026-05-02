"""Generic Page[T] envelope for paginated list responses (D-10)."""
from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class Page(BaseModel, Generic[T]):  # noqa: UP046  # Pydantic v2 generic models require explicit Generic[T] inheritance (PATTERNS.md verify gate)
    model_config = ConfigDict(extra="forbid")
    items: list[T]
    total: int
    limit: int
    offset: int
