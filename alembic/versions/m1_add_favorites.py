"""Add the favorites table and the favoritos:gestionar action (USER, PROVIDER and ADMIN).

Revision ID: m1_add_favorites
Revises: l1_add_categories_edit_action
Create Date: 2026-12-14
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "m1_add_favorites"
down_revision = "l1_add_categories_edit_action"
branch_labels = None
depends_on = None

MODULO, NAME, DESCRIPTION = "favoritos", "gestionar", "Marcar y desmarcar servicios favoritos"
GROUPS = ("USER", "PROVIDER", "ADMIN")


def _tables(conn):
    metadata = sa.MetaData()
    return (
        sa.Table("groups", metadata, autoload_with=conn),
        sa.Table("actions", metadata, autoload_with=conn),
        sa.Table("group_actions", metadata, autoload_with=conn),
    )


def upgrade() -> None:
    conn = op.get_bind()
    # The app's startup create_all may have created the table already (backend started before migrating).
    if not sa.inspect(conn).has_table("favorites"):
        op.create_table(
            "favorites",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("service_id", sa.Integer(), sa.ForeignKey("services.id"), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("user_id", "service_id", name="uq_favorites_user_service"),
        )
        op.create_index("ix_favorites_user_id", "favorites", ["user_id"])
        op.create_index("ix_favorites_service_id", "favorites", ["service_id"])

    groups_t, actions_t, group_actions_t = _tables(conn)
    action_id = conn.execute(
        sa.select(actions_t.c.id).where(actions_t.c.modulo == MODULO, actions_t.c.name == NAME)
    ).scalar()
    if action_id is None:
        action_id = conn.execute(
            actions_t.insert().values(modulo=MODULO, name=NAME, description=DESCRIPTION)
        ).inserted_primary_key[0]
    for group_name in GROUPS:
        group_id = conn.execute(sa.select(groups_t.c.id).where(groups_t.c.name == group_name)).scalar()
        if group_id is None:
            continue
        linked = conn.execute(
            sa.select(group_actions_t.c.group_id).where(
                group_actions_t.c.group_id == group_id, group_actions_t.c.action_id == action_id
            )
        ).first()
        if linked is None:
            conn.execute(group_actions_t.insert().values(group_id=group_id, action_id=action_id))


def downgrade() -> None:
    conn = op.get_bind()
    _, actions_t, group_actions_t = _tables(conn)
    action_id = conn.execute(
        sa.select(actions_t.c.id).where(actions_t.c.modulo == MODULO, actions_t.c.name == NAME)
    ).scalar()
    if action_id is not None:
        conn.execute(group_actions_t.delete().where(group_actions_t.c.action_id == action_id))
        conn.execute(actions_t.delete().where(actions_t.c.id == action_id))
    op.drop_table("favorites")
