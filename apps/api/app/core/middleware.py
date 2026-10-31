import time
import uuid
from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import logger, request_id_ctx

REQUEST_ID_HEADER = "X-Request-ID"


class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Middleware that reads an existing X-Request-ID header or generates a new UUID.
    Sets the request_id in request.state, populates the contextvar for logging,
    and returns X-Request-ID in the response headers.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Read header or generate fresh UUID
        raw_id = request.headers.get(REQUEST_ID_HEADER)
        req_id = raw_id.strip() if raw_id and raw_id.strip() else str(uuid.uuid4())

        # Set in contextvar and request state
        token = request_id_ctx.set(req_id)
        request.state.request_id = req_id

        start_time = time.perf_counter()
        try:
            response = await call_next(request)
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            response.headers[REQUEST_ID_HEADER] = req_id

            logger.info(
                f"{request.method} {request.url.path} -> {response.status_code} ({duration_ms}ms)",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
            return response
        except Exception:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.exception(
                f"Unhandled exception: {request.method} {request.url.path} ({duration_ms}ms)",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": duration_ms,
                },
            )
            raise
        finally:
            request_id_ctx.reset(token)
