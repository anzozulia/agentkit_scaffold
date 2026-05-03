"""Async session dependency for FastAPI routes (backend).

Pattern 4 (RESEARCH §Pattern 4 lines 470-501) + Pitfall #8 mitigation:
- session is yielded inside `async with` (per-request scope, never held across requests)
- rollback on any exception, commit on success
- SessionDep is the type alias every router endpoint uses

D-14: verbatim port of services/crm/app/db.py. WS session pattern (Pitfall 8
trap 3) is NOT addressed here; deferred to Phase 6 when WS handler lands.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def get_sessionmaker(request: Request) -> async_sessionmaker[AsyncSession]:
    return request.app.state.sessionmaker  # type: ignore[no-any-return]


async def get_session(
    sessionmaker: Annotated[async_sessionmaker[AsyncSession], Depends(get_sessionmaker)],
) -> AsyncIterator[AsyncSession]:
    async with sessionmaker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Type alias for routers
SessionDep = Annotated[AsyncSession, Depends(get_session)]
