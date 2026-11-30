"""Open-banking adapter.

A real deployment would integrate a CDR-accredited aggregator such as Basiq or
Frollo to link a bank account and import transactions. That requires
credentials and accreditation and is intentionally **not** shipped here.

The default ``sandbox`` provider returns clearly-labelled *synthetic* sample
transactions so the import workflow can be demonstrated end to end. These are
fabricated examples, not real financial data.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .models import ExpenseCategory


@dataclass
class BankTransactionDTO:
    posted_on: date
    description: str
    amount_cents: int
    category: ExpenseCategory
    gst_included: bool


@dataclass
class LinkedAccount:
    provider: str
    account_name: str
    masked_number: str


class BankProvider:
    name = "base"

    def link_account(self) -> LinkedAccount:  # pragma: no cover - interface
        raise NotImplementedError

    def fetch_transactions(self, *, reference: date | None = None) -> list[BankTransactionDTO]:
        raise NotImplementedError


class SandboxBankProvider(BankProvider):
    """Returns deterministic, clearly-labelled synthetic transactions."""

    name = "sandbox"

    def link_account(self) -> LinkedAccount:
        return LinkedAccount(
            provider=self.name,
            account_name="SYNTHETIC Everyday Business (sample)",
            masked_number="xxxx-xxxx-0199",
        )

    def fetch_transactions(self, *, reference: date | None = None) -> list[BankTransactionDTO]:
        ref = reference or date.today()
        samples = [
            ("SYNTHETIC: Officeworks supplies", 4499, ExpenseCategory.office_supplies, True),
            ("SYNTHETIC: Telstra mobile plan", 6500, ExpenseCategory.utilities, True),
            ("SYNTHETIC: Fuel - United Petroleum", 8230, ExpenseCategory.vehicle, True),
            ("SYNTHETIC: Adobe Creative Cloud", 8899, ExpenseCategory.software, True),
            ("SYNTHETIC: Bank account keeping fee", 500, ExpenseCategory.other, False),
            ("SYNTHETIC: Accountant quarterly fee", 33000, ExpenseCategory.professional, True),
        ]
        out: list[BankTransactionDTO] = []
        for offset, (desc, cents, category, gst) in enumerate(samples):
            out.append(
                BankTransactionDTO(
                    posted_on=ref - timedelta(days=offset * 3),
                    description=desc,
                    amount_cents=cents,
                    category=category,
                    gst_included=gst,
                )
            )
        return out


def get_provider(name: str) -> BankProvider:
    providers = {"sandbox": SandboxBankProvider}
    provider_cls = providers.get(name.lower())
    if provider_cls is None:
        raise ValueError(
            f"Unknown bank provider '{name}'. Supported: {', '.join(sorted(providers))}."
        )
    return provider_cls()
