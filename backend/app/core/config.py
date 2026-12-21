"""Runtime configuration from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _normalize_db_url(url: str) -> str:
    # Accept plain postgres:// / postgresql:// and route via psycopg 3.
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


@dataclass
class Settings:
    database_url: str = field(default_factory=lambda: _normalize_db_url(
        os.environ.get("DATABASE_URL", "sqlite:///./msd_dev.db")))
    # Dev-only default; MUST be overridden via JWT_SECRET outside local dev.
    jwt_secret: str = field(default_factory=lambda: os.environ.get(
        "JWT_SECRET", "dev-only-insecure-secret-change-me"))
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = field(default_factory=lambda: int(
        os.environ.get("ACCESS_TOKEN_MINUTES", "30")))
    refresh_token_days: int = field(default_factory=lambda: int(
        os.environ.get("REFRESH_TOKEN_DAYS", "7")))
    activation_token_hours: int = field(default_factory=lambda: int(
        os.environ.get("ACTIVATION_TOKEN_HOURS", "72")))
    cors_origins: list[str] = field(default_factory=lambda: [
        o.strip() for o in os.environ.get(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",") if o.strip()])
    seed_demo: bool = field(default_factory=lambda:
                            os.environ.get("MSD_SEED_DEMO", "false").lower() == "true")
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
    version: str = "0.5.0-m5"


settings = Settings()
