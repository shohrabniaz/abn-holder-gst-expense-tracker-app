"""Application configuration loaded from the environment.

All values have safe local-development defaults so the app runs out of the
box. Nothing secret is committed; see ``.env.example`` for the full list.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="GST_", extra="ignore")

    # Secret used to sign session cookies. Override in production via GST_SECRET_KEY.
    secret_key: str = "dev-insecure-change-me"

    # SQLAlchemy database URL. Defaults to a local SQLite file.
    database_url: str = f"sqlite:///{ROOT / 'output' / 'app.db'}"

    # Where uploaded receipt images are stored.
    upload_dir: Path = ROOT / "output" / "uploads"

    # Maximum accepted receipt upload size in bytes (default 5 MB).
    max_upload_bytes: int = 5 * 1024 * 1024

    # Australian GST rate. Expenses are GST-inclusive, so the GST component is
    # price * rate / (1 + rate) == price / 11 at the standard 10% rate.
    gst_rate: float = 0.10

    # --- Australian Business Register (ABR) lookup adapter ---
    # The ABR web-services API requires a free registered GUID. When unset the
    # app falls back to offline ABN checksum validation only.
    abr_api_guid: str | None = None
    abr_api_url: str = "https://abr.business.gov.au/json/AbnDetails.aspx"
    abr_timeout_seconds: float = 5.0

    # --- Open-banking adapter ---
    # "sandbox" imports clearly-labelled synthetic transactions. A real provider
    # (e.g. Basiq/Frollo) would require credentials and is intentionally not
    # shipped; see README limitations.
    bank_provider: str = "sandbox"

    @property
    def gst_divisor(self) -> float:
        return (1.0 + self.gst_rate) / self.gst_rate


@lru_cache
def get_settings() -> Settings:
    return Settings()
