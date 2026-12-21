from __future__ import annotations
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select
from sqlalchemy import exists, func

from routers.auth import get_current_user, SessionDep
from schema.users import User
from schema.auth import ProviderUpsertRequest, ProviderPublic
from schema.providers import ProviderProfile
from schema.services import Service
from schema.reservations import Reservation, ReservationStatus
from schema.reviews import ReservationReview
from schema.payments import Payment, PaymentStatus
from schema.favorites import Favorite
from schema.groups import Group
from core.report_rules import rate
from core.enums import Role, CATEGORY_CHOICES, SERVICE_AREA_CHOICES

router = APIRouter(prefix="/providers", tags=["providers"])

@router.get("/me", response_model=ProviderPublic | None)
def get_my_provider(current_user: Annotated[User, Depends(get_current_user)], session: SessionDep):
    profile = session.exec(select(ProviderProfile).where(ProviderProfile.user_id == current_user.id)).first()
    if not profile:
        return None
    return ProviderPublic(
        id=profile.id,
        user_id=profile.user_id,
        legal_name=profile.legal_name,
        cuit_or_cuil=profile.cuit_or_cuil,
        tax_status=profile.tax_status,
        category=profile.category,
    )

@router.get("/me/dashboard")
def provider_dashboard(current_user: Annotated[User, Depends(get_current_user)], session: SessionDep):
    """
    Métricas del proveedor: servicios, reservas, calificación e ingresos netos.
    """
    profile = session.exec(select(ProviderProfile).where(ProviderProfile.user_id == current_user.id)).first()
    if not profile:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No sos proveedor activo")

    services_published = int(
        session.exec(
            select(func.count())
            .select_from(Service)
            .where(Service.provider_id == current_user.id, Service.active == True)  # noqa: E712
        ).one() or 0
    )

    reservations_total = int(
        session.exec(
            select(func.count())
            .select_from(Reservation)
            .join(Service, Reservation.service_id == Service.id)
            .where(Service.provider_id == current_user.id)
        ).one() or 0
    )

    reservations_completed = int(
        session.exec(
            select(func.count())
            .select_from(Reservation)
            .join(Service, Reservation.service_id == Service.id)
            .where(
                Service.provider_id == current_user.id,
                Reservation.status == ReservationStatus.COMPLETED.value,
            )
        ).one() or 0
    )

    rating_row = session.exec(
        select(func.avg(ReservationReview.rating), func.count(ReservationReview.id))
        .select_from(ReservationReview)
        .join(Service, ReservationReview.service_id == Service.id)
        .where(Service.provider_id == current_user.id)
    ).one()
    rating_average = float(rating_row[0]) if rating_row[0] is not None else 0.0
    rating_count = int(rating_row[1]) if rating_row[1] is not None else 0

    # Favoritos: usuarios que guardaron alguno de sus servicios activos.
    favorites_count = int(
        session.exec(
            select(func.count())
            .select_from(Favorite)
            .join(Service, Favorite.service_id == Service.id)
            .where(Service.provider_id == current_user.id, Service.active == True)  # noqa: E712
        ).one() or 0
    )

    # Ingresos: monto neto (sin comisión) de los pagos cobrados de sus servicios,
    # sin contar las reservas canceladas.
    revenue_total = float(
        session.exec(
            select(func.coalesce(func.sum(Payment.net_amount), 0))
            .select_from(Payment)
            .join(Service, Payment.service_id == Service.id)
            .join(Reservation, Payment.reservation_id == Reservation.id)
            .where(
                Service.provider_id == current_user.id,
                Payment.status == PaymentStatus.COMPLETED,
                Reservation.status.in_([ReservationStatus.PENDING.value, ReservationStatus.CONFIRMED.value, ReservationStatus.COMPLETED.value]),
            )
        ).one()
    )

    # Desglose por servicio y por mes: una consulta agrupada por indicador, no por fila.
    owned = Service.provider_id == current_user.id
    counted = [ReservationStatus.PENDING.value, ReservationStatus.CONFIRMED.value, ReservationStatus.COMPLETED.value]
    cancelled_values = [ReservationStatus.CANCELLED_BY_CLIENT.value, ReservationStatus.CANCELLED_BY_PROVIDER.value]

    svc_rows = session.exec(select(Service.id, Service.title).where(owned, Service.active == True)).all()  # noqa: E712
    res_by_svc = dict(session.exec(
        select(Reservation.service_id, func.count()).join(Service, Reservation.service_id == Service.id)
        .where(owned).group_by(Reservation.service_id)
    ).all())
    rev_by_svc = dict(session.exec(
        select(Payment.service_id, func.coalesce(func.sum(Payment.net_amount), 0))
        .join(Service, Payment.service_id == Service.id).join(Reservation, Payment.reservation_id == Reservation.id)
        .where(owned, Payment.status == PaymentStatus.COMPLETED, Reservation.status.in_(counted))
        .group_by(Payment.service_id)
    ).all())
    fav_by_svc = dict(session.exec(
        select(Favorite.service_id, func.count()).join(Service, Favorite.service_id == Service.id)
        .where(owned).group_by(Favorite.service_id)
    ).all())
    never = ~exists().where(Reservation.client_id == Favorite.user_id, Reservation.service_id == Favorite.service_id)
    saved_by_svc = dict(session.exec(
        select(Favorite.service_id, func.count()).join(Service, Favorite.service_id == Service.id)
        .where(owned, never).group_by(Favorite.service_id)
    ).all())
    by_service = [
        {
            "service_id": sid,
            "title": title,
            "reservations": int(res_by_svc.get(sid, 0)),
            "revenue": round(float(rev_by_svc.get(sid, 0)), 2),
            "favorites": int(fav_by_svc.get(sid, 0)),
            "saved_not_booked": int(saved_by_svc.get(sid, 0)),
        }
        for sid, title in svc_rows
    ]

    rm = func.to_char(Reservation.created_at, "YYYY-MM")
    res_by_month = dict(session.exec(
        select(rm, func.count()).join(Service, Reservation.service_id == Service.id).where(owned).group_by(rm)
    ).all())
    pm = func.to_char(Payment.created_at, "YYYY-MM")
    rev_by_month = dict(session.exec(
        select(pm, func.coalesce(func.sum(Payment.net_amount), 0))
        .join(Service, Payment.service_id == Service.id).join(Reservation, Payment.reservation_id == Reservation.id)
        .where(owned, Payment.status == PaymentStatus.COMPLETED, Reservation.status.in_(counted))
        .group_by(pm)
    ).all())
    by_month = [
        {"month": m, "reservations": int(res_by_month.get(m, 0)), "revenue": round(float(rev_by_month.get(m, 0)), 2)}
        for m in sorted(set(res_by_month) | set(rev_by_month))[-6:]
    ]

    cancelled_total = int(session.exec(
        select(func.count()).select_from(Reservation).join(Service, Reservation.service_id == Service.id)
        .where(owned, Reservation.status.in_(cancelled_values))
    ).one() or 0)

    return {
        "provider_id": profile.id,
        "rates": {
            "completion": rate(reservations_completed, reservations_total),
            "cancellation": rate(cancelled_total, reservations_total),
        },
        "by_service": by_service,
        "by_month": by_month,
        "totals": {
            "services_published": services_published,
            "reservations_total": reservations_total,
            "reservations_completed": reservations_completed,
            "favorites_count": favorites_count,
        },
        "ratings": {
            "average": round(rating_average, 2),
            "count": rating_count,
        },
        "revenue": {
            "total": round(revenue_total, 2),
            "currency": "ARS",
        }
    }

