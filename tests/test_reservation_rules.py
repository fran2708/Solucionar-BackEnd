"""Pruebas de unidad de core.reservation_rules.check_status_change.

Caja blanca (ruta básica): la función tiene 8 decisiones, complejidad ciclomática V = 9, y se
prueba un camino linealmente independiente por cada una (C1 a C9).
Caja negra: partición equivalente de los estados (finales / no finales / no soportados) y de los actores.
"""
import itertools

import pytest
from fastapi import HTTPException

from core.reservation_rules import check_status_change, refunds_payment
from schema.reservations import ReservationStatus as S

P, CONF, CBC, CBP, DONE = S.PENDING, S.CONFIRMED, S.CANCELLED_BY_CLIENT, S.CANCELLED_BY_PROVIDER, S.COMPLETED


PROVIDER_ALL = {CONF, CBP, DONE}  # a provider holding the three actions: aceptar, rechazar, finalizar


def call(current, new, client=False, action=False, owner=False, allowed=None):
    """`action=True` means the actor holds every provider action; `allowed` sets them one by one."""
    allowed = allowed if allowed is not None else (PROVIDER_ALL if action else set())
    check_status_change(current, new, is_reservation_client=client, allowed_provider_statuses=allowed, owns_service=owner)


def error_of(*args, **kwargs):
    with pytest.raises(HTTPException) as e:
        call(*args, **kwargs)
    return e.value.status_code, e.value.detail


# ---------------- Caja blanca: caminos básicos ----------------

def test_c1_reserva_finalizada_no_admite_cambios():
    assert error_of(DONE, CBC, client=True)[0] == 400


def test_c2_cancelar_como_cliente_ajeno():
    assert error_of(P, CBC, client=False) == (403, "Solo el cliente puede cancelar esta reserva.")


def test_c3_cancelar_como_cliente_de_la_reserva():
    call(P, CBC, client=True)


def test_c4_resolver_sin_ser_proveedor():
    assert error_of(P, DONE, action=False, owner=True) == (403, "Solo el proveedor puede realizar esta acción.")


def test_c5_proveedor_de_otro_servicio():
    assert error_of(P, CBP, action=True, owner=False) == (403, "No tienes permisos sobre esta reserva.")


def test_c6_proveedor_dueno_del_servicio():
    call(P, CONF, action=True, owner=True)
    call(P, CBP, action=True, owner=True)
    call(CONF, DONE, action=True, owner=True)


def test_c7_estado_no_soportado():
    assert error_of(P, P, client=True, action=True, owner=True) == (400, "Estado solicitado no soportado.")


def test_c8_aceptar_solo_una_reserva_pendiente():
    assert error_of(CONF, CONF, action=True, owner=True) == (400, "Solo se puede aceptar una reserva pendiente.")


def test_c9_resolver_exige_haber_aceptado():
    assert error_of(P, DONE, action=True, owner=True) == (400, "Primero hay que aceptar la reserva.")


# ---------------- Caja negra: partición equivalente ----------------

NON_FINAL, FINAL = (P, CONF), (CBC, CBP, DONE)
PERMITIDAS = {(P, CONF), (P, CBC), (P, CBP), (CONF, CBC), (CONF, CBP), (CONF, DONE)}


@pytest.mark.parametrize("current,new", list(itertools.product(NON_FINAL + FINAL, list(S))))
def test_tabla_de_transiciones_con_un_actor_con_todos_los_permisos(current, new):
    if (current, new) in PERMITIDAS:
        call(current, new, client=True, action=True, owner=True)
    else:
        assert error_of(current, new, client=True, action=True, owner=True)[0] == 400


@pytest.mark.parametrize("new,client,action,owner,esperado", [
    (CBC, True, False, False, None),   # el cliente cancela
    (CBC, False, True, True, 403),     # el proveedor no cancela como si fuera el cliente
    (CBP, True, False, False, 403),    # el cliente no cancela como proveedor
    (DONE, True, False, False, 403),   # el cliente no resuelve
    (CBP, False, True, True, None),    # el proveedor cancela
    (CONF, False, True, True, None),   # el proveedor acepta
    (CONF, True, False, False, 403),   # el cliente no acepta
    (CONF, False, True, False, 403),   # proveedor de otro servicio no acepta
    (CONF, False, False, False, 403),  # usuario sin relación
])
def test_actores(new, client, action, owner, esperado):
    if esperado is None:
        call(P, new, client=client, action=action, owner=owner)
    else:
        assert error_of(P, new, client=client, action=action, owner=owner)[0] == esperado


def test_proveedor_resuelve_una_reserva_aceptada():
    call(CONF, DONE, action=True, owner=True)
    assert error_of(CONF, DONE, client=True, action=False, owner=False)[0] == 403
    assert error_of(CONF, DONE, action=True, owner=False)[0] == 403


# ---------------- Una acción por operación ----------------

@pytest.mark.parametrize("current,new,permiso", [
    (P, CONF, "aceptar"),
    (P, CBP, "rechazar"),
    (CONF, CBP, "rechazar"),
    (CONF, DONE, "finalizar"),
])
def test_cada_operacion_exige_su_propia_accion(current, new, permiso):
    por_accion = {"aceptar": {CONF}, "rechazar": {CBP}, "finalizar": {DONE}}
    call(current, new, owner=True, allowed=por_accion[permiso])
    for otra, estados in por_accion.items():
        if otra != permiso:
            assert error_of(current, new, owner=True, allowed=estados)[0] == 403


# ---------------- Reembolso ----------------

@pytest.mark.parametrize("current,new,esperado", [
    (P, CBP, True),      # el proveedor rechaza
    (CONF, CBP, True),   # el proveedor cancela una reserva aceptada
    (P, CBC, True),      # el cliente cancela antes de que el proveedor acepte
    (CONF, CBC, False),  # el cliente cancela una reserva ya aceptada: no se devuelve
    (P, CONF, False),
    (CONF, DONE, False),
])
def test_reembolso_segun_quien_cancela_y_cuando(current, new, esperado):
    assert refunds_payment(current, new) is esperado
