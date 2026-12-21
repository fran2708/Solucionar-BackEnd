# ------------------------------------------------------------
# Administración del modelo de seguridad: GRUPO, ACCION y su
# asignación a USUARIO. Cada operación exige su propia acción (grupos:*, usuarios:bloquear).
# ------------------------------------------------------------
from __future__ import annotations
from typing import Annotated, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, SQLModel, select

from database import get_session
from core.permissions import require_action, user_has_action
from routers.auth import get_current_user
from core.audit import log_event
from schema.users import User
from schema.groups import Group, Action, GroupPublic, GroupCreate, GroupUpdate, ActionPublic, ActionCreate, UserGroup

router = APIRouter(prefix="/groups", tags=["groups"])

# Grupos que el sistema necesita (los crea la migración g1 y el registro asigna por nombre de rol).
SYSTEM_GROUPS = {"USER", "PROVIDER", "ADMIN"}

SessionDep = Annotated[Session, Depends(get_session)]
ManageGroups = Annotated[User, Depends(require_action("grupos:administrar"))]
AssignUsers = Annotated[User, Depends(require_action("grupos:asignar_usuarios"))]
BlockUsers = Annotated[User, Depends(require_action("usuarios:bloquear"))]


def _can_list_groups(current: Annotated[User, Depends(get_current_user)]) -> User:
    """Listing groups is needed to administer them and to assign users to them."""
    if not (user_has_action(current, "grupos:administrar") or user_has_action(current, "grupos:asignar_usuarios")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No autorizado para esta acción")
    return current


@router.get("/", response_model=List[GroupPublic])
def list_groups(session: SessionDep, current: Annotated[User, Depends(_can_list_groups)]):
    return session.exec(select(Group)).all()


@router.post("/", response_model=GroupPublic, status_code=status.HTTP_201_CREATED)
def create_group(payload: GroupCreate, session: SessionDep, current: ManageGroups):
    existing = session.exec(select(Group).where(Group.name == payload.name)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Ya existe un grupo con ese nombre")
    group = Group(name=payload.name, description=payload.description)
    session.add(group)
    session.commit()
    session.refresh(group)
    log_event(session, "grupos.crear", user=current, detail=group.name)
    return group


@router.put("/{group_id}", response_model=GroupPublic)
def update_group(group_id: int, payload: GroupUpdate, session: SessionDep, current: ManageGroups):
    group = session.get(Group, group_id)
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grupo no encontrado")
    if group.name in SYSTEM_GROUPS and (
        (payload.name is not None and payload.name != group.name) or payload.active is False
    ):
        raise HTTPException(status_code=400, detail="Los grupos del sistema no se pueden renombrar ni desactivar")
    if payload.name is not None and payload.name != group.name:
        if session.exec(select(Group).where(Group.name == payload.name)).first():
            raise HTTPException(status_code=400, detail="Ya existe un grupo con ese nombre")
        group.name = payload.name
    if payload.description is not None:
        group.description = payload.description
    if payload.active is not None:
        group.active = payload.active
    session.add(group)
    session.commit()
    session.refresh(group)
    log_event(session, "grupos.modificar", user=current, detail=group.name)
    return group


@router.delete("/{group_id}")
def delete_group(group_id: int, session: SessionDep, current: ManageGroups):
    group = session.get(Group, group_id)
    if not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grupo no encontrado")
    if group.name in SYSTEM_GROUPS:
        raise HTTPException(status_code=400, detail="Los grupos del sistema no se pueden eliminar")
    if session.exec(select(UserGroup).where(UserGroup.group_id == group_id)).first():
        raise HTTPException(status_code=400, detail="El grupo tiene usuarios asignados: quitalos antes de eliminarlo")
    name = group.name
    session.delete(group)  # la tabla group_actions se limpia por la relación secundaria
    session.commit()
    log_event(session, "grupos.eliminar", user=current, detail=name)
    return {"status": "ok"}


@router.get("/actions", response_model=List[ActionPublic])
def list_actions(session: SessionDep, current: ManageGroups):
    return session.exec(select(Action)).all()


@router.post("/actions", response_model=ActionPublic, status_code=status.HTTP_201_CREATED)
def create_action(payload: ActionCreate, session: SessionDep, current: ManageGroups):
    action = Action(name=payload.name, description=payload.description, modulo=payload.modulo)
    session.add(action)
    session.commit()
    session.refresh(action)
    return action


@router.post("/{group_id}/acciones/{action_id}", response_model=GroupPublic)
def asignar_accion(group_id: int, action_id: int, session: SessionDep, current: ManageGroups):
    """GRUPO.asignar(accion)"""
    group = session.get(Group, group_id)
    action = session.get(Action, action_id)
    if not group or not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grupo o acción no encontrada")
    if action not in group.actions:
        group.actions.append(action)
        session.add(group)
        session.commit()
        session.refresh(group)
        log_event(session, "grupos.asignar_accion", user=current, detail=f"{group.name} <- {action.clave}")
    return group


@router.delete("/{group_id}/acciones/{action_id}", response_model=GroupPublic)
def revocar_accion(group_id: int, action_id: int, session: SessionDep, current: ManageGroups):
    """GRUPO.revocar(accion)"""
    group = session.get(Group, group_id)
    action = session.get(Action, action_id)
    if not group or not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grupo o acción no encontrada")
    if action in group.actions:
        group.actions.remove(action)
        session.add(group)
        session.commit()
        session.refresh(group)
        log_event(session, "grupos.revocar_accion", user=current, detail=f"{group.name} -/- {action.clave}")
    return group


@router.post("/users/{user_id}/grupos/{group_id}")
def agregar_a_grupo(user_id: int, group_id: int, session: SessionDep, current: AssignUsers):
    """USUARIO.agregarAGrupo(grupo)"""
    user = session.get(User, user_id)
    group = session.get(Group, group_id)
    if not user or not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario o grupo no encontrado")
    if group not in user.groups:
        user.groups.append(group)
        session.add(user)
        session.commit()
        log_event(session, "usuarios.agregar_a_grupo", user=current, detail=f"{user.email} -> {group.name}")
    return {"status": "ok"}


@router.delete("/users/{user_id}/grupos/{group_id}")
def quitar_de_grupo(user_id: int, group_id: int, session: SessionDep, current: AssignUsers):
    """USUARIO.quitarDeGrupo(grupo)"""
    user = session.get(User, user_id)
    group = session.get(Group, group_id)
    if not user or not group:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario o grupo no encontrado")
    if group in user.groups:
        user.groups.remove(group)
        session.add(user)
        session.commit()
        log_event(session, "usuarios.quitar_de_grupo", user=current, detail=f"{user.email} -/> {group.name}")
    return {"status": "ok"}


class BloquearRequest(SQLModel):
    motivo: str | None = None


@router.post("/users/{user_id}/bloquear")
def bloquear_usuario(user_id: int, payload: BloquearRequest, session: SessionDep, current: BlockUsers):
    """USUARIO.bloquear(motivo)"""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    user.is_active = False
    user.motivo_bloqueo = payload.motivo
    session.add(user)
    session.commit()
    log_event(session, "usuarios.bloquear", user=current, detail=f"{user.email}: {payload.motivo or 'sin motivo'}")
    return {"status": "ok"}


@router.post("/users/{user_id}/desbloquear")
def desbloquear_usuario(user_id: int, session: SessionDep, current: BlockUsers):
    """USUARIO.desbloquear()"""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    user.is_active = True
    user.motivo_bloqueo = None
    session.add(user)
    session.commit()
    log_event(session, "usuarios.desbloquear", user=current, detail=user.email)
    return {"status": "ok"}
