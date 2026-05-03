"""Structlog config + 3 contextvar slots (request_id, conversation_id, turn_id) + ASGI middleware.

D-11: Phase 3 sets request_id on every HTTP request via ASGI middleware.
Phase 4 sets conversation_id in the ChatKit handler. Phase 5 sets turn_id in
PersistRunHooks.on_agent_start. Pre-staging all 3 contextvars + the processor
in Phase 3 means Phase 4/5 just `.set()` the contextvar — no retrofit of the
logging config.

settings.log_format == 'json' (default) emits JSON to stdout.
settings.log_format == 'console' emits a colored renderer for dev iteration.

Logging hygiene: this module DOES NOT redact specific keys (no PII allowlist
in v1). The convention is "don't log secrets" — Plan 10 grep gate scans the
codebase for known forbidden tokens (JWT body content, password fields,
Authorization headers).
"""
from __future__ import annotations

import logging
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from contextvars import ContextVar
from typing import Any

import structlog

from app.settings import Settings

# Pre-staged correlation slots — Phase 4/5 just .set() these.
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
conversation_id_var: ContextVar[str | None] = ContextVar("conversation_id", default=None)
turn_id_var: ContextVar[str | None] = ContextVar("turn_id", default=None)


def _add_correlation_ids(
    _logger: Any, _method_name: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    """structlog processor: copy contextvars onto every log line; omit None."""
    if (rid := request_id_var.get()) is not None:
        event_dict["request_id"] = rid
    if (cid := conversation_id_var.get()) is not None:
        event_dict["conversation_id"] = cid
    if (tid := turn_id_var.get()) is not None:
        event_dict["turn_id"] = tid
    return event_dict


def configure_structlog(settings: Settings) -> None:
    """Called from app/main.py lifespan startup (BEFORE engine init).

    Idempotent: calling twice produces the same logger config (structlog.configure
    is overwrite semantics; the second call wins).
    """
    renderer: Any = (
        structlog.processors.JSONRenderer()
        if settings.log_format == "json"
        else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _add_correlation_ids,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelNamesMapping()[settings.log_level],
        ),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


# ASGI middleware as a closure — used by Plan 08 main.py.
def make_correlation_id_middleware() -> Callable[..., Awaitable[Any]]:
    """Returns an ASGI middleware that sets request_id_var on every HTTP request.

    Plan 08 wires this via FastAPI's `app.middleware('http')(...)` decorator or
    via `app.add_middleware(BaseHTTPMiddleware, dispatch=...)`. The middleware
    factory pattern keeps this module self-contained and testable.
    """
    async def correlation_id_middleware(
        request: Any, call_next: Callable[..., Awaitable[Any]]
    ) -> Any:
        request_id = uuid.uuid4().hex
        token = request_id_var.set(request_id)
        try:
            response = await call_next(request)
            return response
        finally:
            request_id_var.reset(token)

    return correlation_id_middleware
