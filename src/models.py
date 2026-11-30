"""Database models for users, expenses and imported bank transactions.

Monetary values are stored as integer cents to avoid floating-point rounding
errors; use the :meth:`Expense.amount` helper to read a :class:`Decimal`.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlmodel import Field, SQLModel


class ExpenseCategory(str, Enum):
    office_supplies = "Office Supplies"
    travel = "Travel"
    vehicle = "Vehicle & Fuel"
    utilities = "Utilities"
    rent = "Rent & Premises"
    equipment = "Equipment"
    software = "Software & Subscriptions"
    professional = "Professional Services"
    marketing = "Marketing"
    meals = "Meals & Entertainment"
    other = "Other"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True)
    abn: str = Field(index=True)
    entity_name: str | None = None
    password_hash: str
    created_at: datetime = Field(default_factory=_utcnow)


class Expense(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="user.id")
    spent_on: date
    description: str
    amount_cents: int
    category: ExpenseCategory = Field(default=ExpenseCategory.other)
    gst_included: bool = True
    receipt_path: str | None = None
    source: str = "manual"  # "manual" or "bank-import"
    created_at: datetime = Field(default_factory=_utcnow)

    @property
    def amount(self) -> Decimal:
        return (Decimal(self.amount_cents) / Decimal(100)).quantize(Decimal("0.01"))


class BankAccount(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="user.id")
    provider: str
    account_name: str
    masked_number: str
    linked_at: datetime = Field(default_factory=_utcnow)
