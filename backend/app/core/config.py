"""Runtime configuration from environment variables (see .env.example).

M6 hardening: MSD_ENV=production fails fast on a default/weak JWT secret,
demo seeding, or wildcard CORS. Outside production the same problems are
logged as warnings so local dev keeps working.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field

logger = logging.getLogger("msd.config")

DEV_JWT_SECRET = "dev-only-insecure-secret-change-me"
_KNOWN_WEAK_SECRETS = {
    DEV_JWT_SECRET, "dev-only-change-me", "change-me", "changeme",
    "secret", "jwt-secret", "your-secret-here",
}
MIN_JWT_SECRET_LENGTH = 32


def _normalize_db_url(url: str) -> str:
    # Accept plain postgres:// / postgresql:// and route via psycopg 3.
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _env_bool(name: str, default: str = "false") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


def _cors_origins_from_env() -> list[str]:
    # MSD_CORS_ORIGINS is the M6 name; CORS_ORIGINS kept for existing
    # docker-compose/render configuration.
    raw = os.environ.get("MSD_CORS_ORIGINS") or os.environ.get(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [o.strip() for o in raw.split(",") if o.strip()]


def jwt_secret_is_weak(secret: str) -> bool:
    lowered = (secret or "").strip().lower()
    return (len(secret or "") < MIN_JWT_SECRET_LENGTH
            or lowered in _KNOWN_WEAK_SECRETS
            or "change-me" in lowered or "dev-only" in lowered
            or "<" in lowered or "placeholder" in lowered)


@dataclass
class Settings:
    # development (default) | production. Production enables fail-fast
    # config validation, HSTS, and disables interactive API docs.
    env: str = field(default_factory=lambda: os.environ.get(
        "MSD_ENV", "development").strip().lower())
    # Send HSTS even outside production (e.g. HTTPS staging).
    force_https: bool = field(default_factory=lambda: _env_bool("MSD_FORCE_HTTPS"))
    database_url: str = field(default_factory=lambda: _normalize_db_url(
        os.environ.get("DATABASE_URL", "sqlite:///./msd_dev.db")))
    # Dev-only default; MUST be overridden via JWT_SECRET outside local dev.
    jwt_secret: str = field(default_factory=lambda: os.environ.get(
        "JWT_SECRET", DEV_JWT_SECRET))
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = field(default_factory=lambda: int(
        os.environ.get("ACCESS_TOKEN_MINUTES", "30")))
    refresh_token_days: int = field(default_factory=lambda: int(
        os.environ.get("REFRESH_TOKEN_DAYS", "7")))
    activation_token_hours: int = field(default_factory=lambda: int(
        os.environ.get("ACTIVATION_TOKEN_HOURS", "72")))
    cors_origins: list[str] = field(default_factory=_cors_origins_from_env)
    seed_demo: bool = field(default_factory=lambda: _env_bool("MSD_SEED_DEMO"))
    # Auth rate limits (failures per window; in-memory, single-instance —
    # see app/core/security.py). Login keeps the pre-M6 default behaviour.
    login_rate_limit: int = field(default_factory=lambda: _env_int(
        "MSD_LOGIN_RATE_LIMIT", 10))
    login_rate_window_seconds: int = field(default_factory=lambda: _env_int(
        "MSD_LOGIN_RATE_WINDOW_SECONDS", 300))
    activation_rate_limit: int = field(default_factory=lambda: _env_int(
        "MSD_ACTIVATION_RATE_LIMIT", 10))
    activation_rate_window_seconds: int = field(default_factory=lambda: _env_int(
        "MSD_ACTIVATION_RATE_WINDOW_SECONDS", 60))
    refresh_rate_limit: int = field(default_factory=lambda: _env_int(
        "MSD_REFRESH_RATE_LIMIT", 30))
    refresh_rate_window_seconds: int = field(default_factory=lambda: _env_int(
        "MSD_REFRESH_RATE_WINDOW_SECONDS", 60))
    log_level: str = field(default_factory=lambda: os.environ.get(
        "MSD_LOG_LEVEL", "INFO").strip().upper())
    # School-local timezone for "today" (attendance pending, dashboards).
    # PRD specifies Asia/Kolkata; override only if the school confirms.
    school_timezone: str = field(default_factory=lambda:
                                 os.environ.get("SCHOOL_TIMEZONE", "Asia/Kolkata"))
    # Attendance auto-lock window is UNDECIDED school policy (PRD §16).
    # Default 0 = manual lock by school_admin only. If set > 0, a submitted
    # session lazily transitions to locked once this many hours have passed
    # since submission (checked on access; there is no scheduler).
    attendance_lock_after_hours: int = field(default_factory=lambda: int(
        os.environ.get("ATTENDANCE_LOCK_AFTER_HOURS", "0")))
    # Online fee payment gateway: NOT enabled. No provider has been chosen
    # by the school, so initiation returns a disabled, labelled adapter
    # state and no checkout exists. PAYMENT_WEBHOOK_SECRET (school-owned,
    # set in the host console only) enables signature verification on the
    # webhook scaffold; unset = webhook disabled (503, labelled). Setting
    # it does NOT enable checkout or any real gateway.
    payment_webhook_secret: str = field(default_factory=lambda:
                                        os.environ.get("PAYMENT_WEBHOOK_SECRET", ""))
    service_name: str = "msd-portal-api"
    version: str = "0.6.0-m6"

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def effective_cors_origins(self) -> list[str]:
        """Origins actually handed to CORSMiddleware.

        Wildcard "*" is never combined with allow_credentials=True (browsers
        reject it and it would defeat the allow-list), so it is dropped.
        """
        return [o for o in self.cors_origins if o != "*"]

    def validation_problems(self) -> list[str]:
        problems: list[str] = []
        if jwt_secret_is_weak(self.jwt_secret):
            problems.append(
                "JWT_SECRET is unset, a known dev default, or shorter than "
                f"{MIN_JWT_SECRET_LENGTH} characters; set a long random "
                "value in the host console")
        if self.seed_demo:
            problems.append(
                "MSD_SEED_DEMO=true seeds synthetic demo accounts and must "
                "never be enabled in production")
        if "*" in self.cors_origins:
            problems.append(
                "CORS origins must be an explicit allow-list, not '*' "
                "(credentials are allowed)")
        if self.is_production and self.database_url.startswith("sqlite"):
            problems.append(
                "DATABASE_URL points at SQLite in production; use Postgres")
        return problems

    def __post_init__(self) -> None:
        problems = self.validation_problems()
        if not problems:
            return
        if self.is_production:
            raise RuntimeError(
                "Refusing to start with MSD_ENV=production: "
                + "; ".join(problems))
        for problem in problems:
            logger.warning("config warning (non-production): %s", problem)


settings = Settings()
