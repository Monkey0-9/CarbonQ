"""Gateway middleware: request IDs, structured logging, security headers."""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("carbonq.gateway")


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID", uuid.uuid4().hex[:12])
        t0 = time.perf_counter()
        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            from carbonq.core.metrics import metrics_collector

            metrics_collector.record_request(500)
            logger.exception(
                "request_id=%s %s %s failed", request_id, request.method, request.url.path
            )
            raise

        from carbonq.core.metrics import metrics_collector

        metrics_collector.record_request(status_code)
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        logger.info(
            "request_id=%s method=%s path=%s status=%s latency_ms=%s",
            request_id,
            request.method,
            request.url.path,
            status_code,
            latency_ms,
        )
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response
