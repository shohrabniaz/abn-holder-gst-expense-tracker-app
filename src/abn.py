"""Australian Business Number (ABN) validation and ABR lookup.

The ABN checksum is a public algorithm published by the ATO, so offline
validation is always available. An optional online lookup against the
Australian Business Register (ABR) is used when a registered GUID is
configured; otherwise the app degrades gracefully to checksum-only checks.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import httpx

from .config import get_settings

# Weighting factors defined by the ATO ABN checksum specification.
_WEIGHTS = (10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19)


def normalise_abn(raw: str) -> str:
    """Strip spaces and other separators from an ABN string."""
    return re.sub(r"[^0-9]", "", raw or "")


def is_valid_abn(raw: str) -> bool:
    """Return True if ``raw`` is a structurally valid 11-digit ABN.

    Uses the modulus-89 checksum from the ATO specification.
    """
    digits = normalise_abn(raw)
    if len(digits) != 11 or not digits.isdigit():
        return False
    numbers = [int(c) for c in digits]
    # Subtract 1 from the leading digit before weighting.
    numbers[0] -= 1
    total = sum(n * w for n, w in zip(numbers, _WEIGHTS, strict=False))
    return total % 89 == 0


@dataclass
class AbnLookupResult:
    abn: str
    valid: bool
    source: str  # "checksum" or "abr"
    entity_name: str | None = None
    status: str | None = None
    gst_registered: bool | None = None
    message: str | None = None


def lookup_abn(raw: str) -> AbnLookupResult:
    """Validate an ABN and, when configured, enrich it via the ABR API.

    Always performs offline checksum validation first. Network/ABR failures
    never raise; they return a checksum-only result with a message.
    """
    abn = normalise_abn(raw)
    if not is_valid_abn(abn):
        return AbnLookupResult(abn=abn, valid=False, source="checksum",
                               message="ABN failed checksum validation.")

    settings = get_settings()
    if not settings.abr_api_guid:
        return AbnLookupResult(abn=abn, valid=True, source="checksum",
                               message="ABR lookup not configured; checksum valid.")

    try:
        resp = httpx.get(
            settings.abr_api_url,
            params={"abn": abn, "guid": settings.abr_api_guid},
            timeout=settings.abr_timeout_seconds,
        )
        resp.raise_for_status()
        payload = _parse_abr_payload(resp.text)
    except (httpx.HTTPError, ValueError) as exc:  # pragma: no cover - network path
        return AbnLookupResult(abn=abn, valid=True, source="checksum",
                               message=f"ABR lookup unavailable ({exc}); checksum valid.")

    return AbnLookupResult(
        abn=abn,
        valid=True,
        source="abr",
        entity_name=payload.get("EntityName"),
        status=payload.get("AbnStatus"),
        gst_registered=bool(payload.get("Gst")),
    )


def _parse_abr_payload(text: str) -> dict:
    """Parse the ABR JSONP-style response (``callback({...})``)."""
    import json

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Unexpected ABR response format")
    return json.loads(text[start : end + 1])
