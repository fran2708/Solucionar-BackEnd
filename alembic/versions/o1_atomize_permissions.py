"""Replace the umbrella actions with one action per operation.

Every group that held an umbrella action receives all the actions that replace it,
then the umbrella action is deleted.

Revision ID: o1_atomize_permissions
Revises: n1_add_rejection_reason
Create Date: 2026-12-21
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "o1_atomize_permissions"
down_revision = "n1_add_rejection_reason"
branch_labels = None
depends_on = None

# (modulo, name, description)
NEW_ACTIONS = {
    ("admin", "acceder"): "Entrar al panel de administración",
    ("usuarios", "ver"): "Ver el listado de usuarios",
    ("usuarios", "editar"): "Editar los datos de un usuario",
    ("usuarios", "resetear_clave"): "Generar una contraseña temporal para un usuario",
    ("usuarios", "bloquear"): "Bloquear y desbloquear usuarios",
    ("grupos", "administrar"): "Crear, editar y borrar grupos y acciones, y asignar acciones a grupos",
    ("grupos", "asignar_usuarios"): "Agregar y quitar usuarios de los grupos",
    ("auditoria", "ver"): "Consultar la auditoría",
    ("reportes", "ver"): "Ver los reportes e indicadores",
    ("reservas", "ver_como_proveedor"): "Ver las reservas de los propios servicios",
    ("reservas", "aceptar"): "Aceptar una reserva pendiente",
    ("reservas", "rechazar"): "Rechazar o cancelar una reserva como proveedor (devuelve el pago)",
    ("reservas", "finalizar"): "Marcar una reserva como resuelta",
    ("resenas", "responder"): "Responder reseñas de los propios servicios",
    ("servicios", "editar_cualquiera"): "Editar servicios de cualquier proveedor",
    ("servicios", "eliminar_cualquiera"): "Eliminar servicios de cualquier proveedor",
    ("servicios", "imagenes_cualquiera"): "Cargar imágenes en servicios de cualquier proveedor",
    ("servicios", "horarios_cualquiera"): "Cargar horarios en servicios de cualquier proveedor",
}

# old action -> the actions that replace it
REPLACES = {
    ("usuarios", "administrar_permisos"): [
        ("admin", "acceder"), ("usuarios", "ver"), ("usuarios", "editar"), ("usuarios", "resetear_clave"),
        ("usuarios", "bloquear"), ("grupos", "administrar"), ("grupos", "asignar_usuarios"),
        ("auditoria", "ver"), ("reportes", "ver"),
    ],
    ("reservations", "gestionar_como_proveedor"): [
        ("reservas", "ver_como_proveedor"), ("reservas", "aceptar"), ("reservas", "rechazar"),
        ("reservas", "finalizar"), ("resenas", "responder"),
    ],
    ("servicios", "editar_cualquiera"): [
        ("servicios", "editar_cualquiera"), ("servicios", "eliminar_cualquiera"),
        ("servicios", "imagenes_cualquiera"), ("servicios", "horarios_cualquiera"),
    ],
}
OLD_DESCRIPTIONS = {
    ("usuarios", "administrar_permisos"): "Administrar grupos, acciones y bloqueo de usuarios",
    ("reservations", "gestionar_como_proveedor"): "Aceptar/rechazar/finalizar reservas como proveedor",
    ("servicios", "editar_cualquiera"): "Editar/eliminar servicios de cualquier proveedor",
}


def _tables(conn):
    metadata = sa.MetaData()
    return (
        sa.Table("actions", metadata, autoload_with=conn),
        sa.Table("group_actions", metadata, autoload_with=conn),
    )


def _action_id(conn, actions_t, key, description):
    """Id of the action, creating it when missing (description None: do not create)."""
    found = conn.execute(
        sa.select(actions_t.c.id).where(actions_t.c.modulo == key[0], actions_t.c.name == key[1])
    ).scalar()
    if found is None and description is not None:
        found = conn.execute(
            actions_t.insert().values(modulo=key[0], name=key[1], description=description)
        ).inserted_primary_key[0]
    return found


def _groups_with(conn, group_actions_t, action_id):
    return [r[0] for r in conn.execute(
        sa.select(group_actions_t.c.group_id).where(group_actions_t.c.action_id == action_id)
    )]


def _grant(conn, group_actions_t, group_id, action_id):
    linked = conn.execute(sa.select(group_actions_t.c.group_id).where(
        group_actions_t.c.group_id == group_id, group_actions_t.c.action_id == action_id
    )).first()
    if linked is None:
        conn.execute(group_actions_t.insert().values(group_id=group_id, action_id=action_id))


def _swap(conn, mapping, descriptions_new, descriptions_old):
    """Give every group holding an old action the new ones, then delete the old action
    (unless it is also one of the new ones, as servicios:editar_cualquiera is)."""
    actions_t, group_actions_t = _tables(conn)
    for old, new_keys in mapping.items():
        old_id = _action_id(conn, actions_t, old, None)
        holders = _groups_with(conn, group_actions_t, old_id) if old_id is not None else []
        for key in new_keys:
            new_id = _action_id(conn, actions_t, key, descriptions_new[key])
            for group_id in holders:
                _grant(conn, group_actions_t, group_id, new_id)
        if old_id is not None and old not in new_keys:
            conn.execute(group_actions_t.delete().where(group_actions_t.c.action_id == old_id))
            conn.execute(actions_t.delete().where(actions_t.c.id == old_id))


def upgrade() -> None:
    _swap(op.get_bind(), REPLACES, NEW_ACTIONS, OLD_DESCRIPTIONS)


def downgrade() -> None:
    conn = op.get_bind()
    actions_t, group_actions_t = _tables(conn)
    # A group gets back the umbrella action when it holds any of the actions that replaced it.
    for old, new_keys in REPLACES.items():
        holders = set()
        for key in new_keys:
            new_id = _action_id(conn, actions_t, key, None)
            if new_id is not None:
                holders.update(_groups_with(conn, group_actions_t, new_id))
        old_id = _action_id(conn, actions_t, old, OLD_DESCRIPTIONS[old])
        for group_id in holders:
            _grant(conn, group_actions_t, group_id, old_id)
    # Remove every new action except the one that was also an old one.
    kept = {("servicios", "editar_cualquiera")}
    for key in NEW_ACTIONS:
        if key in kept:
            continue
        new_id = _action_id(conn, actions_t, key, None)
        if new_id is not None:
            conn.execute(group_actions_t.delete().where(group_actions_t.c.action_id == new_id))
            conn.execute(actions_t.delete().where(actions_t.c.id == new_id))
