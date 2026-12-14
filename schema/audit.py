from __future__ import annotations
from datetime import datetime

from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel


class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_log"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    # Sin FK a propósito: el registro de auditoría debe sobrevivir al usuario y admitir intentos con emails inexistentes.
    user_id: int | None = Field(default=None, index=True)
    user_email: str | None = Field(default=None, index=True)
    action: str = Field(index=True)
    detail: str | None = None
    # Trazabilidad de elementos críticos (servicio, reserva): qué registro y sus valores antes/después.
    entity: str | None = Field(default=None, index=True)
    entity_id: int | None = Field(default=None, index=True)
    old_value: dict | None = Field(default=None, sa_column=Column(JSON))
    new_value: dict | None = Field(default=None, sa_column=Column(JSON))


class AuditLogPublic(SQLModel):
    id: int
    created_at: datetime
    user_id: int | None = None
    user_email: str | None = None
    action: str
    detail: str | None = None
    entity: str | None = None
    entity_id: int | None = None
    old_value: dict | None = None
    new_value: dict | None = None
