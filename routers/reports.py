# ------------------------------------------------------------
# Reportes e indicadores para el administrador.
# Solo ADMIN (acción usuarios:administrar_permisos).
# ------------------------------------------------------------
from __future__ import annotations
from typing import Annotated, List
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlmodel import Session, SQLModel, select

from database import get_session
from core.permissions import require_action
from schema.payments import Payment, PaymentStatus
from schema.reservations import Reservation
from schema.services import Service
from schema.users import User

router = APIRouter(prefix="/reports", tags=["reports"])

SessionDep = Annotated[Session, Depends(get_session)]
AdminUser = Annotated[User, Depends(require_action("usuarios:administrar_permisos"))]


class CountItem(SQLModel):
    label: str
    count: int


class MonthItem(SQLModel):
    month: str  # AAAA-MM
    reservations: int
    commission: float


class ReportSummary(SQLModel):
    total_users: int
    total_services: int
    total_reservations: int
    total_commission: float
    reservations_by_status: List[CountItem]
    by_month: List[MonthItem]
    top_services: List[CountItem]


@router.get("/summary", response_model=ReportSummary)
def summary(session: SessionDep, current: AdminUser):
    # Todo con agregaciones en SQL: una consulta por indicador, no por fila.
    total_users = session.exec(select(func.count()).select_from(User)).one()
    total_services = session.exec(select(func.count()).select_from(Service)).one()
    total_reservations = session.exec(select(func.count()).select_from(Reservation)).one()
    total_commission = session.exec(
        select(func.coalesce(func.sum(Payment.commission), 0)).where(Payment.status == PaymentStatus.COMPLETED)
    ).one()

    by_status = session.exec(
        select(Reservation.status, func.count()).group_by(Reservation.status)
    ).all()

    month_res = func.to_char(Reservation.created_at, "YYYY-MM")
    res_by_month = dict(session.exec(select(month_res, func.count()).group_by(month_res)).all())
    month_pay = func.to_char(Payment.created_at, "YYYY-MM")
    com_by_month = dict(session.exec(
        select(month_pay, func.coalesce(func.sum(Payment.commission), 0))
        .where(Payment.status == PaymentStatus.COMPLETED)
        .group_by(month_pay)
    ).all())
    months = sorted(set(res_by_month) | set(com_by_month))[-6:]

    top = session.exec(
        select(Service.title, func.count(Reservation.id).label("n"))
        .join(Reservation, Reservation.service_id == Service.id)
        .group_by(Service.id, Service.title)
        .order_by(func.count(Reservation.id).desc())
        .limit(5)
    ).all()

    return ReportSummary(
        total_users=total_users,
        total_services=total_services,
        total_reservations=total_reservations,
        total_commission=float(total_commission),
        reservations_by_status=[CountItem(label=getattr(s, "value", str(s)), count=n) for s, n in by_status],
        by_month=[MonthItem(month=m, reservations=res_by_month.get(m, 0), commission=float(com_by_month.get(m, 0))) for m in months],
        top_services=[CountItem(label=t, count=n) for t, n in top],
    )
