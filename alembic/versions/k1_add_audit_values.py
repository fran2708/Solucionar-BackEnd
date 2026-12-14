"""Add entity and old/new value columns to audit_log (full traceability of critical elements).

Revision ID: k1_add_audit_values
Revises: j1_add_notifications
Create Date: 2026-12-13
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "k1_add_audit_values"
down_revision = "j1_add_notifications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("audit_log", sa.Column("entity", sa.String(), nullable=True))
    op.add_column("audit_log", sa.Column("entity_id", sa.Integer(), nullable=True))
    op.add_column("audit_log", sa.Column("old_value", sa.JSON(), nullable=True))
    op.add_column("audit_log", sa.Column("new_value", sa.JSON(), nullable=True))
    op.create_index("ix_audit_log_entity", "audit_log", ["entity"])
    op.create_index("ix_audit_log_entity_id", "audit_log", ["entity_id"])


def downgrade() -> None:
    op.drop_index("ix_audit_log_entity_id", table_name="audit_log")
    op.drop_index("ix_audit_log_entity", table_name="audit_log")
    for col in ("new_value", "old_value", "entity_id", "entity"):
        op.drop_column("audit_log", col)
