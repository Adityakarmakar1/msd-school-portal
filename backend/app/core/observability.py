"""Structured JSON logging with secret/PII redaction (M6).

Rules enforced here:
- Values under sensitive keys (password, token, authorization, secret,
  cookie, otp, ...) are replaced with "[REDACTED]" at any nesting depth.
- Bearer tokens and JWT-shaped strings are scrubbed from free text.
- Request bodies and headers are never logged by the access middleware;
  only method, path (no query string), status, duration, request_id, IP.
"""
from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any

REDACTED = "[REDACTED]"

_SENSITIVE_KEY_PARTS = (
    "password", "passwd", "token", "authorization", "secret", "cookie",
    "api_key", "apikey", "otp", "pin", "credential", "private_key",
    "refresh", "activation", "session_key", "webhook_signature",
    "signature",
)
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-+/=]+")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\b")
_KV_SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|token|secret|api[_-]?key|authorization)"
    r"(\s*[:=]\s*)(\S+)")


def _is_sensitive_key(key: Any) -> bool:
    lowered = str(key).lower()
    return any(part in lowered for part in _SENSITIVE_KEY_PARTS)


def redact(value: Any) -> Any:
    """Return a copy of `value` with secrets/PII-bearing fields removed."""
    if isinstance(value, dict):
        return {k: (REDACTED if _is_sensitive_key(k) else redact(v))
                for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        scrubbed = _BEARER_RE.sub(f"Bearer {REDACTED}", value)
        scrubbed = _JWT_RE.sub(REDACTED, scrubbed)
        scrubbed = _KV_SECRET_RE.sub(
            lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", scrubbed)
        return scrubbed
    return value


class JsonLogFormatter(logging.Formatter):
    """One JSON object per line; `extra={"fields": {...}}` is merged in
    after redaction."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(
                record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact(record.getMessage()),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            payload.update(redact(fields))
        request_id = getattr(record, "request_id", None)
        if request_id:
            payload["request_id"] = request_id
        if record.exc_info and record.exc_info[0] is not None:
            # Exception type only — tracebacks can embed request data.
            payload["exception"] = record.exc_info[0].__name__
        return json.dumps(payload, default=str)


_configured = False


def configure_logging(level: str = "INFO") -> None:
    """Attach the JSON handler to the `msd` logger tree (idempotent)."""
    global _configured
    logger = logging.getLogger("msd")
    logger.setLevel(getattr(logging, level, logging.INFO))
    if _configured:
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonLogFormatter())
    logger.addHandler(handler)
    logger.propagate = False
    _configured = True
