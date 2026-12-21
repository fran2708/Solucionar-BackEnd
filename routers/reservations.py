from __future__ import annotations
from typing import List, Annotated
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from database import get_session
from schema.reservations import (
    Reservation,
    ReservationCreate,
    ReservationPublic,
    ReservationStatus,
    ReservationStatusUpdate,
)
from schema.reviews import ReservationReview, ReservationReviewPublic
from schema.services import Service
from schema.users import User
from core.audit import log_event
from core.notifications import notify
from core.reservation_rules import PROVIDER_ACTIONS, check_status_change, refunds_payment
from core.payment_gateways import refund_reservation_payment
from core.permissions import user_has_action
from routers.auth import get_current_user

router = APIRouter(
    prefix="/reservations",
    tags=["reservations"],
)

SessionDep = Annotated[Session, Depends(get_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]

@router.post("/", response_model=ReservationPublic, status_code=status.HTTP_201_CREATED)
def create_reservation(
    payload: ReservationCreate,
    session: SessionDep,
    current_user: CurrentUser,
):
    """
    Crea una nueva reserva para un servicio.
    El usuario actual (cliente) realiza la reserva.
    """
    service = session.get(Service, payload.service_id)
    if not service or not service.active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Servicio no encontrado o inactivo",
        )

    if service.provider_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes reservar tu propio servicio.",
        )

    # Validar que la fecha de reserva esté dentro de la disponibilidad del servicio
    if service.availability_start_date and payload.reservation_datetime.date() < service.availability_start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La fecha de reserva es anterior a la disponibilidad del servicio.",
        )
    if service.availability_end_date and payload.reservation_datetime.date() > service.availability_end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La fecha de reserva es posterior a la disponibilidad del servicio.",
        )

    # TODO: Añadir validación más compleja, ej:
    # - No superponer con otras reservas confirmadas para el mismo servicio/proveedor.
    # - Validar contra los `ServiceSchedule` (horarios por día de semana).

    # New flow: reservations must be created only after successful payment.
    # Direct reservation creation is disabled; instruct the client to create a payment intent instead.
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Las reservas ahora se crean solo después del pago. Crea un intent de pago en /payments/ con los datos de la reserva.",
    )


@router.get("/my-reservations", response_model=List[ReservationPublic])
def get_my_reservations(session: SessionDep, current_user: CurrentUser):
    """
    Obtiene todas las reservas hechas por el usuario actual (como cliente).
    """
    statement = select(Reservation).where(Reservation.client_id == current_user.id)
    reservations = session.exec(statement.order_by(Reservation.reservation_datetime.desc())).all()
    return _hydrate_reviews(reservations, session)


@router.get("/provider-reservations", response_model=List[ReservationPublic])
def get_provider_reservations(session: SessionDep, current_user: CurrentUser):
    """
    Obtiene todas las reservas para los servicios ofrecidos por el usuario actual (como proveedor).
    """
    if not user_has_action(current_user, "reservas:ver_como_proveedor"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No eres un proveedor.",
        )

    # Obtener los IDs de todos los servicios del proveedor actual
    provider_services_ids_stmt = select(Service.id).where(Service.provider_id == current_user.id)
    provider_services_ids = list(session.exec(provider_services_ids_stmt))

    if not provider_services_ids:
        return []

    statement = select(Reservation).where(Reservation.service_id.in_(provider_services_ids))
    reservations = session.exec(statement.order_by(Reservation.reservation_datetime.desc())).all()
    return _hydrate_reviews(reservations, session)


def _hydrate_reviews(reservations: List[Reservation], session: Session) -> List[ReservationPublic]:
    if not reservations:
        return []
    reservation_ids = [reservation.id for reservation in reservations]
    review_stmt = select(ReservationReview).where(ReservationReview.reservation_id.in_(reservation_ids))
    reviews = session.exec(review_stmt).all()
    review_map = {review.reservation_id: review for review in reviews}

    payloads: List[ReservationPublic] = []
    for reservation in reservations:
        payload = ReservationPublic.model_validate(reservation, from_attributes=True)
        review = review_map.get(reservation.id)
        if review:
            payload.review = ReservationReviewPublic.model_validate(review, from_attributes=True)
        payloads.append(payload)
    return payloads


@router.patch("/{reservation_id}/status", response_model=ReservationPublic)
def update_reservation_status(
    reservation_id: int,
    payload: ReservationStatusUpdate,
    session: SessionDep,
    current_user: CurrentUser,
):
    reservation = session.get(Reservation, reservation_id)
    if not reservation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reserva no encontrada",
        )

    new_status = payload.status
    allowed_provider_statuses = {
        s for s, action in PROVIDER_ACTIONS.items() if user_has_action(current_user, action)
    }
    owns_service = False
    if new_status in allowed_provider_statuses:
        service = session.get(Service, reservation.service_id)
        owns_service = bool(service and service.provider_id == current_user.id)
    check_status_change(
        reservation.status,
        new_status,
        is_reservation_client=reservation.client_id == current_user.id,
        allowed_provider_statuses=allowed_provider_statuses,
        owns_service=owns_service,
    )

    old_status = reservation.status
    reservation.status = new_status
    refunded = False
    if new_status == ReservationStatus.CANCELLED_BY_PROVIDER:
        reservation.rejection_reason = (payload.reason or "").strip() or None
    if refunds_payment(old_status, new_status):
        # Rechazo o cancelación del proveedor, o cancelación del cliente antes de que el proveedor acepte:
        # se devuelve el cobro en la misma transacción.
        refunded = refund_reservation_payment(session, reservation.id)
    session.add(reservation)
    session.commit()
    session.refresh(reservation)
    log_event(session, "reservas.cambiar_estado", user=current_user,
              detail=f"reserva {reservation.id} -> {new_status.value}" + (" (pago reembolsado)" if refunded else ""),
              entity="reserva", entity_id=reservation.id, old={"status": old_status.value}, new={"status": new_status.value})
    service = session.get(Service, reservation.service_id)
    if service:
        if new_status == ReservationStatus.CANCELLED_BY_CLIENT:
            notify(session, service.provider_id, "reserva_estado", f"{current_user.full_name} canceló su reserva de “{service.title}”." + ("" if old_status != ReservationStatus.CONFIRMED else " Como ya la habías aceptado, recibís el importe menos la comisión."), "/account")
            if refunded:
                notify(session, reservation.client_id, "reserva_estado", f"Cancelaste tu reserva de “{service.title}” y se devolvió el pago.", "/account")
        elif new_status == ReservationStatus.CONFIRMED:
            notify(session, reservation.client_id, "reserva_estado", f"El proveedor aceptó tu reserva de “{service.title}”.", "/account")
        elif new_status == ReservationStatus.CANCELLED_BY_PROVIDER:
            why = f" Motivo: {reservation.rejection_reason}" if reservation.rejection_reason else ""
            notify(session, reservation.client_id, "reserva_estado", f"El proveedor canceló tu reserva de “{service.title}” y se devolvió el pago.{why}", "/account")
        elif new_status == ReservationStatus.COMPLETED:
            notify(session, reservation.client_id, "reserva_estado", f"Tu reserva de “{service.title}” fue resuelta. Ya podés dejar una reseña.", "/account")
    session.refresh(reservation)  # log_event y notify hacen commit y expiran el objeto
    return reservation
