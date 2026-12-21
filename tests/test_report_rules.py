"""Pruebas de unidad de core.report_rules."""
from core.report_rules import group_payments, payment_conversion, rate


def test_rate_with_no_data_is_zero():
    assert rate(0, 0) == 0.0


def test_rate_rounds_to_one_decimal():
    assert rate(1, 3) == 33.3


def test_group_payments_buckets():
    raw = {"completed": 5, "refunded": 1, "initialized": 2, "pending": 1, "cancelled": 1, "failed": 1}
    assert group_payments(raw) == {"paid": 5, "refunded": 1, "unfinished": 3, "discarded": 2}


def test_conversion_counts_refunded_as_paid():
    assert payment_conversion({"completed": 3, "refunded": 1, "pending": 4}) == 50.0


def test_conversion_with_no_payments():
    assert payment_conversion({}) == 0.0
