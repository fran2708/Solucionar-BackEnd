# ------------------------------------------------------------
# Notificaciones dentro de la plataforma (campanita). Sin correo ni push.
# Tipos: reserva_nueva, reserva_estado, resena_nueva, resena_respuesta
# ------------------------------------------------------------
from __future__ import annotations
import logging
from sqlmodel import Session

from schema.notifications import Notification
from schema.reservations import Reservation
from schema.services import Service
from schema.users import User


log = logging.getLogger(__name__)


def notify(session: Session, user_id: int, type: str, message: str, link: str | None = None) -> None:
    """Best-effort: un fallo al avisar no debe romper la acción principal. Llamar siempre después de su commit."""
    try:
        session.add(Notification(user_id=user_id, type=type, message=message, link=link))
        session.commit()
    except Exception:
        session.rollback()
        log.exception("No se pudo guardar la notificación %s", type)


def notify_new_reservation(session: Session, reservation: Reservation) -> None:
    try:
        service = session.get(Service, reservation.service_id)
        client = session.get(User, reservation.client_id)
    except Exception:
        session.rollback()
        log.exception("No se pudo armar la notificación de reserva nueva")
        return
    if service and client:
        notify(
            session, service.provider_id, "reserva_nueva",
            f"{client.full_name} reservó “{service.title}”.", "/account",
        )
