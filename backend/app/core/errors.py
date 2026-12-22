"""Uniform error envelope: {error:{code,message,field_errors,request_id,retryable}}"""
from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str,
                 field_errors: dict | None = None, retryable: bool = False,
                 headers: dict | None = None):
        self.status = status
        self.code = code
        self.message = message
        self.field_errors = field_errors or {}
        self.retryable = retryable
        self.headers = headers or {}


def rate_limited(message: str, retry_after_seconds: int) -> ApiError:
    """429 in the standard envelope, with a Retry-After header (M6)."""
    return ApiError(429, "rate_limited", message, retryable=True,
                    headers={"Retry-After": str(max(1, retry_after_seconds))})


def _envelope(request: Request, status: int, code: str, message: str,
              field_errors: dict | None = None, retryable: bool = False,
              headers: dict | None = None) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
    # Pin it on the request so the middleware header and the envelope body
    # always carry the same id, even if middleware order ever changes.
    request.state.request_id = request_id
    return JSONResponse(
        status_code=status,
        content={"error": {
            "code": code,
            "message": message,
            "field_errors": field_errors or {},
            "request_id": request_id,
            "retryable": retryable,
        }},
        headers={"X-Request-ID": request_id, **(headers or {})},
    )


_CODE_BY_STATUS = {
    400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found",
    409: "conflict", 422: "validation_error", 429: "rate_limited",
}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError):
        return _envelope(request, exc.status, exc.code, exc.message,
                         exc.field_errors, exc.retryable, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        field_errors: dict[str, list[str]] = {}
        for err in exc.errors():
            loc = [str(p) for p in err["loc"] if p != "body"]
            field_errors.setdefault(".".join(loc) or "body", []).append(err["msg"])
        return _envelope(request, 422, "validation_error",
                         "Request validation failed.", field_errors)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return _envelope(request, exc.status_code,
                         _CODE_BY_STATUS.get(exc.status_code, "error"), message,
                         retryable=exc.status_code >= 500)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        # Type only in the log (formatter drops the traceback, which can
        # embed request data); client gets the generic envelope.
        logging.getLogger("msd.errors").error(
            "unhandled exception", exc_info=(type(exc), exc, exc.__traceback__),
            extra={"request_id": getattr(request.state, "request_id", None)})
        return _envelope(request, 500, "internal_error",
                         "Internal server error.", retryable=True)


# Convenience constructors -------------------------------------------------
def forbidden(message: str = "You do not have access to this resource.") -> ApiError:
    return ApiError(403, "forbidden", message)


def not_found(message: str = "Resource not found.") -> ApiError:
    return ApiError(404, "not_found", message)


def conflict(message: str) -> ApiError:
    return ApiError(409, "conflict", message)


def unauthorized(message: str = "Invalid credentials.") -> ApiError:
    return ApiError(401, "unauthorized", message)
