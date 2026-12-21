"""SQL conditions for money released to the provider (Payment must be joined with Reservation).

The client's payment is held from the moment it is paid. It is released when the work is done
(reservation completed) or when the client cancels after the provider accepted (no refund, so the
payment stays `completed`). Cancelling while pending refunds the payment, so it never matches here.
"""
from sqlalchemy import and_

from schema.payments import Payment, PaymentStatus
from schema.reservations import Reservation, ReservationStatus


def released():
    return and_(
        Payment.status == PaymentStatus.COMPLETED,
        Reservation.status.in_([ReservationStatus.COMPLETED.value, ReservationStatus.CANCELLED_BY_CLIENT.value]),
    )


def held():
    return and_(
        Payment.status == PaymentStatus.COMPLETED,
        Reservation.status.in_([ReservationStatus.PENDING.value, ReservationStatus.CONFIRMED.value]),
    )
