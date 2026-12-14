"""Add provider reply columns to reservation_reviews.

Revision ID: i1_add_review_reply
Revises: h1_add_audit_log
Create Date: 2026-12-14
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "i1_add_review_reply"
down_revision = "h1_add_audit_log"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("reservation_reviews", sa.Column("reply", sa.String(length=1000), nullable=True))
    op.add_column("reservation_reviews", sa.Column("replied_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("reservation_reviews", "replied_at")
    op.drop_column("reservation_reviews", "reply")
