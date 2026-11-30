from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture
def app_env(tmp_path, monkeypatch):
    """Point the app at an isolated SQLite file and upload dir per test."""
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("GST_DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("GST_SECRET_KEY", "test-secret")
    monkeypatch.setenv("GST_UPLOAD_DIR", str(tmp_path / "uploads"))

    from src import config, db

    config.get_settings.cache_clear()
    db.reset_engine()
    db.init_db()
    yield
    db.reset_engine()
    config.get_settings.cache_clear()


@pytest.fixture
def client(app_env):
    from fastapi.testclient import TestClient

    from src.main import create_app

    with TestClient(create_app()) as c:
        yield c
