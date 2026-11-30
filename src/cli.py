"""Command-line interface for the GST expense tracker.

Commands
--------
serve       Run the FastAPI web app with uvicorn.
init-db     Create database tables.
seed-demo   Create a demo account with labelled synthetic expenses.
version     Print the package version.
run         Legacy automation demo (retained for backward compatibility).
"""
from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demopassword"
# Valid test ABN published by the ATO for examples.
DEMO_ABN = "51824753556"


def _seed_demo() -> dict:
    from sqlmodel import Session

    from .auth import get_user_by_email, hash_password
    from .bank import SandboxBankProvider
    from .db import get_engine, init_db
    from .models import ExpenseCategory, User
    from .service import create_expense

    init_db()
    with Session(get_engine()) as session:
        user = get_user_by_email(session, DEMO_EMAIL)
        if user is None:
            user = User(
                email=DEMO_EMAIL,
                abn=DEMO_ABN,
                entity_name="SYNTHETIC Demo Trader (sample)",
                password_hash=hash_password(DEMO_PASSWORD),
            )
            session.add(user)
            session.commit()
            session.refresh(user)

        today = date.today()
        samples = [
            ("SYNTHETIC: Laptop stand", "44.95", ExpenseCategory.equipment, True, 10),
            ("SYNTHETIC: Co-working desk", "350.00", ExpenseCategory.rent, True, 25),
            ("SYNTHETIC: Domain renewal", "22.00", ExpenseCategory.software, True, 40),
            ("SYNTHETIC: Client lunch", "68.50", ExpenseCategory.meals, True, 55),
            ("SYNTHETIC: Bank fee", "5.00", ExpenseCategory.other, False, 70),
        ]
        for desc, amount, cat, gst, days_ago in samples:
            create_expense(
                session,
                user_id=user.id,
                spent_on=today - timedelta(days=days_ago),
                description=desc,
                amount=amount,
                category=cat,
                gst_included=gst,
            )
        # Also pull in the synthetic bank transactions.
        provider = SandboxBankProvider()
        for txn in provider.fetch_transactions():
            create_expense(
                session,
                user_id=user.id,
                spent_on=txn.posted_on,
                description=txn.description,
                amount=str(txn.amount_cents / 100),
                category=txn.category,
                gst_included=txn.gst_included,
                source="bank-import",
            )
    return {"email": DEMO_EMAIL, "password": DEMO_PASSWORD, "abn": DEMO_ABN}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GST Expense Tracker CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    serve_p = sub.add_parser("serve", help="Run the web app with uvicorn")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8000)
    serve_p.add_argument("--reload", action="store_true")

    sub.add_parser("init-db", help="Create database tables")
    sub.add_parser("seed-demo", help="Create a demo account with synthetic data")
    sub.add_parser("version", help="Show package version")

    run_p = sub.add_parser("run", help="Legacy automation demo (record-tracking engine)")
    run_p.add_argument("--data", type=Path, default=ROOT / "data")
    run_p.add_argument("--out", type=Path, default=ROOT / "output")

    args = parser.parse_args(argv)

    if args.cmd == "version":
        from . import PROJECT_SLUG, __version__

        print(PROJECT_SLUG, __version__)
        return 0

    if args.cmd == "init-db":
        from .db import init_db

        init_db()
        print("Database initialised.")
        return 0

    if args.cmd == "seed-demo":
        creds = _seed_demo()
        print(json.dumps({"demo_account": creds}, indent=2))
        return 0

    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("src.main:app", host=args.host, port=args.port, reload=args.reload)
        return 0

    if args.cmd == "run":
        from .engine import run

        summary = run(args.data, args.out)
        print(json.dumps(summary, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
