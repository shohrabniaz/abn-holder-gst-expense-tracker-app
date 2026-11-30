from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.models import Expense, ExpenseCategory
from src.reports import ReportError, bas_quarter_range, build_quarterly_report


def test_bas_quarter_ranges():
    assert bas_quarter_range(2026, 1) == (date(2026, 7, 1), date(2026, 9, 30))
    assert bas_quarter_range(2026, 2) == (date(2026, 10, 1), date(2026, 12, 31))
    assert bas_quarter_range(2026, 3) == (date(2027, 1, 1), date(2027, 3, 31))
    assert bas_quarter_range(2026, 4) == (date(2027, 4, 1), date(2027, 6, 30))


def test_bas_quarter_invalid():
    with pytest.raises(ReportError):
        bas_quarter_range(2026, 5)


def _expense(day, cents, category=ExpenseCategory.other, gst=True):
    return Expense(user_id=1, spent_on=day, description="x", amount_cents=cents,
                   category=category, gst_included=gst)


def test_report_filters_by_period_and_groups_categories():
    expenses = [
        _expense(date(2026, 7, 15), 11000, ExpenseCategory.travel),       # in Q1
        _expense(date(2026, 8, 1), 2200, ExpenseCategory.software),       # in Q1
        _expense(date(2026, 10, 2), 5000, ExpenseCategory.travel),        # Q2, excluded
    ]
    report = build_quarterly_report(expenses, 2026, 1)
    assert report.count == 2
    assert report.total_amount == Decimal("132.00")
    assert report.total_gst == Decimal("12.00")
    categories = {c.category: c for c in report.categories}
    assert categories["Travel"].amount == Decimal("110.00")
    assert categories["Software & Subscriptions"].amount == Decimal("22.00")
    # sorted descending by amount
    assert report.categories[0].category == "Travel"
