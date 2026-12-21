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
    service_name: str = "msd-portal-api"
    version: str = "0.2.0-m2"


settings = Settings()
