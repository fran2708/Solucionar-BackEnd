"""Pruebas de unidad de core.report_rules."""
from datetime import date

from core.report_rules import group_payments, last_months, payment_conversion, rate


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


def test_last_months_fills_the_window_oldest_first():
    assert last_months(3, date(2026, 12, 21)) == ["2026-10", "2026-11", "2026-12"]


def test_last_months_crosses_the_year():
    assert last_months(4, date(2026, 2, 1)) == ["2025-11", "2025-12", "2026-01", "2026-02"]
