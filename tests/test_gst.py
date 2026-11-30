from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.gst import gst_component, summarise


def test_gst_component_one_eleventh():
    # $110.00 GST-inclusive -> $10.00 GST (1/11th).
    assert gst_component("110.00", gst_included=True) == Decimal("10.00")
    assert gst_component(Decimal("11.00"), gst_included=True) == Decimal("1.00")


def test_gst_component_rounds_to_cents():
    # $49.95 / 11 = 4.5409... -> 4.54
    assert gst_component("49.95", gst_included=True) == Decimal("4.54")


def test_gst_component_excluded_is_zero():
    assert gst_component("110.00", gst_included=False) == Decimal("0.00")


def test_summarise_totals():
    items = [
        {"amount": Decimal("110.00"), "gst_included": True},
        {"amount": Decimal("50.00"), "gst_included": False},
        {"amount": Decimal("22.00"), "gst_included": True},
    ]
    s = summarise(items)
    assert s.total_amount == Decimal("182.00")
    assert s.gst_inclusive_amount == Decimal("132.00")
    assert s.total_gst == Decimal("12.00")  # 10.00 + 2.00
    assert s.count == 3
