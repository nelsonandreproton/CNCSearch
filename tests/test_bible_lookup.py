"""Biblical reference expansion (cncsearch/bible/lookup.py)."""

from __future__ import annotations

import logging

import httpx
import pytest

from cncsearch.bible import lookup
from cncsearch.bible.lookup import expand_query

GN_TEXT = "Deus criou o homem à sua própria imagem. Sejam férteis, multipliquem-se."


def _response(status: int, payload: dict, url: str) -> httpx.Response:
    return httpx.Response(status, json=payload, request=httpx.Request("GET", url))


@pytest.fixture
def fake_api(monkeypatch):
    """Mimic bible-api.com: unknown translations return 404 (as 'almeida' does now)."""
    calls: list[tuple[str, dict]] = []

    def fake_get(url, params=None, timeout=None):
        calls.append((url, params or {}))
        if (params or {}).get("translation") != "bpm":
            return _response(404, {"error": "translation not found"}, url)
        return _response(200, {"text": GN_TEXT}, url)

    monkeypatch.setattr(lookup.httpx, "get", fake_get)
    return calls


def test_expand_query_genesis_comma_ref_appends_portuguese_verse_text(fake_api):
    result = expand_query("Gn 1,27-28")

    assert result == f"Gn 1,27-28\n{GN_TEXT}"
    url, params = fake_api[0]
    assert url.endswith("/GEN+1:27-28")
    assert params["translation"] == "bpm"


def test_expand_query_non_reference_returns_query_without_api_call(fake_api):
    assert expand_query("amor de Deus") == "amor de Deus"
    assert fake_api == []


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("Jo", "JHN"),
        ("jo.", "JHN"),
        ("João", "JHN"),
        ("Jb", "JOB"),
        ("Jó", "JOB"),
        ("Job", "JOB"),
        ("1 Jo", "1JN"),
    ],
)
def test_resolve_book_catholic_abbreviations_map_jo_to_john_and_jb_to_job(raw, code):
    assert lookup._resolve_book(raw.replace(" ", "")) == code


def test_expand_query_api_failure_logs_warning_and_returns_query(monkeypatch, caplog):
    def failing_get(url, params=None, timeout=None):
        return _response(404, {"error": "translation not found"}, url)

    monkeypatch.setattr(lookup.httpx, "get", failing_get)

    with caplog.at_level(logging.WARNING, logger=lookup.__name__):
        assert expand_query("Jo 3,16") == "Jo 3,16"

    assert any("Bible lookup failed" in r.message for r in caplog.records)
