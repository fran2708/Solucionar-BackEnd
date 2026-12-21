"""Add reservations.rejection_reason (optional reason shown to the client when the provider rejects).

Revision ID: n1_add_rejection_reason
Revises: m1_add_favorites
Create Date: 2026-12-21
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "n1_add_rejection_reason"
down_revision = "m1_add_favorites"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The startup create_all does not add columns, but keep it safe if the column already exists.
    cols = [c["name"] for c in sa.inspect(op.get_bind()).get_columns("reservations")]
    if "rejection_reason" not in cols:
        op.add_column("reservations", sa.Column("rejection_reason", sa.String(length=300), nullable=True))


def downgrade() -> None:
    op.drop_column("reservations", "rejection_reason")
