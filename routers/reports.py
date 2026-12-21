# ------------------------------------------------------------
# Reportes e indicadores para el administrador.
# Requiere la acción reportes:ver.
# ------------------------------------------------------------
from __future__ import annotations
from typing import Annotated, List
from fastapi import APIRouter, Depends
from sqlalchemy import exists, func
from sqlmodel import Session, SQLModel, select

from database import get_session
from core import income
from core.permissions import require_action
from core.report_rules import group_payments, last_months, payment_conversion, rate
from schema.favorites import Favorite
from schema.payments import Payment, PaymentStatus
from schema.providers import ProviderProfile
from schema.reservations import Reservation
from schema.services import Category, Service
from schema.users import User

router = APIRouter(prefix="/reports", tags=["reports"])

SessionDep = Annotated[Session, Depends(get_session)]
CanView = Annotated[User, Depends(require_action("reportes:ver"))]


class CountItem(SQLModel):
    label: str
    count: int


class MonthItem(SQLModel):
    month: str  # AAAA-MM
    reservations: int
    commission: float


class CategoryItem(SQLModel):
    label: str
    reservations: int
    revenue: float  # gross amount of completed payments


class MonthCount(SQLModel):
    month: str  # AAAA-MM
    count: int


class ReportSummary(SQLModel):
    total_users: int
    total_services: int
    total_reservations: int
    total_commission: float
    reservations_by_status: List[CountItem]
    by_month: List[MonthItem]
    top_services: List[CountItem]
    # Indicadores agregados (todos en SQL, sin consultas por fila).
    completion_rate: float
    cancellation_rate: float
    payments_by_bucket: List[CountItem]  # Cobrados, Devueltos, Sin terminar, Descartados
    payment_conversion: float
    top_categories: List[CategoryItem]
    new_users_by_month: List[MonthCount]
    new_providers_by_month: List[MonthCount]  # mes del primer servicio publicado
    unbooked_services_total: int
    unbooked_services: List[CountItem]  # label = título, count = favoritos
    saved_never_booked_total: int
    saved_never_booked_by_service: List[CountItem]


