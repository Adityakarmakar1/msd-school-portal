"""SQLAlchemy engine/session. SQLite by default; Postgres via DATABASE_URL."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True)


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(bind=None) -> None:
    """Dev convenience: create tables if missing.

    Production schema changes go through Alembic (migrations/). create_all is
    idempotent and never alters existing tables.
    """
    from app import models  # noqa: F401  (register tables)

    Base.metadata.create_all(bind=bind or engine)
