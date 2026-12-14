# ------------------------------------------------------------
# Esquemas Pydantic para autenticación (entrada/salida).
# NO contienen endpoints ni lógica.
# ------------------------------------------------------------
from __future__ import annotations
from datetime import date, datetime
import re
from pydantic import BaseModel, EmailStr, field_validator
from sqlmodel import Field, SQLModel
from typing import List, Optional
from core.enums import Role, TaxStatus, TipoDocumento
from schema.groups import GroupPublic


class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    phone: str | None = None
    # role está controlado por el backend; no confiar en el input del cliente
    role: str = "USER"


class UserOut(BaseModel):
    id: int
    email: EmailStr
    phone: str | None
    role: str
    is_active: bool


class RegisterRequest(SQLModel):
    full_name: str
    email: str
    password: str
    phone: Optional[str] = None
    province: Optional[str] = None
    city: Optional[str] = None
    tipo_documento: Optional[TipoDocumento] = None
    nro_documento: Optional[str] = None
    fecha_nacimiento: Optional[date] = None


class UserPublic(SQLModel):
    id: int
    full_name: str
    email: str
    role: Role

class UserProfilePublic(SQLModel):
    id: int
    full_name: str
    email: str
    phone: str | None = None
    province: str | None = None
    city: str | None = None
    role: Role
    tipo_documento: Optional[TipoDocumento] = None
    nro_documento: Optional[str] = None
    fecha_nacimiento: Optional[date] = None
    ultimo_acceso: Optional[datetime] = None
    motivo_bloqueo: Optional[str] = None
    groups: List[GroupPublic] = []

class UserProfileUpdate(SQLModel):
    full_name: str | None = None
    phone: str | None = None
    province: str | None = None
    city: str | None = None
    tipo_documento: Optional[TipoDocumento] = None
    nro_documento: Optional[str] = None
    fecha_nacimiento: Optional[date] = None


class ProviderUpsertRequest(SQLModel):
    legal_name: str
    cuit_or_cuil: str
    tax_status: TaxStatus
    fiscal_address: Optional[str] = None
    service_areas: Optional[str] = None
    category: Optional[str] = None
    has_invoice: bool = True
    bank_alias: Optional[str] = None
    bank_cbu: Optional[str] = None


class ProviderPublic(SQLModel):
    id: int
    user_id: int
    legal_name: str
    cuit_or_cuil: str
    tax_status: TaxStatus
    category: Optional[str] = None
    fiscal_address: Optional[str] = None
    service_areas: Optional[str] = None
    has_invoice: bool = True
    bank_alias: Optional[str] = None
    bank_cbu: Optional[str] = None
    # Campos eliminados de la API pública


class UserAdminPublic(SQLModel):
    id: int
    full_name: str
    email: str
    role: Role
    is_active: bool
    phone: Optional[str] = None
    province: Optional[str] = None
    city: Optional[str] = None
    tipo_documento: Optional[TipoDocumento] = None
    nro_documento: Optional[str] = None
    fecha_nacimiento: Optional[date] = None
    motivo_bloqueo: Optional[str] = None
    groups: List[GroupPublic] = []


class AdminUserUpdate(SQLModel):
    """Edición de datos de un usuario por el administrador (solo se actualizan los campos enviados)."""
    full_name: str | None = Field(default=None, min_length=1)
    email: str | None = None
    phone: str | None = None
    province: str | None = None
    city: str | None = None
    tipo_documento: Optional[TipoDocumento] = None
    nro_documento: Optional[str] = None
    fecha_nacimiento: Optional[date] = None

    @field_validator("email")
    @classmethod
    def _email_shape(cls, v: str | None) -> str | None:
        # igual de permisivo que el registro: solo se exige algo@algo
        if v is not None and not re.match(r"^[^@\s]+@[^@\s]+$", v):
            raise ValueError("Email inválido")
        return v