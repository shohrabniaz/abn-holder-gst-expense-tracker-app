"""Business logic for expenses, receipts and bank imports with validation."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlmodel import Session, select

from .bank import get_provider
from .config import get_settings
from .models import BankAccount, Expense, ExpenseCategory


class ValidationError(ValueError):
    """Raised when user-supplied expense data is invalid."""


MAX_AMOUNT = Decimal("1000000.00")


def parse_amount(raw) -> Decimal:
    try:
        value = Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError) as exc:
        raise ValidationError("Amount must be a number, e.g. 49.95.") from exc
    if value <= 0:
        raise ValidationError("Amount must be greater than zero.")
    if value > MAX_AMOUNT:
        raise ValidationError("Amount is unreasonably large.")
    return value.quantize(Decimal("0.01"))


def parse_spent_on(raw) -> date:
    if isinstance(raw, date):
        value = raw
    else:
        try:
            value = datetime.strptime(str(raw).strip(), "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValidationError("Date must be in YYYY-MM-DD format.") from exc
    if value > date.today():
        raise ValidationError("Expense date cannot be in the future.")
    if value.year < 2000:
        raise ValidationError("Expense date is too far in the past.")
    return value


def parse_category(raw) -> ExpenseCategory:
    if isinstance(raw, ExpenseCategory):
        return raw
    for cat in ExpenseCategory:
        if cat.value == raw or cat.name == raw:
            return cat
    raise ValidationError("Unknown expense category.")


def create_expense(
    session: Session,
    *,
    user_id: int,
    spent_on,
    description: str,
    amount,
    category,
    gst_included: bool,
    receipt_path: str | None = None,
    source: str = "manual",
) -> Expense:
    description = (description or "").strip()
    if not description:
        raise ValidationError("Description is required.")
    if len(description) > 300:
        raise ValidationError("Description must be 300 characters or fewer.")

    amount_dec = parse_amount(amount)
    expense = Expense(
        user_id=user_id,
        spent_on=parse_spent_on(spent_on),
        description=description,
        amount_cents=int((amount_dec * 100).to_integral_value()),
        category=parse_category(category),
        gst_included=bool(gst_included),
        receipt_path=receipt_path,
        source=source,
    )
    session.add(expense)
    session.commit()
    session.refresh(expense)
    return expense


def list_expenses(session: Session, user_id: int) -> list[Expense]:
    stmt = select(Expense).where(Expense.user_id == user_id).order_by(Expense.spent_on.desc())
    return list(session.exec(stmt).all())


def save_receipt(content: bytes, filename: str) -> str:
    """Persist a receipt upload to disk and return its stored path.

    Validates size and extension; raises :class:`ValidationError` otherwise.
    """
    settings = get_settings()
    if len(content) > settings.max_upload_bytes:
        raise ValidationError("Receipt file is too large (max 5 MB).")
    suffix = Path(filename or "").suffix.lower()
    allowed = {".jpg", ".jpeg", ".png", ".pdf", ".webp", ".gif"}
    if suffix not in allowed:
        raise ValidationError(f"Receipt must be one of: {', '.join(sorted(allowed))}.")
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    import uuid

    stored = settings.upload_dir / f"{uuid.uuid4().hex}{suffix}"
    stored.write_bytes(content)
    return str(stored.relative_to(settings.upload_dir.parent))


def import_bank_transactions(
    session: Session, user_id: int, provider_name: str | None = None
) -> int:
    """Link a sandbox account and import its (synthetic) transactions.

    Returns the number of expenses created.
    """
    settings = get_settings()
    provider = get_provider(provider_name or settings.bank_provider)
    linked = provider.link_account()
    account = BankAccount(
        user_id=user_id,
        provider=linked.provider,
        account_name=linked.account_name,
        masked_number=linked.masked_number,
    )
    session.add(account)

    created = 0
    for txn in provider.fetch_transactions():
        expense = Expense(
            user_id=user_id,
            spent_on=txn.posted_on,
            description=txn.description,
            amount_cents=txn.amount_cents,
            category=txn.category,
            gst_included=txn.gst_included,
            source="bank-import",
        )
        session.add(expense)
        created += 1
    session.commit()
    return created
