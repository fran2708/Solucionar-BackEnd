from __future__ import annotations
import secrets
from typing import Annotated, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select
from sqlalchemy.orm import selectinload

from routers.auth import get_current_user, SessionDep
from core.audit import log_event, snapshot, changes, USER_FIELDS
from core.notifications import notify
from core.permissions import require_action
from core.security import hash_password
from schema.groups import Group
from schema.users import User
from schema.auth import UserProfilePublic, UserProfileUpdate, UserAdminPublic, AdminUserUpdate

router = APIRouter(prefix="/users", tags=["users"])

CanView = Annotated[User, Depends(require_action("usuarios:ver"))]
CanEdit = Annotated[User, Depends(require_action("usuarios:editar"))]
CanResetPassword = Annotated[User, Depends(require_action("usuarios:resetear_clave"))]


@router.get("/", response_model=List[UserAdminPublic])
def list_users(session: SessionDep, current: CanView):
    # Load groups and their actions in 3 queries total instead of one query per user.
    stmt = select(User).options(selectinload(User.groups).selectinload(Group.actions))
    return session.exec(stmt).all()


@router.get("/me/profile", response_model=UserProfilePublic)
def get_my_profile(current_user: Annotated[User, Depends(get_current_user)]):
    return UserProfilePublic(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        phone=current_user.phone,
        province=current_user.province,
        city=current_user.city,
        role=current_user.role,
        tipo_documento=current_user.tipo_documento,
        nro_documento=current_user.nro_documento,
        fecha_nacimiento=current_user.fecha_nacimiento,
        ultimo_acceso=current_user.ultimo_acceso,
        motivo_bloqueo=current_user.motivo_bloqueo,
        groups=current_user.groups,
    )

@router.put("/me/profile", response_model=UserProfilePublic)
def update_my_profile(payload: UserProfileUpdate, current_user: Annotated[User, Depends(get_current_user)], session: SessionDep):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name
    if payload.phone is not None:
        current_user.phone = payload.phone
    if payload.province is not None:
        current_user.province = payload.province
    if payload.city is not None:
        current_user.city = payload.city
    if payload.tipo_documento is not None:
        current_user.tipo_documento = payload.tipo_documento
    if payload.nro_documento is not None:
        current_user.nro_documento = payload.nro_documento
    if payload.fecha_nacimiento is not None:
        current_user.fecha_nacimiento = payload.fecha_nacimiento

    session.add(current_user)
    session.commit()
    session.refresh(current_user)

    return UserProfilePublic(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        phone=current_user.phone,
        province=current_user.province,
        city=current_user.city,
        role=current_user.role,
        tipo_documento=current_user.tipo_documento,
        nro_documento=current_user.nro_documento,
        fecha_nacimiento=current_user.fecha_nacimiento,
        ultimo_acceso=current_user.ultimo_acceso,
        motivo_bloqueo=current_user.motivo_bloqueo,
        groups=current_user.groups,
    )

@router.get("/me/history")
def get_my_history(current_user: Annotated[User, Depends(get_current_user)]):
    # TODO: Implementar con Reservas/Servicios reales; por ahora placeholder
    return {"last_services": []}


@router.put("/{user_id}", response_model=UserAdminPublic)
def admin_update_user(user_id: int, payload: AdminUserUpdate, session: SessionDep, current: CanEdit):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    data = payload.model_dump(exclude_unset=True)
    for required in ("full_name", "email"):  # obligatorios: un null explícito se ignora
        if data.get(required) is None:
            data.pop(required, None)
    if "full_name" in data:
        data["full_name"] = data["full_name"].strip()
        if not data["full_name"]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El nombre no puede estar vacío")
    if "email" in data and session.exec(select(User.id).where(User.email == data["email"], User.id != user.id)).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email ya registrado")

    before = snapshot(user, USER_FIELDS)
    for field, value in data.items():
        setattr(user, field, value)
    session.add(user)
    try:
        session.commit()
    except IntegrityError:  # otro pedido tomó el email entre la comprobación y el guardado
        session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email ya registrado")
    session.refresh(user)
    old, new = changes(before, snapshot(user, USER_FIELDS))
    if new:
        log_event(session, "usuarios.modificar", user=current, detail=user.email, entity="usuario", entity_id=user.id, old=old, new=new)
        session.refresh(user)
    return user


@router.post("/{user_id}/reset-password")
def admin_reset_password(user_id: int, session: SessionDep, current: CanResetPassword):
    """Genera una contraseña temporal, que se muestra una sola vez al administrador."""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    if user.id == current.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Para tu propia cuenta usá «Cambiar contraseña» en Mi cuenta")
    temporary = secrets.token_urlsafe(9)  # 12 caracteres
    user.password_hash = hash_password(temporary)
    session.add(user)
    session.commit()
    log_event(session, "usuarios.resetear_clave", user=current, detail=user.email, entity="usuario", entity_id=user.id)
    notify(session, user.id, "seguridad", "Un administrador restableció tu contraseña. Cambiala desde Mi cuenta.", "/account")
    return {"temporary_password": temporary}
