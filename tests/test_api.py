from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.helpers import VALID_ABN, register_demo


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_abn_validation_endpoint(client):
    ok = client.get("/api/abn/validate", params={"abn": VALID_ABN}).json()
    assert ok["valid"] is True
    bad = client.get("/api/abn/validate", params={"abn": "51824753557"}).json()
    assert bad["valid"] is False


def test_register_requires_valid_abn(client):
    resp = client.post(
        "/api/register",
        json={"email": "x@example.com", "password": "supersecret", "abn": "123"},
    )
    assert resp.status_code == 400


def test_register_requires_strong_password(client):
    resp = client.post(
        "/api/register",
        json={"email": "x@example.com", "password": "short", "abn": VALID_ABN},
    )
    assert resp.status_code == 400


def test_full_expense_and_report_flow(client):
    register_demo(client)

    # Unauthenticated listing is rejected once we log out.
    create = client.post(
        "/api/expenses",
        json={
            "spent_on": "2026-07-10",
            "description": "Office chair",
            "amount": "110.00",
            "category": "Equipment",
            "gst_included": True,
        },
    )
    assert create.status_code == 200, create.text
    assert create.json()["amount"] == "110.00"

    # Invalid expense rejected.
    bad = client.post(
        "/api/expenses",
        json={"spent_on": "2026-07-10", "description": "", "amount": "-1",
              "category": "Equipment"},
    )
    assert bad.status_code == 400

    listed = client.get("/api/expenses").json()
    assert len(listed) == 1

    report = client.get("/api/report", params={"year": 2026, "quarter": 1}).json()
    assert report["total_gst"] == "10.00"
    assert report["count"] == 1

    # PDF download works.
    pdf = client.get("/report/pdf", params={"year": 2026, "quarter": 1})
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")


def test_bank_import(client):
    register_demo(client, email="bank@example.com")
    resp = client.post("/api/bank/import")
    assert resp.status_code == 200
    assert resp.json()["imported"] >= 1
    listed = client.get("/api/expenses").json()
    assert all("SYNTHETIC" in e["description"] for e in listed)


def test_auth_required(client):
    resp = client.get("/api/expenses")
    assert resp.status_code == 401
