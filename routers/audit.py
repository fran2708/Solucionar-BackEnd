# ------------------------------------------------------------
# Consulta de auditoría. Solo ADMIN (acción usuarios:administrar_permisos).
# ------------------------------------------------------------
from __future__ import annotations
from typing import Annotated, List
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from database import get_session
from core.permissions import require_action
from schema.audit import AuditLog, AuditLogPublic
from schema.users import User

router = APIRouter(prefix="/audit", tags=["audit"])

SessionDep = Annotated[Session, Depends(get_session)]
AdminUser = Annotated[User, Depends(require_action("usuarios:administrar_permisos"))]


@router.get("/", response_model=List[AuditLogPublic])
def list_audit(
    session: SessionDep,
    current: AdminUser,
    action: str | None = None,
    user_email: str | None = None,
    entity: str | None = None,
    entity_id: int | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if user_email:
        stmt = stmt.where(AuditLog.user_email.contains(user_email, autoescape=True))
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    return session.exec(stmt).all()
