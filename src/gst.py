"""GST calculation helpers.

Australian GST is 10%. For a GST-inclusive amount the GST component is
``amount * rate / (1 + rate)`` which equals ``amount / 11`` at the standard
rate. All money is handled with :class:`~decimal.Decimal` and rounded to
cents using banker's-safe ``ROUND_HALF_UP``.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .config import get_settings

CENT = Decimal("0.01")


def _to_decimal(value) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def round_money(value) -> Decimal:
    return _to_decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def gst_component(amount, *, gst_included: bool, rate: float | None = None) -> Decimal:
    """Return the GST portion of an expense amount.

    If ``gst_included`` is False the expense carries no claimable GST and the
    result is 0.00.
    """
    if not gst_included:
        return Decimal("0.00")
    rate_d = _to_decimal(get_settings().gst_rate if rate is None else rate)
    amount_d = _to_decimal(amount)
    return round_money(amount_d * rate_d / (Decimal("1") + rate_d))


@dataclass
class GstSummary:
    total_amount: Decimal
    total_gst: Decimal
    gst_inclusive_amount: Decimal
    count: int

    def as_dict(self) -> dict:
        return {
            "total_amount": str(self.total_amount),
            "total_gst": str(self.total_gst),
            "gst_inclusive_amount": str(self.gst_inclusive_amount),
            "count": self.count,
        }


def summarise(expenses, *, rate: float | None = None) -> GstSummary:
    """Aggregate a list of expense-like objects into a :class:`GstSummary`.

    Each item must expose ``amount`` (number/Decimal) and ``gst_included``
    (bool) attributes or keys.
    """
    total = Decimal("0.00")
    total_gst = Decimal("0.00")
    inclusive = Decimal("0.00")
    count = 0
    for item in expenses:
        amount = _attr(item, "amount")
        included = bool(_attr(item, "gst_included"))
        amount_d = round_money(amount)
        total += amount_d
        if included:
            inclusive += amount_d
            total_gst += gst_component(amount_d, gst_included=True, rate=rate)
        count += 1
    return GstSummary(
        total_amount=round_money(total),
        total_gst=round_money(total_gst),
        gst_inclusive_amount=round_money(inclusive),
        count=count,
    )


def _attr(item, name):
    if isinstance(item, dict):
        return item[name]
    return getattr(item, name)
