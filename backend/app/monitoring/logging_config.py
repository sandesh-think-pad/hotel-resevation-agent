"""Structured JSON logging with request/session correlation via contextvars.

Deliberately not wired to Prometheus/Grafana/LangSmith/OpenTelemetry for this
MVP (see docs/architecture.md) — this is stdout JSON logs plus the DB-backed
metrics_events table (app/monitoring/metrics_store equivalents live in
app/db/crud.py's record_metrics_event), which is enough to demo real
observability without standing up an external stack.
"""

import logging
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


def configure_logging() -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=str(uuid.uuid4()), path=request.url.path)
        logger = structlog.get_logger("http")
        logger.info("request_start", method=request.method)
        response = await call_next(request)
        logger.info("request_end", status_code=response.status_code)
        return response
