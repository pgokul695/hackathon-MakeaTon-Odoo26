import http
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_current_request_id, logger


class AppError(Exception):
    """Base application exception with explicit error code, message, and HTTP status."""

    def __init__(
        self,
        message: str,
        code: str = "APPLICATION_ERROR",
        status_code: int = 400,
        details: Any = None,
    ):
        display_msg = f"[{code}] {message}" if code and code not in message else message
        super().__init__(display_msg)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class AuthenticationError(AppError):
    def __init__(
        self,
        message: str = "Invalid credentials",
        code: str = "AUTHENTICATION_FAILED",
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code=code,
            status_code=401,
            details=details,
        )


class AccountLockedError(AppError):
    def __init__(
        self,
        message: str = "Too many failed attempts. Please try again later.",
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code="ACCOUNT_LOCKED",
            status_code=401,
            details=details,
        )


class ForbiddenError(AppError):
    def __init__(
        self,
        message: str = "You do not have permission to perform this action",
        code: str = "FORBIDDEN",
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code=code,
            status_code=403,
            details=details,
        )


class NotFoundError(AppError):
    def __init__(
        self,
        message: str = "Resource not found",
        code: str = "NOT_FOUND",
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code=code,
            status_code=404,
            details=details,
        )


class ConflictError(AppError):
    def __init__(
        self,
        message: str = "Resource already exists",
        code: str = "CONFLICT",
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code=code,
            status_code=409,
            details=details,
        )


class ValidationError(AppError):
    def __init__(
        self,
        message: str = "Validation failed",
        code: str = "VALIDATION_ERROR",
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code=code,
            status_code=422,
            details=details,
        )


class InvalidCursorError(AppError):
    def __init__(
        self,
        message: str = "Invalid or tampered pagination cursor.",
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code="INVALID_CURSOR",
            status_code=400,
            details=details,
        )


class RateLimitExceededError(AppError):
    def __init__(
        self,
        message: str = "Too many requests. Please try again later.",
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code="RATE_LIMIT_EXCEEDED",
            status_code=429,
            details=details,
        )


class ServiceUnavailableError(AppError):
    def __init__(
        self,
        message: str = "Service unavailable",
        code: str = "SERVICE_UNAVAILABLE",
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code=code,
            status_code=503,
            details=details,
        )


class StripeNotConfiguredError(ServiceUnavailableError):
    def __init__(
        self,
        message: str = (
            "Stripe is not configured in this environment. Set STRIPE_SECRET_KEY to enable."
        ),
        details: Any = None,
    ):
        super().__init__(
            message=message,
            code="STRIPE_NOT_CONFIGURED",
            details=details,
        )


class TokenExpiredError(AppError):
    def __init__(self, message: str = "Token has expired", details: Any = None):
        super().__init__(
            message=message,
            code="TOKEN_EXPIRED",
            status_code=401,
            details=details,
        )


class TokenInvalidError(AppError):
    def __init__(self, message: str = "Token is invalid", details: Any = None):
        super().__init__(
            message=message,
            code="TOKEN_INVALID",
            status_code=401,
            details=details,
        )


def _extract_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", None) or get_current_request_id() or "unknown"


def build_error_envelope(
    code: str,
    message: str,
    details: Any = None,
    request_id: str = "unknown",
) -> dict[str, Any]:
    encoded_details = jsonable_encoder(details) if details is not None else None
    return {
        "error": {
            "code": code,
            "message": message,
            "details": encoded_details,
            "request_id": request_id,
        }
    }


def register_error_handlers(app: FastAPI) -> None:
    """Register uniform error handlers for all exceptions."""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        req_id = _extract_request_id(request)
        logger.warning(
            f"Validation error on {request.method} {request.url.path}: {exc.errors()}",
            extra={"request_id": req_id, "errors": exc.errors()},
        )
        return JSONResponse(
            status_code=422,
            content=build_error_envelope(
                code="VALIDATION_ERROR",
                message="Request validation failed",
                details=exc.errors(),
                request_id=req_id,
            ),
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        req_id = _extract_request_id(request)
        logger.warning(
            f"Application error on {request.method} {request.url.path}: [{exc.code}] {exc.message}",
            extra={"request_id": req_id, "code": exc.code},
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_envelope(
                code=exc.code,
                message=exc.message,
                details=exc.details,
                request_id=req_id,
            ),
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        req_id = _extract_request_id(request)
        try:
            status_phrase = http.HTTPStatus(exc.status_code).name
        except ValueError:
            status_phrase = f"HTTP_{exc.status_code}"

        details: Any = None
        message = exc.detail
        if isinstance(exc.detail, dict):
            code = exc.detail.get("code", status_phrase)
            message = exc.detail.get("message", "An HTTP error occurred")
            details = exc.detail.get("details", None)
        else:
            code = status_phrase

        logger.info(
            f"HTTP {exc.status_code} on {request.method} {request.url.path}: {message}",
            extra={"request_id": req_id, "status_code": exc.status_code, "code": code},
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_envelope(
                code=code,
                message=str(message),
                details=details,
                request_id=req_id,
            ),
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        req_id = _extract_request_id(request)
        # Log the full exception with stack trace internally - NEVER leak to client
        logger.exception(
            f"Unhandled server exception on {request.method} {request.url.path}: {exc}",
            extra={"request_id": req_id},
        )
        return JSONResponse(
            status_code=500,
            content=build_error_envelope(
                code="INTERNAL_SERVER_ERROR",
                message=(
                    "An unexpected error occurred. Please contact support if the issue persists."
                ),
                details=None,
                request_id=req_id,
            ),
            headers={"X-Request-ID": req_id},
        )
