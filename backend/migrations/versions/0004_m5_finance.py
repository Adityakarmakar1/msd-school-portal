"""M5 schema: fee heads/structures/items, invoices/lines, concessions,
payments, receipts/counters, payment webhook events.

Creates only the ten M5 tables, in FK-safe order (concessions reference
invoices; invoice lines reference concessions). checkfirst=True because
the hand-written 0001 initial migration builds from current metadata,
so a fresh database migrated from scratch already has these tables
after 0001; an existing M4 database gets them here. Downgrade drops
only the M5 tables.

Revision ID: 0004
Revises: 0003
"""
from alembic import op

from app.core.db import Base
from app import models  # noqa: F401

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

_M5_TABLES = (
    "fee_heads",
    "fee_structures",
    "fee_structure_items",
    "fee_invoices",
    "fee_concessions",
    "fee_invoice_lines",
    "fee_payments",
    "fee_receipt_counters",
    "fee_receipts",
    "payment_webhook_events",
)


def upgrade() -> None:
    bind = op.get_bind()
    for name in _M5_TABLES:
        Base.metadata.tables[name].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    for name in reversed(_M5_TABLES):
        Base.metadata.tables[name].drop(bind=bind, checkfirst=True)
