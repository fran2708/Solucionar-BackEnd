from __future__ import annotations
from datetime import datetime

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


class AuditLogPublic(SQLModel):
    id: int
    created_at: datetime
    user_id: int | None = None
    user_email: str | None = None
    action: str
    detail: str | None = None
