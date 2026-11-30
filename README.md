# ABN Holder GST Expense Tracker App

A web application for Australian sole traders and small businesses that hold an
Australian Business Number (ABN). It lets you record business expenses, track
the GST component of each expense, import sample transactions from a bank
connection, and generate a printable quarterly BAS (Business Activity Statement)
summary. GST is calculated as **1/11th of GST-inclusive expenses** at the
standard 10% rate.

> **Scope & honesty note.** This is a working application built from a project
> brief, suitable as a portfolio piece and a solid starting point for a real
> product. It is **not** connected to the ATO and does **not** lodge anything on
> your behalf. The bank-import feature uses a **sandbox adapter that returns
> clearly-labelled synthetic transactions** — no real open-banking provider is
> wired up (that requires CDR accreditation and credentials). Any figures it
> produces from sample data are illustrative, not real-world measurements.

## What it does

Mapped to the original project brief:

| Brief deliverable | Status in this repo |
|---|---|
| User registration/login with ABN verification | ✅ Email + password auth; ABN validated with the ATO modulus-89 checksum, with an optional ABR API lookup |
| Manual expense entry (date, amount, category, GST Y/N, receipt photo) | ✅ Full form with validation and image/PDF receipt upload |
| Bank account linking / auto-import via open banking | ⚠️ Sandbox adapter imports clearly-labelled **synthetic** transactions; real Basiq/Frollo integration is a documented extension point |
| GST calculation (1/11th of GST-inclusive expenses) | ✅ `Decimal`-based engine, rounded to cents |
| Quarterly summary report, printable PDF formatted for BAS | ✅ On-screen report + downloadable PDF (BAS label 1B) |
| Dashboard showing spend by category | ✅ Totals and a per-category breakdown |

## Architecture

```
Browser ──HTML forms──▶ FastAPI (src/main.py) ──▶ SQLModel/SQLite (src/db.py, src/models.py)
   │                         │
   │                         ├── src/abn.py      ABN checksum + optional ABR lookup
   │                         ├── src/auth.py     PBKDF2 password hashing, sessions
   │                         ├── src/service.py  validation + expense/bank logic
   │                         ├── src/gst.py      GST maths (1/11th)
   │                         ├── src/reports.py  BAS quarter ranges + aggregation
   │                         ├── src/bank.py     open-banking adapter (sandbox)
   │                         └── src/pdf.py       reportlab BAS PDF
   └──JSON API (/api/*)──────┘
```

- **Framework:** FastAPI (ASGI), served by uvicorn.
- **Templating / UI:** Jinja2 server-rendered pages + a small static CSS file. A
  JSON API under `/api/*` mirrors the web actions for programmatic use and tests.
- **Persistence:** SQLModel (SQLAlchemy + Pydantic) over SQLite by default; set
  `GST_DATABASE_URL` to use PostgreSQL or another backend.
- **Money:** stored as integer cents and computed with `decimal.Decimal` to avoid
  floating-point rounding errors.
- **Auth:** email/password with PBKDF2-HMAC-SHA256 hashing (standard library) and
  signed session cookies (Starlette `SessionMiddleware`).
- **Config:** environment variables prefixed `GST_` (see `.env.example`).

### Repository layout

```
src/            FastAPI app, domain logic and the CLI
templates/      Jinja2 HTML templates
static/         CSS
tests/          pytest suite (unit + API integration)
data/           Sample seed data (legacy record-tracking demo)
evidence/       Labelled synthetic baseline (not real measurements)
01_Design/, 02_Evaluation/, Final_Submission/   Original design/portfolio docs
Dockerfile, .github/workflows/ci.yml, .env.example
```

> The original design pack (`Final_Submission/`, `01_Design/`, `02_Evaluation/`,
> `evidence/`) and the legacy record-tracking demo (`src/engine.py`,
> `python -m src.cli run`) are retained unchanged for provenance.

