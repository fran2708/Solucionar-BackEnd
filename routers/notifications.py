# ------------------------------------------------------------
# Notificaciones del usuario autenticado.
# ------------------------------------------------------------
from __future__ import annotations
from typing import Annotated, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, update
from sqlmodel import Session, select

from database import get_session
from routers.auth import get_current_user
from schema.notifications import Notification, NotificationPublic
from schema.users import User

router = APIRouter(prefix="/notifications", tags=["notifications"])

SessionDep = Annotated[Session, Depends(get_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/", response_model=List[NotificationPublic])
def list_notifications(session: SessionDep, current: CurrentUser, limit: int = Query(30, ge=1, le=100)):
    stmt = (
        select(Notification)
        .where(Notification.user_id == current.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
    )
    return session.exec(stmt).all()


@router.get("/unread-count")
def unread_count(session: SessionDep, current: CurrentUser):
    n = session.exec(
        select(func.count()).select_from(Notification).where(Notification.user_id == current.id, Notification.read == False)  # noqa: E712
    ).one()
    return {"count": n}


@router.post("/read-all")
def read_all(session: SessionDep, current: CurrentUser):
    session.exec(
        update(Notification).where(Notification.user_id == current.id, Notification.read == False).values(read=True)  # noqa: E712
    )
    session.commit()
    return {"status": "ok"}


@router.post("/{notification_id}/read", response_model=NotificationPublic)
def mark_read(notification_id: int, session: SessionDep, current: CurrentUser):
    n = session.get(Notification, notification_id)
    if not n or n.user_id != current.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notificación no encontrada")
    n.read = True
    session.add(n)
    session.commit()
    session.refresh(n)
    return n
