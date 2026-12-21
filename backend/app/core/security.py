"""Password hashing (Argon2), JWT access tokens, opaque token hashing,
and a simple in-memory login rate limiter."""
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


class LoginRateLimiter:
    """10 failures / 5 minutes per (identifier, IP) -> 429. In-memory only;
    replace with Redis before multi-instance deployment."""

    def __init__(self, limit: int = 10, window_seconds: int = 300):
        self.limit = limit
        self.window = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def _key(self, identifier: str, ip: str) -> str:
        return f"{identifier.strip().lower()}|{ip}"

    def is_limited(self, identifier: str, ip: str) -> bool:
        now = time.monotonic()
        bucket = self._failures[self._key(identifier, ip)]
        while bucket and now - bucket[0] > self.window:
            bucket.popleft()
        return len(bucket) >= self.limit

    def record_failure(self, identifier: str, ip: str) -> None:
        self._failures[self._key(identifier, ip)].append(time.monotonic())

    def clear(self, identifier: str, ip: str) -> None:
        self._failures.pop(self._key(identifier, ip), None)

    def reset_all(self) -> None:
        self._failures.clear()


login_rate_limiter = LoginRateLimiter()