## Getting started

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1

pip install -r requirements.txt    # add -r requirements-dev.txt for tooling

cp .env.example .env               # then edit GST_SECRET_KEY

# create a demo account pre-filled with labelled synthetic data (optional)
python -m src.cli seed-demo        # -> demo@example.com / demopassword

# run the app
python -m src.cli serve            # http://127.0.0.1:8000
```

Open <http://127.0.0.1:8000>, register with a valid 11-digit ABN (the ATO test
ABN `51 824 753 556` works), add expenses, optionally import the sample bank
transactions, then visit **Reports** to generate and download a quarterly BAS
PDF.

### Useful commands

```bash
python -m src.cli serve [--host H] [--port P] [--reload]
python -m src.cli seed-demo        # demo user + synthetic expenses
python -m src.cli init-db          # create tables only
python -m src.cli version
```

## API

| Method & path | Purpose |
|---|---|
| `GET /api/health` | Liveness/version check |
| `GET /api/abn/validate?abn=` | Validate an ABN (checksum, and ABR when configured) |
| `POST /api/register` | Create account (`email`, `password`, `abn`) |
| `POST /api/login` / `POST /api/logout` | Session auth |
| `GET/POST /api/expenses` | List / create expenses |
| `POST /api/bank/import` | Import sandbox (synthetic) transactions |
| `GET /api/report?year=&quarter=` | Quarterly BAS summary (JSON) |
| `GET /report/pdf?year=&quarter=` | Download the BAS PDF |

Interactive OpenAPI docs are available at `/docs` when the server is running.

## Testing

```bash
pip install -r requirements-dev.txt
ruff check src tests      # lint
pytest                    # unit + API integration tests
```

The suite covers ABN validation, GST maths, BAS quarter logic and aggregation,
input validation, and the full register → add expense → report → PDF flow using
an isolated temporary database per test.

## Deployment

A `Dockerfile` is included. The container runs as a non-root user and stores its
SQLite database and uploads under `/app/output` (mount a volume to persist).

```bash
docker build -t gst-expense-tracker .
docker run --rm -p 8000:8000 \
  -e GST_SECRET_KEY="$(python -c 'import secrets;print(secrets.token_urlsafe(32))')" \
  -v "$PWD/output:/app/output" \
  gst-expense-tracker
```

For production, set a strong `GST_SECRET_KEY`, point `GST_DATABASE_URL` at a
managed database, serve behind HTTPS, and run multiple uvicorn workers (e.g.
`uvicorn src.main:app --workers 4`). CI (GitHub Actions) runs ruff and pytest on
Python 3.10 and 3.12 for every push and pull request.

## Limitations & honest caveats

- **No ATO integration.** Reports are for your own record-keeping; nothing is
  lodged. Always verify figures before preparing a real BAS.
- **Bank import is synthetic.** The default `sandbox` provider returns fabricated,
  clearly-labelled sample transactions. Integrating a CDR-accredited aggregator
  (Basiq, Frollo) requires accreditation, credentials and a consent flow, and is
  intentionally out of scope here.
- **ABR lookup is optional.** Without a configured `GST_ABR_API_GUID` the app
  validates ABNs offline via the checksum only; it does not confirm the ABN is
  active or that the entity name matches.
- **GST handling is simplified.** It assumes the standard 10% rate on
  GST-inclusive expenses and does not model GST-free/input-taxed items,
  apportionment, or capital-purchase rules. Not a substitute for professional
  tax advice.
- **Single-tenant simplicity.** SQLite by default and cookie sessions are fine
  for a demo or small deployment; scale the database and session store for
  heavier use.

## License

Released under the [MIT License](LICENSE). © 2026 Shohrab Hossen Niaz.

## Author

**Shohrab Hossen Niaz** — Senior DevOps & Cloud Engineer.
Website: [www.shohrabniaz.com](https://www.shohrabniaz.com)
