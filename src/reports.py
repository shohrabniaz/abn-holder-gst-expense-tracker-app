"""Quarterly BAS reporting: date ranges, category breakdown and GST totals."""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from . import gst
from .models import Expense


class ReportError(ValueError):
    """Raised for invalid report parameters."""


# ATO quarterly BAS periods keyed by quarter number. The tuple is
# (start_month, start_month_offset_years, end_month, end_month_offset_years)
# relative to the financial-year start year.
_QUARTER_MONTHS = {
    1: (7, 0, 9, 0),    # Jul-Sep
    2: (10, 0, 12, 0),  # Oct-Dec
    3: (1, 1, 3, 1),    # Jan-Mar (next calendar year)
    4: (4, 1, 6, 1),    # Apr-Jun (next calendar year)
}


def bas_quarter_range(fy_start_year: int, quarter: int) -> tuple[date, date]:
    """Return the inclusive (start, end) dates for an ATO BAS quarter.

    ``fy_start_year`` is the calendar year the financial year begins, e.g.
    2026 for FY2026-27.
    """
    if quarter not in _QUARTER_MONTHS:
        raise ReportError("Quarter must be 1, 2, 3 or 4.")
    if fy_start_year < 2000 or fy_start_year > 2100:
        raise ReportError("Financial year start must be between 2000 and 2100.")
    start_month, start_off, end_month, end_off = _QUARTER_MONTHS[quarter]
    start = date(fy_start_year + start_off, start_month, 1)
    last_day = calendar.monthrange(fy_start_year + end_off, end_month)[1]
    end = date(fy_start_year + end_off, end_month, last_day)
    return start, end


def quarter_label(fy_start_year: int, quarter: int) -> str:
    start, end = bas_quarter_range(fy_start_year, quarter)
    return (
        f"Q{quarter} FY{fy_start_year}-{str(fy_start_year + 1)[-2:]} "
        f"({start.strftime('%d %b %Y')} – {end.strftime('%d %b %Y')})"
    )


@dataclass
class CategoryTotal:
    category: str
    amount: Decimal
    gst: Decimal
    count: int


@dataclass
class QuarterlyReport:
    fy_start_year: int
    quarter: int
    start: date
    end: date
    total_amount: Decimal
    total_gst: Decimal
    gst_inclusive_amount: Decimal
    count: int
    categories: list[CategoryTotal] = field(default_factory=list)

    @property
    def label(self) -> str:
        return quarter_label(self.fy_start_year, self.quarter)

    def as_dict(self) -> dict:
        return {
            "quarter": self.quarter,
            "fy_start_year": self.fy_start_year,
            "label": self.label,
            "period_start": self.start.isoformat(),
            "period_end": self.end.isoformat(),
            "total_amount": str(self.total_amount),
            "total_gst": str(self.total_gst),
            "gst_inclusive_amount": str(self.gst_inclusive_amount),
            "count": self.count,
            "categories": [
                {
                    "category": c.category,
                    "amount": str(c.amount),
                    "gst": str(c.gst),
                    "count": c.count,
                }
                for c in self.categories
            ],
        }


def build_quarterly_report(
    expenses: list[Expense], fy_start_year: int, quarter: int
) -> QuarterlyReport:
    start, end = bas_quarter_range(fy_start_year, quarter)
    in_period = [e for e in expenses if start <= e.spent_on <= end]
    summary = gst.summarise(in_period)

    buckets: dict[str, list[Expense]] = {}
    for e in in_period:
        buckets.setdefault(_category_name(e.category), []).append(e)

    categories: list[CategoryTotal] = []
    for name, items in buckets.items():
        sub = gst.summarise(items)
        categories.append(
            CategoryTotal(category=name, amount=sub.total_amount, gst=sub.total_gst,
                          count=sub.count)
        )
    categories.sort(key=lambda c: c.amount, reverse=True)

    return QuarterlyReport(
        fy_start_year=fy_start_year,
        quarter=quarter,
        start=start,
        end=end,
        total_amount=summary.total_amount,
        total_gst=summary.total_gst,
        gst_inclusive_amount=summary.gst_inclusive_amount,
        count=summary.count,
        categories=categories,
    )


def category_breakdown(expenses: list[Expense]) -> list[CategoryTotal]:
    """Category spend across all supplied expenses (used by the dashboard)."""
    buckets: dict[str, list[Expense]] = {}
    for e in expenses:
        buckets.setdefault(_category_name(e.category), []).append(e)
    out = []
    for name, items in buckets.items():
        sub = gst.summarise(items)
        out.append(CategoryTotal(category=name, amount=sub.total_amount,
                                 gst=sub.total_gst, count=sub.count))
    out.sort(key=lambda c: c.amount, reverse=True)
    return out


def _category_name(category) -> str:
    return getattr(category, "value", str(category))
