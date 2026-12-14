"""Add the categorias:editar action and grant it to the ADMIN group.

Revision ID: l1_add_categories_edit_action
Revises: k1_add_audit_values
Create Date: 2026-12-14
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "l1_add_categories_edit_action"
down_revision = "k1_add_audit_values"
branch_labels = None
depends_on = None

MODULO, NAME, DESCRIPTION = "categorias", "editar", "Editar una categoría de servicios"


def _tables(conn):
    metadata = sa.MetaData()
    return (
        sa.Table("groups", metadata, autoload_with=conn),
        sa.Table("actions", metadata, autoload_with=conn),
        sa.Table("group_actions", metadata, autoload_with=conn),
    )


def upgrade() -> None:
    conn = op.get_bind()
    groups_t, actions_t, group_actions_t = _tables(conn)

    action_id = conn.execute(
        sa.select(actions_t.c.id).where(actions_t.c.modulo == MODULO, actions_t.c.name == NAME)
    ).scalar()
    if action_id is None:
        action_id = conn.execute(
            actions_t.insert().values(modulo=MODULO, name=NAME, description=DESCRIPTION)
        ).inserted_primary_key[0]

    admin_id = conn.execute(sa.select(groups_t.c.id).where(groups_t.c.name == "ADMIN")).scalar()
    if admin_id is None:
        return
    linked = conn.execute(
        sa.select(group_actions_t.c.group_id).where(
            group_actions_t.c.group_id == admin_id, group_actions_t.c.action_id == action_id
        )
    ).first()
    if linked is None:
        conn.execute(group_actions_t.insert().values(group_id=admin_id, action_id=action_id))


def downgrade() -> None:
    conn = op.get_bind()
    _, actions_t, group_actions_t = _tables(conn)
    action_id = conn.execute(
        sa.select(actions_t.c.id).where(actions_t.c.modulo == MODULO, actions_t.c.name == NAME)
    ).scalar()
    if action_id is None:
        return
    conn.execute(group_actions_t.delete().where(group_actions_t.c.action_id == action_id))
    conn.execute(actions_t.delete().where(actions_t.c.id == action_id))
