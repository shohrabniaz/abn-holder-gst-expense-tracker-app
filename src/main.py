"""FastAPI application: web UI and JSON API for the GST expense tracker."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session
from starlette.middleware.sessions import SessionMiddleware

from . import __version__, reports
from .abn import lookup_abn
from .auth import current_user, get_user_by_email, hash_password, verify_password
from .config import get_settings
from .db import get_session, init_db
from .models import ExpenseCategory, User
from .pdf import render_bas_pdf
from .service import (
    ValidationError,
    create_expense,
    import_bank_transactions,
    list_expenses,
    save_receipt,
)

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = Jinja2Templates(directory=str(ROOT / "templates"))


@asynccontextmanager
async def _lifespan(app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="ABN Holder GST Expense Tracker", version=__version__,
                  lifespan=_lifespan)
    app.add_middleware(SessionMiddleware, secret_key=settings.secret_key)

    static_dir = ROOT / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    _register_web_routes(app)
    _register_api_routes(app)
    return app


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _require_api_user(request: Request) -> User:
    user = current_user(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return user


def _expense_payload(e) -> dict:
    return {
        "id": e.id,
        "spent_on": e.spent_on.isoformat(),
        "description": e.description,
        "amount": str(e.amount),
        "category": e.category.value,
        "gst_included": e.gst_included,
        "source": e.source,
        "receipt_path": e.receipt_path,
    }


# --------------------------------------------------------------------------- #
# Web (HTML) routes
# --------------------------------------------------------------------------- #
def _register_web_routes(app: FastAPI) -> None:
    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        if current_user(request):
            return RedirectResponse("/dashboard", status_code=303)
        return RedirectResponse("/login", status_code=303)

    @app.get("/register", response_class=HTMLResponse)
    def register_form(request: Request):
        return TEMPLATES.TemplateResponse("register.html", {"request": request, "error": None})

    @app.post("/register")
    def register_submit(
        request: Request,
        email: str = Form(...),
        password: str = Form(...),
        abn: str = Form(...),
        session: Session = Depends(get_session),
    ):
        try:
            user = _create_user(session, email, password, abn)
        except ValidationError as exc:
            return TEMPLATES.TemplateResponse(
                "register.html", {"request": request, "error": str(exc)}, status_code=400
            )
        request.session["user_id"] = user.id
        return RedirectResponse("/dashboard", status_code=303)

    @app.get("/login", response_class=HTMLResponse)
    def login_form(request: Request):
        return TEMPLATES.TemplateResponse("login.html", {"request": request, "error": None})

    @app.post("/login")
    def login_submit(
        request: Request,
        email: str = Form(...),
        password: str = Form(...),
        session: Session = Depends(get_session),
    ):
        user = get_user_by_email(session, email.strip().lower())
        if user is None or not verify_password(password, user.password_hash):
            return TEMPLATES.TemplateResponse(
                "login.html",
                {"request": request, "error": "Invalid email or password."},
                status_code=401,
            )
        request.session["user_id"] = user.id
        return RedirectResponse("/dashboard", status_code=303)

    @app.post("/logout")
    def logout(request: Request):
        request.session.clear()
        return RedirectResponse("/login", status_code=303)

    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard(request: Request, session: Session = Depends(get_session)):
        user = current_user(request)
        if user is None:
            return RedirectResponse("/login", status_code=303)
        expenses = list_expenses(session, user.id)
        from . import gst

        summary = gst.summarise(expenses)
        breakdown = reports.category_breakdown(expenses)
        max_amount = max((c.amount for c in breakdown), default=0) or 1
        return TEMPLATES.TemplateResponse(
            "dashboard.html",
            {
                "request": request,
                "user": user,
                "expenses": expenses,
                "summary": summary,
                "breakdown": breakdown,
                "max_amount": float(max_amount),
                "categories": list(ExpenseCategory),
                "error": request.query_params.get("error"),
            },
        )

    @app.post("/expenses")
    async def add_expense(
        request: Request,
        spent_on: str = Form(...),
        description: str = Form(...),
        amount: str = Form(...),
        category: str = Form(...),
        gst_included: str = Form("off"),
        receipt: UploadFile | None = None,
        session: Session = Depends(get_session),
    ):
        user = current_user(request)
        if user is None:
            return RedirectResponse("/login", status_code=303)
        try:
            receipt_path = None
            if receipt is not None and receipt.filename:
                receipt_path = save_receipt(await receipt.read(), receipt.filename)
            create_expense(
                session,
                user_id=user.id,
                spent_on=spent_on,
                description=description,
                amount=amount,
                category=category,
                gst_included=gst_included in ("on", "true", "1", "yes"),
                receipt_path=receipt_path,
            )
        except ValidationError as exc:
            return RedirectResponse(f"/dashboard?error={exc}", status_code=303)
        return RedirectResponse("/dashboard", status_code=303)

    @app.post("/bank/import")
    def bank_import(request: Request, session: Session = Depends(get_session)):
        user = current_user(request)
        if user is None:
            return RedirectResponse("/login", status_code=303)
        import_bank_transactions(session, user.id)
        return RedirectResponse("/dashboard", status_code=303)

    @app.get("/report", response_class=HTMLResponse)
    def report_view(
        request: Request,
        year: int | None = None,
        quarter: int | None = None,
        session: Session = Depends(get_session),
    ):
        user = current_user(request)
        if user is None:
            return RedirectResponse("/login", status_code=303)
        report = None
        error = None
        if year is not None and quarter is not None:
            try:
                report = reports.build_quarterly_report(
                    list_expenses(session, user.id), year, quarter
                )
            except reports.ReportError as exc:
                error = str(exc)
        return TEMPLATES.TemplateResponse(
            "report.html",
            {"request": request, "user": user, "report": report, "error": error,
             "year": year, "quarter": quarter},
        )

    @app.get("/report/pdf")
    def report_pdf(
        request: Request,
        year: int,
        quarter: int,
        session: Session = Depends(get_session),
    ):
        user = current_user(request)
        if user is None:
            return RedirectResponse("/login", status_code=303)
        try:
            report = reports.build_quarterly_report(list_expenses(session, user.id), year, quarter)
        except reports.ReportError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        pdf_bytes = render_bas_pdf(report, user)
        filename = f"bas-summary-Q{quarter}-FY{year}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    @app.get("/receipts/{name}")
    def serve_receipt(request: Request, name: str, session: Session = Depends(get_session)):
        user = current_user(request)
        if user is None:
            return RedirectResponse("/login", status_code=303)
        settings = get_settings()
        candidate = (settings.upload_dir / Path(name).name)
        if not candidate.exists():
            raise HTTPException(status_code=404, detail="Receipt not found.")
        return Response(content=candidate.read_bytes(),
                        media_type="application/octet-stream")


# --------------------------------------------------------------------------- #
# JSON API routes
# --------------------------------------------------------------------------- #
def _register_api_routes(app: FastAPI) -> None:
    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": __version__}

    @app.get("/api/abn/validate")
    def api_validate_abn(abn: str):
        result = lookup_abn(abn)
        return {
            "abn": result.abn,
            "valid": result.valid,
            "source": result.source,
            "entity_name": result.entity_name,
            "gst_registered": result.gst_registered,
            "message": result.message,
        }

    @app.post("/api/register")
    def api_register(request: Request, payload: dict, session: Session = Depends(get_session)):
        try:
            user = _create_user(
                session, payload.get("email", ""), payload.get("password", ""),
                payload.get("abn", ""),
            )
        except ValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        request.session["user_id"] = user.id
        return {"id": user.id, "email": user.email, "abn": user.abn,
                "entity_name": user.entity_name}

    @app.post("/api/login")
    def api_login(request: Request, payload: dict, session: Session = Depends(get_session)):
        user = get_user_by_email(session, (payload.get("email") or "").strip().lower())
        if user is None or not verify_password(payload.get("password") or "", user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        request.session["user_id"] = user.id
        return {"id": user.id, "email": user.email}

    @app.post("/api/logout")
    def api_logout(request: Request):
        request.session.clear()
        return {"status": "logged_out"}

    @app.get("/api/me")
    def api_me(request: Request):
        user = _require_api_user(request)
        return {"id": user.id, "email": user.email, "abn": user.abn,
                "entity_name": user.entity_name}

    @app.get("/api/expenses")
    def api_list_expenses(request: Request, session: Session = Depends(get_session)):
        user = _require_api_user(request)
        return [_expense_payload(e) for e in list_expenses(session, user.id)]

    @app.post("/api/expenses")
    def api_create_expense(
        request: Request, payload: dict, session: Session = Depends(get_session)
    ):
        user = _require_api_user(request)
        try:
            expense = create_expense(
                session,
                user_id=user.id,
                spent_on=payload.get("spent_on"),
                description=payload.get("description", ""),
                amount=payload.get("amount"),
                category=payload.get("category", ExpenseCategory.other.value),
                gst_included=bool(payload.get("gst_included", True)),
            )
        except ValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return _expense_payload(expense)

    @app.post("/api/bank/import")
    def api_bank_import(request: Request, session: Session = Depends(get_session)):
        user = _require_api_user(request)
        count = import_bank_transactions(session, user.id)
        return {"imported": count}

    @app.get("/api/report")
    def api_report(
        request: Request, year: int, quarter: int, session: Session = Depends(get_session)
    ):
        user = _require_api_user(request)
        try:
            report = reports.build_quarterly_report(
                list_expenses(session, user.id), year, quarter
            )
        except reports.ReportError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return report.as_dict()


# --------------------------------------------------------------------------- #
# Shared user creation
# --------------------------------------------------------------------------- #
def _create_user(session: Session, email: str, password: str, abn: str) -> User:
    email = (email or "").strip().lower()
    if "@" not in email or len(email) < 5:
        raise ValidationError("A valid email address is required.")
    if len(password or "") < 8:
        raise ValidationError("Password must be at least 8 characters.")
    if get_user_by_email(session, email) is not None:
        raise ValidationError("An account with this email already exists.")

    result = lookup_abn(abn)
    if not result.valid:
        raise ValidationError("ABN failed validation. Enter a valid 11-digit ABN.")

    user = User(
        email=email,
        abn=result.abn,
        entity_name=result.entity_name,
        password_hash=hash_password(password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


app = create_app()
