"""HTTP middleware (M6): request IDs, security headers, access logging.

Order in app/main.py: this middleware is added last so it is outermost —
every response (including error envelopes) gets X-Request-ID and the
security headers, and the access log line carries the same request_id
that the error envelope returns to the client.
"""
from __future__ import annotations

import logging
import re
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings

access_logger = logging.getLogger("msd.access")

# Accept a caller-supplied request id only if it is short and log/header
# safe; anything else is replaced (prevents log injection via the header).
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,127}$")

# JSON API: nothing may be framed, embedded, or loaded as a subresource.
_API_CSP = ("default-src 'none'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'none'")
# Interactive docs (disabled in production) load Swagger UI from a CDN.
_DOCS_CSP = ("default-src 'self'; "
             "script-src 'self' https://cdn.jsdelivr.net; "
             "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
             "img-src 'self' data: https://fastapi.tiangolo.com; "
             "frame-ancestors 'none'; base-uri 'none'")
_DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")


def _security_headers(request: Request) -> dict[str, str]:
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": (
            _DOCS_CSP if request.url.path in _DOCS_PATHS else _API_CSP),
        "Permissions-Policy": (
            "camera=(), microphone=(), geolocation=(), payment=(), "
            "usb=(), interest-cohort=()"),
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    # HSTS only when the deployment is actually HTTPS: production, or an
    # explicit MSD_FORCE_HTTPS=1 (HTTPS staging). Sending it from a plain
    # HTTP dev server would pin browsers to a broken scheme.
    if settings.is_production or settings.force_https:
        headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains")
    if request.url.path.startswith("/v1/auth/"):
        # Token-bearing responses must never be cached by intermediaries.
        headers["Cache-Control"] = "no-store"
    return headers


class HardeningMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if _REQUEST_ID_RE.match(incoming) else str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        for name, value in _security_headers(request).items():
            response.headers.setdefault(name, value)
        access_logger.info(
            "request",
            extra={"request_id": request_id, "fields": {
                "method": request.method,
                # Path only: query strings can carry tokens/PII.
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.monotonic() - started) * 1000, 1),
                "client_ip": request.client.host if request.client else None,
            }})
        return response
