# ------------------------------------------------------------
# Servicios favoritos del usuario autenticado.
# Acción requerida: favoritos:gestionar (USER, PROVIDER y ADMIN).
# Los favoritos no se auditan (ver anexo de Auditoría).
# ------------------------------------------------------------
from __future__ import annotations
from typing import Annotated, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from database import get_session
from core.permissions import require_action
from schema.favorites import Favorite
from schema.services import Service
from schema.users import User

router = APIRouter(prefix="/favorites", tags=["favorites"])

SessionDep = Annotated[Session, Depends(get_session)]
CurrentUser = Annotated[User, Depends(require_action("favoritos:gestionar"))]


@router.get("/", response_model=List[Service])
def list_favorites(session: SessionDep, current: CurrentUser):
    # Una sola consulta con join; los servicios desactivados no se listan.
    stmt = (
        select(Service)
        .join(Favorite, Favorite.service_id == Service.id)
        .where(Favorite.user_id == current.id, Service.active == True)  # noqa: E712
        .order_by(Favorite.created_at.desc(), Favorite.id.desc())
    )
    return session.exec(stmt).all()


@router.get("/ids", response_model=List[int])
def list_favorite_ids(session: SessionDep, current: CurrentUser):
    # Solo ids: las tarjetas pintan el corazón sin una consulta por servicio.
    return session.exec(select(Favorite.service_id).where(Favorite.user_id == current.id)).all()


@router.put("/{service_id}")
def add_favorite(service_id: int, session: SessionDep, current: CurrentUser):
    svc = session.get(Service, service_id)
    if not svc:
        raise HTTPException(status_code=404, detail="Servicio no encontrado")
    if svc.provider_id == current.id:
        raise HTTPException(status_code=400, detail="No podés marcar como favorito tu propio servicio")
    if not svc.active:
        raise HTTPException(status_code=400, detail="El servicio no está disponible")
    exists = session.exec(
        select(Favorite.id).where(Favorite.user_id == current.id, Favorite.service_id == service_id)
    ).first()
    if exists is None:
        try:
            session.add(Favorite(user_id=current.id, service_id=service_id))
            session.commit()
        except IntegrityError:
            session.rollback()  # doble clic simultáneo: ya existe, es idempotente
    return {"service_id": service_id, "favorite": True}


@router.delete("/{service_id}")
def remove_favorite(service_id: int, session: SessionDep, current: CurrentUser):
    fav = session.exec(
        select(Favorite).where(Favorite.user_id == current.id, Favorite.service_id == service_id)
    ).first()
    if fav is not None:
        session.delete(fav)
        session.commit()
    return {"service_id": service_id, "favorite": False}