@router.put("/me", response_model=ProviderPublic)
def upsert_my_provider(payload: ProviderUpsertRequest, current_user: Annotated[User, Depends(get_current_user)], session: SessionDep):
    # Validate CUIT/CUIL: 11 digits + check digit (módulo 11)
    def _valid_cuit(cuit: str) -> bool:
        if not cuit or not cuit.isdigit() or len(cuit) != 11:
            return False
        weights = [5,4,3,2,7,6,5,4,3,2]
        total = sum(int(d)*w for d,w in zip(cuit[:10], weights))
        dv = 11 - (total % 11)
        if dv == 11: dv = 0
        if dv == 10: dv = 9
        return dv == int(cuit[-1])

    if not _valid_cuit(payload.cuit_or_cuil):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="CUIT/CUIL inválido")

    if payload.has_invoice:
        if not (payload.bank_alias or payload.bank_cbu):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Debes informar bank_alias o bank_cbu para pagos")

    # Validar choices de categoría y zonas de trabajo si vienen informados
    if payload.category and payload.category not in CATEGORY_CHOICES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Categoría inválida")
    if payload.service_areas and payload.service_areas not in SERVICE_AREA_CHOICES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Zona de trabajo inválida")

    profile = session.exec(select(ProviderProfile).where(ProviderProfile.user_id == current_user.id)).first()
    if not profile:
        profile = ProviderProfile(user_id=current_user.id, **payload.model_dump())
        session.add(profile)
    else:
        for k, v in payload.model_dump().items():
            setattr(profile, k, v)
    # elevate user role if profile is valid
    current_user.role = Role.PROVIDER

    provider_group = session.exec(select(Group).where(Group.name == Role.PROVIDER.value)).first()
    if provider_group and provider_group not in current_user.groups:
        current_user.groups.append(provider_group)

    session.add(current_user)
    session.commit()
    session.refresh(profile)

    return ProviderPublic(
        id=profile.id,
        user_id=profile.user_id,
        legal_name=profile.legal_name,
        cuit_or_cuil=profile.cuit_or_cuil,
        tax_status=profile.tax_status,
        category=profile.category,
        fiscal_address=profile.fiscal_address,
        service_areas=profile.service_areas,
        has_invoice=profile.has_invoice,
        bank_alias=profile.bank_alias,
        bank_cbu=profile.bank_cbu,
    )

@router.get("/me/status")
def provider_onboarding_status(current_user: Annotated[User, Depends(get_current_user)], session: SessionDep):
    profile = session.exec(select(ProviderProfile).where(ProviderProfile.user_id == current_user.id)).first()
    if not profile:
        return {"completed": False, "percent": 0, "missing": [
            "legal_name","cuit_or_cuil","tax_status","has_invoice","bank_alias_or_cbu"
        ]}

    missing: list[str] = []
    def req(field: str, ok: bool):
        if not ok:
            missing.append(field)

    req("legal_name", bool(profile.legal_name))
    req("cuit_or_cuil", bool(profile.cuit_or_cuil))
    req("tax_status", bool(profile.tax_status))
    req("category", bool(profile.category))
    req("service_areas", bool(profile.service_areas))
    req("has_invoice", profile.has_invoice is True)
    req("bank_alias_or_cbu", bool(profile.bank_alias or profile.bank_cbu))

    total = 7
    done = total - len(missing)
    percent = max(0, min(100, int((done/total)*100)))
    return {"completed": len(missing)==0, "percent": percent, "missing": missing}
