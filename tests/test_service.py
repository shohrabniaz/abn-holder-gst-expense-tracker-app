from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.service import (
    ValidationError,
    parse_amount,
    parse_category,
    parse_spent_on,
    save_receipt,
)


def test_parse_amount_rejects_bad_values():
    with pytest.raises(ValidationError):
        parse_amount("-5")
    with pytest.raises(ValidationError):
        parse_amount("0")
    with pytest.raises(ValidationError):
        parse_amount("abc")
    with pytest.raises(ValidationError):
        parse_amount("9999999999")
    assert str(parse_amount("49.956")) == "49.96"


def test_parse_spent_on_rejects_future_and_bad_format():
    with pytest.raises(ValidationError):
        parse_spent_on((date.today() + timedelta(days=1)).isoformat())
    with pytest.raises(ValidationError):
        parse_spent_on("not-a-date")
    assert parse_spent_on("2026-07-01") == date(2026, 7, 1)


def test_parse_category():
    assert parse_category("Travel").value == "Travel"
    with pytest.raises(ValidationError):
        parse_category("Nope")


def test_save_receipt_validates(app_env, monkeypatch):
    # valid small png
    path = save_receipt(b"\x89PNG\r\n", "receipt.png")
    assert path.endswith(".png")

    with pytest.raises(ValidationError):
        save_receipt(b"x", "receipt.exe")
    with pytest.raises(ValidationError):
        save_receipt(b"x" * (6 * 1024 * 1024), "big.png")
