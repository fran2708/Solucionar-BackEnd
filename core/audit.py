# ------------------------------------------------------------
# Trazabilidad: registra quién hizo qué. Nombres de acción: modulo.evento
# ------------------------------------------------------------
from __future__ import annotations
from datetime import date, datetime
from enum import Enum
from typing import Any

from sqlmodel import Session

from schema.audit import AuditLog
from schema.users import User


def log_event(
    session: Session,
    action: str,
    user: User | None = None,
    email: str | None = None,
    detail: str | None = None,
    entity: str | None = None,
    entity_id: int | None = None,
    old: dict | None = None,
    new: dict | None = None,
) -> None:
    session.add(AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else (email[:254] if email else None),  # el login fallido guarda texto del cliente
        action=action,
        detail=detail[:500] if detail else None,
        entity=entity,
        entity_id=entity_id,
        old_value=old,
        new_value=new,
    ))
    session.commit()


SERVICE_FIELDS = ("title", "description", "price", "currency", "duration_min", "area_type", "location_note",
                  "price_to_agree", "category_id", "radius_km", "availability_start_date", "availability_end_date", "active")
USER_FIELDS = ("full_name", "email", "phone", "province", "city", "tipo_documento", "nro_documento", "fecha_nacimiento")
RESERVATION_FIELDS = ("service_id", "client_id", "reservation_datetime", "status", "notes")
CATEGORY_FIELDS = ("name", "slug", "parent_id")


def _plain(v: Any) -> Any:
    if isinstance(v, Enum):
        return v.value
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


def snapshot(obj: Any, fields: tuple[str, ...]) -> dict:
    """Valores actuales de un registro, listos para guardar como JSON."""
    return {f: _plain(getattr(obj, f, None)) for f in fields}


def changes(before: dict, after: dict) -> tuple[dict, dict]:
    """Solo los campos que cambiaron: (valores anteriores, valores nuevos)."""
    keys = [k for k in after if before.get(k) != after[k]]
    return {k: before.get(k) for k in keys}, {k: after[k] for k in keys}


def log_reservation_created(session: Session, reservation: Any) -> None:
    client = session.get(User, reservation.client_id)
    log_event(session, "reservas.crear", user=client, detail=f"reserva {reservation.id}",
              entity="reserva", entity_id=reservation.id, new=snapshot(reservation, RESERVATION_FIELDS))
