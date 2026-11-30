from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.abn import is_valid_abn, lookup_abn, normalise_abn


def test_valid_abn_checksum():
    assert is_valid_abn("51824753556")
    assert is_valid_abn("51 824 753 556")


def test_invalid_abn_checksum():
    assert not is_valid_abn("51824753557")  # last digit changed
    assert not is_valid_abn("123")
    assert not is_valid_abn("")
    assert not is_valid_abn("abcdefghijk")


def test_normalise_strips_separators():
    assert normalise_abn("51 824 753 556") == "51824753556"
    assert normalise_abn("51-824-753-556") == "51824753556"


def test_lookup_without_guid_uses_checksum():
    result = lookup_abn("51824753556")
    assert result.valid is True
    assert result.source == "checksum"

    bad = lookup_abn("51824753557")
    assert bad.valid is False
