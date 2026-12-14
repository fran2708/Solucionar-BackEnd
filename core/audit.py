# ------------------------------------------------------------
# Trazabilidad: registra quién hizo qué. Nombres de acción: modulo.evento
# ------------------------------------------------------------
from __future__ import annotations
from sqlmodel import Session

from schema.audit import AuditLog
from schema.users import User


def log_event(
    session: Session,
    action: str,
    user: User | None = None,
    email: str | None = None,
    detail: str | None = None,
) -> None:
    session.add(AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else (email[:254] if email else None),  # el login fallido guarda texto del cliente
        action=action,
        detail=detail[:500] if detail else None,
    ))
    session.commit()