@router.get("/summary", response_model=ReportSummary)
def summary(session: SessionDep, current: CanView):
    # Todo con agregaciones en SQL: una consulta por indicador, no por fila.
    total_users = session.exec(select(func.count()).select_from(User)).one()
    total_services = session.exec(select(func.count()).select_from(Service)).one()
    total_reservations = session.exec(select(func.count()).select_from(Reservation)).one()
    total_commission = session.exec(
        select(func.coalesce(func.sum(Payment.commission), 0))
        .select_from(Payment).join(Reservation, Payment.reservation_id == Reservation.id)
        .where(income.released())  # la comisión cuenta cuando se libera el pago, no mientras está retenido
    ).one()

    by_status = session.exec(
        select(Reservation.status, func.count()).group_by(Reservation.status)
    ).all()

    month_res = func.to_char(Reservation.created_at, "YYYY-MM")
    res_by_month = dict(session.exec(select(month_res, func.count()).group_by(month_res)).all())
    month_pay = func.to_char(Reservation.reservation_datetime, "YYYY-MM")  # mes del servicio
    com_by_month = dict(session.exec(
        select(month_pay, func.coalesce(func.sum(Payment.commission), 0))
        .select_from(Payment).join(Reservation, Payment.reservation_id == Reservation.id)
        .where(income.released())
        .group_by(month_pay)
    ).all())
    months = last_months(6)  # always 6 contiguous months, zeros where nothing happened

    top = session.exec(
        select(Service.title, func.count(Reservation.id).label("n"))
        .join(Reservation, Reservation.service_id == Service.id)
        .group_by(Service.id, Service.title)
        .order_by(func.count(Reservation.id).desc())
        .limit(5)
    ).all()

    status_counts = {getattr(st, "value", str(st)): n for st, n in by_status}
    done = status_counts.get("completed", 0)
    cancelled = status_counts.get("cancelled_by_client", 0) + status_counts.get("cancelled_by_provider", 0)

    pay_counts = {getattr(st, "value", str(st)): n for st, n in session.exec(
        select(Payment.status, func.count()).group_by(Payment.status)
    ).all()}
    buckets = group_payments(pay_counts)

    # Reservas y cobros por categoría (pago cobrado = status completed).
    res_by_cat = dict(session.exec(
        select(Category.name, func.count(Reservation.id))
        .select_from(Reservation)
        .join(Service, Reservation.service_id == Service.id)
        .join(Category, Service.category_id == Category.id)
        .group_by(Category.name)
    ).all())
    rev_by_cat = dict(session.exec(
        select(Category.name, func.coalesce(func.sum(Payment.amount), 0))
        .select_from(Payment)
        .join(Service, Payment.service_id == Service.id)
        .join(Category, Service.category_id == Category.id)
        .where(Payment.status == PaymentStatus.COMPLETED)
        .group_by(Category.name)
    ).all())
    top_categories = sorted(res_by_cat, key=lambda c: (-res_by_cat[c], c))[:5]

    def per_month(col):
        m = func.to_char(col, "YYYY-MM")
        found = dict(session.exec(select(m, func.count()).group_by(m)).all())
        return [MonthCount(month=mm, count=found.get(mm, 0)) for mm in last_months(6)]

    first_service = (
        select(Service.provider_id, func.min(Service.created_at).label("first"))
        .join(ProviderProfile, ProviderProfile.user_id == Service.provider_id)
        .group_by(Service.provider_id).subquery()
    )
    pm = func.to_char(first_service.c.first, "YYYY-MM")
    new_providers = dict(session.exec(select(pm, func.count()).group_by(pm)).all())

    # Servicios activos sin ninguna reserva (con cuántos favoritos tienen).
    no_booking = ~exists().where(Reservation.service_id == Service.id)
    fav_count = (
        select(Favorite.service_id, func.count().label("n")).group_by(Favorite.service_id).subquery()
    )
    unbooked_total = session.exec(
        select(func.count()).select_from(Service).where(Service.active == True, no_booking)  # noqa: E712
    ).one()
    unbooked = session.exec(
        select(Service.title, func.coalesce(fav_count.c.n, 0))
        .outerjoin(fav_count, fav_count.c.service_id == Service.id)
        .where(Service.active == True, no_booking)  # noqa: E712
        .order_by(func.coalesce(fav_count.c.n, 0).desc(), Service.title).limit(10)
    ).all()

    # Guardado pero nunca reservado: favorito de un servicio activo sin reserva de ese usuario.
    never = ~exists().where(Reservation.client_id == Favorite.user_id, Reservation.service_id == Favorite.service_id)
    saved_total = session.exec(
        select(func.count()).select_from(Favorite).join(Service, Favorite.service_id == Service.id)
        .where(Service.active == True, never)  # noqa: E712
    ).one()
    saved_by_service = session.exec(
        select(Service.title, func.count().label("n")).select_from(Favorite)
        .join(Service, Favorite.service_id == Service.id)
        .where(Service.active == True, never)  # noqa: E712
        .group_by(Service.id, Service.title).order_by(func.count().desc(), Service.title).limit(5)
    ).all()

    return ReportSummary(
        total_users=total_users,
        total_services=total_services,
        total_reservations=total_reservations,
        total_commission=float(total_commission),
        reservations_by_status=[CountItem(label=getattr(s, "value", str(s)), count=n) for s, n in by_status],
        by_month=[MonthItem(month=m, reservations=res_by_month.get(m, 0), commission=float(com_by_month.get(m, 0))) for m in months],
        top_services=[CountItem(label=t, count=n) for t, n in top],
        completion_rate=rate(done, total_reservations),
        cancellation_rate=rate(cancelled, total_reservations),
        payments_by_bucket=[
            CountItem(label=lbl, count=buckets[k])
            for k, lbl in (("paid", "Cobrados"), ("refunded", "Devueltos"), ("unfinished", "Sin terminar"), ("discarded", "Descartados"))
        ],
        payment_conversion=payment_conversion(pay_counts),
        top_categories=[
            CategoryItem(label=c, reservations=res_by_cat[c], revenue=float(rev_by_cat.get(c, 0))) for c in top_categories
        ],
        new_users_by_month=per_month(User.created_at),
        new_providers_by_month=[MonthCount(month=m, count=new_providers.get(m, 0)) for m in last_months(6)],
        unbooked_services_total=unbooked_total,
        unbooked_services=[CountItem(label=t, count=n) for t, n in unbooked],
        saved_never_booked_total=saved_total,
        saved_never_booked_by_service=[CountItem(label=t, count=n) for t, n in saved_by_service],
    )
