"""CrmClient — thin wrapper around httpx.AsyncClient (D-15).

Single-file swap point for commercial forks (Pitfall #14): swap the implementation
to talk to a real CRM by replacing this file alone.

Error semantics: HTTPStatusError -> {"error": status_code, "message": text[:200]}
so the LLM can apologise and recover; PersistRunHooks captures the same error in
tool_calls.error (admin-only). NO automatic retries (D-15) — surfacing errors to
the agent is more useful than silent retry.

Constructed in app/main.py lifespan (plan 05-06); bound to app.state.crm_client;
exposed to tools via AgentKitContext.crm (plan 05-08).
"""
from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ValidationError

from app.crm.schemas import (
    OrderResponse,
    ProductAvailabilityResponse,
    ProductResponse,
    ProductsPage,
    ReturnResponse,
    TrackingResponse,
)


class CrmClient:
    """HTTP wrapper around httpx.AsyncClient — D-15 + Pitfall #14."""

    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    # ---- Order ------------------------------------------------------------

    async def get_order(self, order_id: uuid.UUID) -> dict[str, Any]:
        return await self._json_get(
            f"/api/orders/{order_id}", OrderResponse,
        )

    async def list_orders_by_customer_name(
        self, customer_name: str,
    ) -> dict[str, Any]:
        """List orders by customer name (ILIKE per Phase 2 D-02).

        BL-03: CRM /api/orders returns ``Page[OrderRead]`` — an envelope
        ``{items, total, limit, offset}``, never a bare list. Extract the
        ``items`` field, validate each against ``OrderResponse``, and pass
        the envelope's ``total`` through so the LLM can decide whether to
        ask the user to narrow the query.
        """
        try:
            resp = await self._http.get(
                "/api/orders", params={"customer_name": customer_name},
            )
            resp.raise_for_status()
            page_raw = resp.json()
            items = page_raw.get("items", []) if isinstance(page_raw, dict) else []
            return {
                "orders": [
                    OrderResponse.model_validate(d).model_dump(mode="json")
                    for d in items
                ],
                "total": page_raw.get("total", 0) if isinstance(page_raw, dict) else 0,
            }
        except httpx.HTTPStatusError as exc:
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}

    async def get_order_tracking(self, order_id: uuid.UUID) -> dict[str, Any]:
        return await self._json_get(
            f"/api/orders/{order_id}/tracking", TrackingResponse,
        )

    async def cancel_order(self, order_id: uuid.UUID) -> dict[str, Any]:
        try:
            resp = await self._http.post(f"/api/orders/{order_id}/cancel")
            resp.raise_for_status()
            return OrderResponse.model_validate(resp.json()).model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}

    # ---- Customers (Phase 7.3) -------------------------------------------

    async def lookup_customer(
        self, name: str,
    ) -> dict[str, Any]:
        """Phase 7.3 D-01: idempotent lookup-or-create at CRM by name.

        Returns the parsed CRM response shape::

            {"customer": {"id": "<uuid>", "name": str, "email": str, "created_at": str},
             "created": bool}

        DIVERGES from other CrmClient methods: on httpx.HTTPError we RAISE so the
        /session handler can map to 503 per D-07 ("Identity service unavailable;
        retry"). The other tool-facing methods absorb errors into a
        ``{"error", "message"}`` dict because the LLM downstream needs to recover
        gracefully; the /session caller is HUMAN-interactive and a 503 with retry
        UX is the right surface.
        """
        # Note: deliberately NO try/except — httpx.HTTPError, response.raise_for_status,
        # and JSON parse errors all propagate. The /session handler catches and 503s.
        resp = await self._http.post(
            "/api/customers/lookup", json={"name": name},
        )
        resp.raise_for_status()
        body = resp.json()
        if not isinstance(body, dict) or "customer" not in body or "created" not in body:
            raise httpx.HTTPError(
                f"Unexpected /customers/lookup shape: {body!r}",
            )
        return body

    # ---- Products ---------------------------------------------------------

    async def search_products(
        self,
        *,
        q: str | None = None,
        in_stock: bool | None = None,
        min_price_cents: int | None = None,
        max_price_cents: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if q is not None:
            params["q"] = q
        if in_stock is not None:
            params["in_stock"] = in_stock
        if min_price_cents is not None:
            params["min_price_cents"] = min_price_cents
        if max_price_cents is not None:
            params["max_price_cents"] = max_price_cents
        try:
            resp = await self._http.get("/api/products", params=params)
            resp.raise_for_status()
            return ProductsPage.model_validate(resp.json()).model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}

    async def get_product(self, slug: str) -> dict[str, Any]:
        # WR-02: URL-encode slug before path interpolation. The agent (LLM)
        # supplies slug, which is influenceable by user prompt. httpx does
        # NOT URL-encode path components in base_url + relative path
        # concatenation, so a slug like "../orders/<uuid>" would otherwise
        # be passed verbatim and traverse the CRM API surface.
        return await self._json_get(
            f"/api/products/{quote(slug, safe='')}", ProductResponse,
        )

    async def check_availability(self, slug: str) -> dict[str, Any]:
        # WR-02: URL-encode slug, see get_product rationale.
        return await self._json_get(
            f"/api/products/{quote(slug, safe='')}/availability",
            ProductAvailabilityResponse,
        )

    # ---- Returns ----------------------------------------------------------

    async def create_return(
        self, order_id: uuid.UUID, reason: str,
    ) -> dict[str, Any]:
        try:
            resp = await self._http.post(
                "/api/returns",
                json={"order_id": str(order_id), "reason": reason},
            )
            resp.raise_for_status()
            return ReturnResponse.model_validate(resp.json()).model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}

    async def get_return_status(self, return_id: uuid.UUID) -> dict[str, Any]:
        return await self._json_get(f"/api/returns/{return_id}", ReturnResponse)

    # ---- Internal helper --------------------------------------------------

    async def _json_get(
        self, path: str, model: type[BaseModel],
    ) -> dict[str, Any]:
        try:
            resp = await self._http.get(path)
            resp.raise_for_status()
            return model.model_validate(resp.json()).model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}


def _error_dict(exc: httpx.HTTPStatusError) -> dict[str, Any]:
    return {
        "error": exc.response.status_code,
        "message": exc.response.text[:200],
    }
