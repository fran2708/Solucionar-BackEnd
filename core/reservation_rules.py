# ------------------------------------------------------------
# Regla de negocio: quién puede mover una reserva a qué estado.
# Función pura (sin base de datos) para poder probarla de forma aislada.
# ------------------------------------------------------------
from __future__ import annotations
from fastapi import HTTPException, status

from schema.reservations import ReservationStatus

FINAL_STATUSES = {
    ReservationStatus.CANCELLED_BY_CLIENT,
    ReservationStatus.CANCELLED_BY_PROVIDER,
    ReservationStatus.COMPLETED,
}

# Each provider-side status needs its own action.
PROVIDER_ACTIONS = {
    ReservationStatus.CONFIRMED: "reservas:aceptar",
    ReservationStatus.CANCELLED_BY_PROVIDER: "reservas:rechazar",
    ReservationStatus.COMPLETED: "reservas:finalizar",
}
PROVIDER_STATUSES = set(PROVIDER_ACTIONS)


def check_status_change(
    current: ReservationStatus,
    new: ReservationStatus,
    *,
    is_reservation_client: bool,
    allowed_provider_statuses: set[ReservationStatus],
    owns_service: bool,
) -> None:
    """Lanza HTTPException si el cambio no está permitido; si no, no hace nada."""
    if current in FINAL_STATUSES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La reserva ya fue finalizada y no admite cambios.")

    if new == ReservationStatus.CANCELLED_BY_CLIENT:
        if not is_reservation_client:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el cliente puede cancelar esta reserva.")
    elif new in PROVIDER_STATUSES:
        if new not in allowed_provider_statuses:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el proveedor puede realizar esta acción.")
        if not owns_service:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permisos sobre esta reserva.")
        # Aceptar solo desde pendiente; resolver solo desde confirmada.
        if new == ReservationStatus.CONFIRMED and current != ReservationStatus.PENDING:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Solo se puede aceptar una reserva pendiente.")
        if new == ReservationStatus.COMPLETED and current != ReservationStatus.CONFIRMED:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Primero hay que aceptar la reserva.")
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Estado solicitado no soportado.")


def refunds_payment(current: ReservationStatus, new: ReservationStatus) -> bool:
    """True if moving a reservation from `current` to `new` returns the payment.

    The provider's reject or cancel always refunds. The client's cancel refunds only while the
    provider has not accepted yet (pending); after that the money stays and is released to the
    provider (see core/income.py).
    """
    if new == ReservationStatus.CANCELLED_BY_PROVIDER:
        return True
    return new == ReservationStatus.CANCELLED_BY_CLIENT and current == ReservationStatus.PENDING
