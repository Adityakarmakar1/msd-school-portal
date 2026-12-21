"""M3 schema: attendance, notifications, notices, calendar.

Creates only the six M3 tables. checkfirst=True because the hand-written
0001 initial migration builds from current metadata, so a fresh database
migrated from scratch already has these tables after 0001; an existing
M2 database gets them here. Downgrade drops only the M3 tables.

Revision ID: 0002
Revises: 0001
"""
from alembic import op

from app.core.db import Base
from app import models  # noqa: F401

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

_M3_TABLES = (
    "attendance_sessions",
    "attendance_records",
    "notifications",
    "notices",
    "notice_reads",
    "calendar_events",
)


def upgrade() -> None:
    bind = op.get_bind()
    for name in _M3_TABLES:
        Base.metadata.tables[name].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for name in reversed(_M3_TABLES):
        Base.metadata.tables[name].drop(bind=bind, checkfirst=True)
