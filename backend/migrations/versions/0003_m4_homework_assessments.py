"""M4 schema: homework, assessment types, grade bands, assessments,
mark entries, result publications, published marks.

Creates only the eight M4 tables. checkfirst=True because the
hand-written 0001 initial migration builds from current metadata, so a
fresh database migrated from scratch already has these tables after
0001; an existing M3 database gets them here. Downgrade drops only the
M4 tables.

Revision ID: 0003
Revises: 0002
"""
from alembic import op

from app.core.db import Base
from app import models  # noqa: F401

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_M4_TABLES = (
    "homework",
    "homework_student_statuses",
    "assessment_types",
    "grade_bands",
    "assessments",
    "mark_entries",
    "result_publications",
    "published_marks",
)


def upgrade() -> None:
    bind = op.get_bind()
    for name in _M4_TABLES:
        Base.metadata.tables[name].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for name in reversed(_M4_TABLES):
        Base.metadata.tables[name].drop(bind=bind, checkfirst=True)
