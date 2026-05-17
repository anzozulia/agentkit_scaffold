"""CrmClient — thin wrapper around httpx.AsyncClient (D-15).

Single-file swap point for commercial forks (Pitfall #14): swap the implementation
to talk to a real CRM by replacing this file alone.

Error semantics: HTTPStatusError -> {"error": status_code, "message": text[:200]}
so the LLM can apologise and recover; PersistRunHooks captures the same error in
tool_calls.error (admin-only). NO automatic retries (D-15) — surfacing errors to
the agent is more useful than silent retry.

Constructed in app/main.py lifespan (plan 05-06); bound to app.state.crm_client;
exposed to tools via AgentKitContext.crm (plan 05-08).

Phase 7.3 (Discretion #2): per-tool ownership scoping. The 5 order/return-shaped
methods (``get_order``, ``get_order_tracking``, ``cancel_order``, ``create_return``,
``get_return_status``) take ``expected_customer_id`` and short-circuit to the
canonical 404-shape ``{"error": "order_not_found", "message": "Order not found"}``
when the response's ``customer_id`` does not match the expected one. Existence-
leak prevention: the LLM cannot distinguish "order doesn't exist" from "order
belongs to a different customer."

Phase 7.3 also renames ``list_orders_by_customer_name`` → ``list_my_orders`` and
drops ``q`` / renames ``*_price_cents`` from ``search_products``.
"""
from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ValidationError

from app.crm.schemas import (
    CustomerResponse,
    OrderResponse,
    ProductAvailabilityResponse,
    ProductResponse,
    ProductsTruncatedPage,
    ReturnResponse,
    TrackingResponse,
)


def _owner_mismatch_dict_order() -> dict[str, Any]:
    """Phase 7.3 Discretion #2: return the canonical order 404-shape so the LLM
    cannot distinguish 'order doesn't exist' from 'order belongs to a
    different customer' (existence-leak prevention).

    BL-03: a 404 response from CRM is also re-mapped to this shape in
    ``get_order`` and ``cancel_order`` so genuine-missing and cross-customer
    paths are byte-for-byte identical. ``get_order_tracking`` inherits the
    normalisation transitively via its ``get_order`` ownership pre-check.
    """
    return {"error": "order_not_found", "message": "Order not found"}


def _owner_mismatch_dict_return() -> dict[str, Any]:
    """Phase 7.3 Discretion #2 + BL-03: distinct return-flavoured canonical
    404-shape. Previously the order 404-shape was reused for return mismatches,
    which (a) was misleading ("Order not found" for a return) and (b) wrote
    the same canned message across two unrelated code paths (a smell that
    becomes exploitable if the order message ever changes).

    A normalised 404 response from CRM in ``get_return_status`` /
    ``create_return`` is also re-mapped to this shape so genuine-missing and
    cross-customer return paths are byte-for-byte identical.
    """
    return {"error": "return_not_found", "message": "Return not found"}


# Backwards-compat alias kept temporarily to surface any caller still using
# the old name during the BL-03 sweep. New callers MUST use the explicit
# ``_owner_mismatch_dict_order`` / ``_owner_mismatch_dict_return`` helpers.
_owner_mismatch_dict = _owner_mismatch_dict_order


def _safe_detail(exc: httpx.HTTPStatusError) -> str | None:
    """Defensively extract ``response.json().get("detail")`` for the new
    quick-260517-k7a place_order error normalisation.

    FastAPI emits 4xx bodies as ``{"detail": "..."}`` by default; returns
    ``None`` when the body is not valid JSON or the ``detail`` key is missing.
    This lets ``place_order`` surface a stable upstream message string to
    the LLM without echoing arbitrary upstream wording when the body shape
    drifts.
    """
    try:
        body = exc.response.json()
    except (ValueError, TypeError):
        return None
    if not isinstance(body, dict):
        return None
    detail = body.get("detail")
    return detail if isinstance(detail, str) else None


