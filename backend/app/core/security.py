"""Password hashing (Argon2), JWT access tokens, opaque token hashing,
and in-memory auth rate limiters (single-instance; see below)."""
from __future__ import annotations

import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import settings

# OWASP-recommended Argon2id parameters (m=19 MiB, t=2, p=1).
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing-parity")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerifyMismatchError, Exception):
        return False


def new_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_access_token(user_id: str, school_id: str, roles: list[str],
                        active_role: str) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    expires_in = settings.access_token_minutes * 60
    claims = {
        "sub": user_id,
        "school_id": school_id,
        "roles": roles,
        "active_role": active_role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm), expires_in


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret,
                      algorithms=[settings.jwt_algorithm])


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_aware(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat stored values as UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class SlidingWindowLimiter:
    """Failure-count sliding window per key -> 429 (M6).

    In-memory only: limits are per-process, so with N instances the
    effective limit is N x the configured value. That is a known,
    documented limitation — move to Redis (or the platform rate limiter)
    before running more than one backend instance. A limit of 0 disables
    the limiter (escape hatch for load tests, never for production).
    """

    def __init__(self, limit: int, window_seconds: int):
        self.limit = limit
        self.window = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def _pruned(self, key: str) -> deque[float]:
        now = time.monotonic()
        bucket = self._failures[key]
        while bucket and now - bucket[0] > self.window:
            bucket.popleft()
        return bucket

    def is_limited(self, key: str) -> bool:
        if self.limit <= 0:
            return False
        return len(self._pruned(key)) >= self.limit

    def retry_after(self, key: str) -> int:
        """Seconds until the oldest counted failure leaves the window."""
        bucket = self._pruned(key)
        if not bucket:
            return 1
        return max(1, int(self.window - (time.monotonic() - bucket[0])) + 1)

    def record_failure(self, key: str) -> None:
        self._failures[key].append(time.monotonic())

    def clear(self, key: str) -> None:
        self._failures.pop(key, None)

    def reset_all(self) -> None:
        self._failures.clear()


class LoginRateLimiter(SlidingWindowLimiter):
    """Login failures per (identifier, IP). Default 10 / 5 minutes,
    configurable via MSD_LOGIN_RATE_LIMIT / MSD_LOGIN_RATE_WINDOW_SECONDS."""

    def __init__(self, limit: int | None = None,
                 window_seconds: int | None = None):
        super().__init__(
            settings.login_rate_limit if limit is None else limit,
            settings.login_rate_window_seconds
            if window_seconds is None else window_seconds)

    @staticmethod
    def _key(identifier: str, ip: str) -> str:
        return f"{identifier.strip().lower()}|{ip}"

    def is_limited(self, identifier: str, ip: str) -> bool:  # type: ignore[override]
        return super().is_limited(self._key(identifier, ip))

    def retry_after(self, identifier: str, ip: str) -> int:  # type: ignore[override]
        return super().retry_after(self._key(identifier, ip))

    def record_failure(self, identifier: str, ip: str) -> None:  # type: ignore[override]
        super().record_failure(self._key(identifier, ip))

    def clear(self, identifier: str, ip: str) -> None:  # type: ignore[override]
        super().clear(self._key(identifier, ip))


login_rate_limiter = LoginRateLimiter()
# Activation-token guessing and refresh-token guessing are limited per IP
# (the identifier is not known / not trustworthy on those endpoints).
# Only failures count, so legitimate rotation/activation is never blocked
# by its own success.
activation_rate_limiter = SlidingWindowLimiter(
    settings.activation_rate_limit, settings.activation_rate_window_seconds)
refresh_rate_limiter = SlidingWindowLimiter(
    settings.refresh_rate_limit, settings.refresh_rate_window_seconds)


def reset_rate_limiters() -> None:
    """Test hook: clear every auth limiter between tests."""
    login_rate_limiter.reset_all()
    activation_rate_limiter.reset_all()
    refresh_rate_limiter.reset_all()
