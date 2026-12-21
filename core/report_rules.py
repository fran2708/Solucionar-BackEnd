"""Pure helpers for the report indicators (no database access)."""
from datetime import date

# Payment statuses grouped for the conversion indicator.
PAID = ("completed", "refunded")        # the client did pay (a refund came after paying)
UNFINISHED = ("initialized", "pending")  # left half way, no expiry
DISCARDED = ("cancelled", "failed")


def rate(part: int, total: int) -> float:
    """Percentage with one decimal; 0.0 when there is nothing to divide by."""
    return round(100 * part / total, 1) if total else 0.0


def group_payments(by_status: dict[str, int]) -> dict[str, int]:
    """Collapse the raw payment statuses into the four buckets the report shows."""
    def total(names):
        return sum(by_status.get(n, 0) for n in names)
    return {
        "paid": by_status.get("completed", 0),
        "refunded": by_status.get("refunded", 0),
        "unfinished": total(UNFINISHED),
        "discarded": total(DISCARDED),
    }


def payment_conversion(by_status: dict[str, int]) -> float:
    """Share of started payments that were paid (completed or later refunded)."""
    return rate(sum(by_status.get(n, 0) for n in PAID), sum(by_status.values()))


def last_months(n: int, today: date | None = None) -> list[str]:
    """The n calendar months ending at `today`'s month, oldest first, as 'YYYY-MM'."""
    today = today or date.today()
    index = today.year * 12 + today.month - 1
    return [f"{(i) // 12:04d}-{(i) % 12 + 1:02d}" for i in range(index - n + 1, index + 1)]