class CrmClient:
    """HTTP wrapper around httpx.AsyncClient — D-15 + Pitfall #14."""

    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    # ---- Order ------------------------------------------------------------

    async def get_order(
        self,
        order_id: uuid.UUID,
        *,
        expected_customer_id: uuid.UUID,    # Phase 7.3 Discretion #2
    ) -> dict[str, Any]:
        """Phase 7.3: per-tool ownership scoping. Returns the canonical 404-shape
        when ``response.customer_id != expected_customer_id`` (no existence leak).

        BL-03: a 404 from CRM is ALSO normalised to the canonical owner-mismatch
        shape so that "order doesn't exist" and "order belongs to another
        customer" are byte-for-byte indistinguishable from the LLM's view.
        Without this normalisation the upstream "Order X not found" string
        leaked verbatim and the LLM could distinguish the two cases by message
        wording — defeating D-Discretion #2's locked "no existence leak."
        """
        try:
            resp = await self._http.get(f"/api/orders/{order_id}")
            resp.raise_for_status()
            order = OrderResponse.model_validate(resp.json())
            if order.customer_id != expected_customer_id:
                return _owner_mismatch_dict_order()
            return order.model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return _owner_mismatch_dict_order()
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}

    async def list_my_orders(
        self, *, customer_id: uuid.UUID,
    ) -> dict[str, Any]:
        """Phase 7.3 — replaces list_orders_by_customer_name.

        Uses the existing GET /api/orders?customer_id=<uuid> filter (Phase 2
        D-02). Returns ``{"orders": [...], "total": int}`` envelope (LLM-facing).
        """
        try:
            resp = await self._http.get(
                "/api/orders", params={"customer_id": str(customer_id)},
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

    async def get_order_tracking(
        self,
        order_id: uuid.UUID,
        *,
        expected_customer_id: uuid.UUID,    # Phase 7.3 Discretion #2
    ) -> dict[str, Any]:
        """Phase 7.3: ownership-check via parent order, then fetch tracking.
        TrackingResponse has no customer_id; the cleanest seam is a two-step
        fetch (RESEARCH §"Tool Signature Sweep" — recommended approach).
        """
        # Step 1: ownership check via the existing get_order method.
        owner_check = await self.get_order(
            order_id, expected_customer_id=expected_customer_id,
        )
        if isinstance(owner_check, dict) and "error" in owner_check:
            return owner_check  # propagates the 404-shape or upstream error
        # Step 2: actual tracking fetch.
        return await self._json_get(
            f"/api/orders/{order_id}/tracking", TrackingResponse,
        )

    async def cancel_order(
        self,
        order_id: uuid.UUID,
        *,
        expected_customer_id: uuid.UUID,    # Phase 7.3 Discretion #2
    ) -> dict[str, Any]:
        """Phase 7.3: do an ownership pre-check before the side-effecting POST
        (don't cancel orders the user doesn't own — Spoofing/Tampering threat).

        BL-02: the defence-in-depth post-check fires only on the 200-OK path.
        On a 4xx response from CRM (e.g., 409 "already cancelled"), the
        upstream error text would otherwise leak verbatim through
        ``_error_dict(exc)`` — exposing the order's actual state and customer
        details across customers if a TOCTOU race reassigned ``customer_id``
        between the pre-check and the POST. Today's CRM does not reassign
        ``customer_id`` on orders, but the defence-in-depth comment
        anticipates this exact race; with the success-only post-check, a
        same-second concurrent reassignment + non-ownership-flavoured 4xx
        would have leaked the foreign customer's order state.

        The fix: on httpx.HTTPStatusError from the POST, re-verify ownership
        via ``get_order(..., expected_customer_id=...)``. ``get_order`` now
        normalises 404 to the canonical owner-mismatch shape (BL-03), so the
        recheck collapses both the "order missing" and "owner mismatch"
        cases into the indistinguishable canonical 404. If the recheck still
        confirms ownership, the POST 4xx is a legitimate non-ownership error
        against the user's own order (e.g., "already cancelled") and
        ``_error_dict(exc)`` is surfaced as before.

        BL-03: the post-check on the success path uses the renamed helper
        (``_owner_mismatch_dict_order``).
        """
        pre = await self.get_order(
            order_id, expected_customer_id=expected_customer_id,
        )
        if isinstance(pre, dict) and "error" in pre:
            return pre
        try:
            resp = await self._http.post(f"/api/orders/{order_id}/cancel")
            resp.raise_for_status()
            order = OrderResponse.model_validate(resp.json())
            if order.customer_id != expected_customer_id:
                # Defence-in-depth post-check.
                return _owner_mismatch_dict_order()
            return order.model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            # BL-02: re-verify ownership before surfacing CRM's error text.
            # Avoids leaking order-state details across customers if the POST
            # 4xx'd for a non-ownership reason. ``get_order`` normalises 404
            # to the canonical owner-mismatch shape (BL-03), so the recheck
            # collapses "order missing" and "owner mismatch" into the same
            # indistinguishable canonical 404.
            recheck = await self.get_order(
                order_id, expected_customer_id=expected_customer_id,
            )
            if (
                isinstance(recheck, dict)
                and recheck.get("error") == "order_not_found"
            ):
                return recheck
            # Pre-check passed AND recheck still confirms ownership: the 4xx
            # is a legitimate non-ownership error against the user's own
            # order (e.g., "already cancelled"). Surface the upstream shape.
            if exc.response.status_code == 404:
                # Belt-and-braces: even when the recheck confirms ownership,
                # never surface a verbatim 404 message — keep the canonical
                # shape so the ``cancel_order`` 4xx path is identical to the
                # ``get_order`` 4xx path.
                return _owner_mismatch_dict_order()
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}

    async def place_order(
        self,
        *,
        customer_id: uuid.UUID,
        items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Quick-260517-k7a — place a new order for the bound customer.

        Mirrors ``cancel_order``'s error-handling shape (BL-03 / Phase 7.3 D-12):
        identity is NOT a tool argument — ``customer_id`` comes from ctx via the
        tool wrapper in ``crm_tools/order.py``.

        Error contract surfaced to the LLM:
        - 404 -> ``{"error": "unknown_product", "message": ...}`` (or upstream detail)
        - 409 -> ``{"error": "out_of_stock", "message": ...}``
        - 422 -> ``{"error": "validation_error", "message": ...}`` (item-count / quantity bounds)
        - other 4xx/5xx -> ``_error_dict(exc)``
        - transport / contract drift -> existing canonical shapes.

        Defence-in-depth: if the response's ``customer_id`` does not match the
        expected one, return the canonical owner-mismatch order shape (the same
        BL-03 invariant ``cancel_order`` enforces on the success path).
        """
        try:
            resp = await self._http.post(
                "/api/orders",
                json={"customer_id": str(customer_id), "items": items},
            )
            resp.raise_for_status()
            order = OrderResponse.model_validate(resp.json())
            if order.customer_id != customer_id:
                # Defence-in-depth — shouldn't happen on success but mirrors
                # cancel_order's BL-03 invariant.
                return _owner_mismatch_dict_order()
            return order.model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return {
                    "error": "unknown_product",
                    "message": _safe_detail(exc) or "Unknown product",
                }
            if exc.response.status_code == 409:
                return {
                    "error": "out_of_stock",
                    "message": _safe_detail(exc) or "Out of stock",
                }
            if exc.response.status_code == 422:
                return {
                    "error": "validation_error",
                    "message": _safe_detail(exc) or "Invalid order",
                }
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
            # WR-02: never log the raw CRM body — a misconfigured CRM could
            # return SQL error text containing other customers' names / email
            # / PII, which would land verbatim in tracebacks + structured logs.
            # Surface only the type and (when dict) the top-level key set, both
            # truncated to a hard ceiling so a pathological body cannot blow
            # the log budget.
            shape_hint: str
            if isinstance(body, dict):
                shape_hint = f"dict keys={sorted(body.keys())!r}"[:200]
            else:
                shape_hint = f"type={type(body).__name__}"
            raise httpx.HTTPError(
                f"Unexpected /customers/lookup shape: {shape_hint}",
            )
        return body

    async def get_customer(self, customer_id: uuid.UUID) -> dict[str, Any]:
        """Quick-260517-k7a — fetch the bound customer's profile fields.

        Mirrors the plain-GET shape of ``_json_get`` but uses ``CustomerResponse``
        (which is NOT pre-imported into _json_get's site). 404 surfaces a
        stable ``customer_not_found`` shape; other 4xx/5xx flow through
        ``_error_dict``.
        """
        try:
            resp = await self._http.get(f"/api/customers/{customer_id}")
            resp.raise_for_status()
            cust = CustomerResponse.model_validate(resp.json())
            return cust.model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return {
                    "error": "customer_not_found",
                    "message": "No record for this customer",
                }
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}

    # ---- Products ---------------------------------------------------------

    async def search_products(
        self,
        *,
        in_stock: bool | None = None,
        min_price: int | None = None,
        max_price: int | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Phase 7.3 D-08/D-09/D-10/D-11: structured filters only (no q);
        rename *_price_cents → *_price; passthrough envelope."""
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if in_stock is not None:
            params["in_stock"] = in_stock
        if min_price is not None:
            params["min_price"] = min_price
        if max_price is not None:
            params["max_price"] = max_price
        try:
            resp = await self._http.get("/api/products", params=params)
            resp.raise_for_status()
            return ProductsTruncatedPage.model_validate(resp.json()).model_dump(mode="json")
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
        self,
        order_id: uuid.UUID,
        reason: str,
        *,
        expected_customer_id: uuid.UUID,    # Phase 7.3 Discretion #2
    ) -> dict[str, Any]:
        """Phase 7.3: ownership-check via parent order BEFORE creating; the
        CRM POST /returns will succeed regardless of the requesting agent's
        bound customer (CRM is generic; backend enforces).

        BL-03: on POST 4xx, normalise 404s to the canonical return-flavoured
        owner-mismatch shape. Mirrors ``cancel_order``'s defence-in-depth
        treatment so the LLM can't distinguish a genuinely-missing parent
        order, an already-returned order, or an attempt against a foreign
        customer's order by reading the upstream error text.
        """
        pre = await self.get_order(
            order_id, expected_customer_id=expected_customer_id,
        )
        if isinstance(pre, dict) and "error" in pre:
            return pre
        try:
            resp = await self._http.post(
                "/api/returns",
                json={"order_id": str(order_id), "reason": reason},
            )
            resp.raise_for_status()
            ret = ReturnResponse.model_validate(resp.json())
            # The CRM-side ReturnRead now carries customer_id (D-20); double-check.
            if ret.customer_id != expected_customer_id:
                return _owner_mismatch_dict_return()
            return ret.model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return _owner_mismatch_dict_return()
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}

    async def get_return_status(
        self,
        return_id: uuid.UUID,
        *,
        expected_customer_id: uuid.UUID,    # Phase 7.3 Discretion #2
    ) -> dict[str, Any]:
        """Phase 7.3: ownership check via the new ReturnResponse.customer_id
        field (D-20).

        BL-03: a 404 from CRM is normalised to the canonical return-flavoured
        owner-mismatch shape so genuinely-missing-return and
        cross-customer-return are byte-for-byte indistinguishable. Previously
        the LLM could distinguish them by message wording ("Return X not
        found" verbatim from CRM vs the locked "Return not found" mismatch
        message), defeating D-Discretion #2's "no existence leak" contract.

        BL-03 also switches the mismatch helper from the order-flavoured
        ``_owner_mismatch_dict`` to the return-flavoured
        ``_owner_mismatch_dict_return`` so the message no longer says "Order
        not found" for a return.
        """
        try:
            resp = await self._http.get(f"/api/returns/{return_id}")
            resp.raise_for_status()
            ret = ReturnResponse.model_validate(resp.json())
            if ret.customer_id != expected_customer_id:
                return _owner_mismatch_dict_return()
            return ret.model_dump(mode="json")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return _owner_mismatch_dict_return()
            return _error_dict(exc)
        except httpx.HTTPError as exc:
            return {"error": "transport_error", "message": str(exc)[:200]}
        except ValidationError as exc:
            return {"error": "contract_drift", "message": str(exc)[:200]}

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
