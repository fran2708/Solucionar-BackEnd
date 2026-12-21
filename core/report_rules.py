"""Pure helpers for the report indicators (no database access)."""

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
