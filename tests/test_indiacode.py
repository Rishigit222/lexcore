"""Offline India Code domain migration and section selection tests."""

import hashlib
import json
import os
import socket
from datetime import date

import pytest

from lexcore.ingest import ingest
from lexcore.ingest.http import Fetcher, FetchError
from lexcore.ingest.sources.indiacode import _text

ACT = "3babfe62-c9c8-49b3-8247-052834d2dfa4"
DOC = f"{ACT}/section/12"


@pytest.fixture
def export(tmp_path, monkeypatch):
    monkeypatch.setenv("LEXCORE_INDIACODE_DIR", str(tmp_path))

    def save(uid=ACT, number="12", **changes):
        path = tmp_path / uid / f"{number}.json"
        path.parent.mkdir(exist_ok=True)
        data = dict(act_uuid=uid, section_number=number, html="<p>One<br>two.</p><p>Three.</p>")
        path.write_text(json.dumps({**data, **changes}), encoding="utf-8")
        os.utime(path, (1704067200, 1704067200))
        return path

    return save


@pytest.mark.parametrize(
    "handle,uid",
    [
        ("2036", ACT),
        ("2114", "f5bbbf6b-4247-400f-80fa-38c605132a8f"),
        ("22037", "c058fa9f-eaf0-4ca3-98f1-3443b087bca9"),
    ],
)
def test_domain_migration(handle, uid, export):
    export(uid)
    old = f"https://www.indiacode.nic.in/handle/123456789/{handle}/section/12"
    new = f"https://indiacode.gov.in/items/{uid}/section/12"
    records = ingest("indiacode", old)
    assert records == ingest("indiacode", new)
    (record,) = records
    assert record["doc"] == f"{uid}/section/12"
    assert records == ingest("indiacode", record["doc"])
    assert record["source_url"] == f"https://indiacode.gov.in/items/{uid}"
    assert record["sha256"] == hashlib.sha256(b"One two. Three.").hexdigest()
    assert record["text"] == "" and record["store_text"] is False
    assert record["retrieved_at"] == "2024-01-01T00:00:00Z"
    assert record["as_of"] == "2024-01-01"
    assert "user-saved" in record["licence"]


def test_never_uses_network(export, monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("unexpected network access")

    monkeypatch.setattr(Fetcher, "get", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    export()
    assert ingest("indiacode", DOC)[0]["doc"] == DOC


def test_missing_directory(monkeypatch):
    monkeypatch.delenv("LEXCORE_INDIACODE_DIR", raising=False)
    with pytest.raises(FetchError, match=f"section 12.*LEXCORE_INDIACODE_DIR/{ACT}/12.json"):
        ingest("indiacode", DOC)


def test_nearby_files_are_not_substitutes(export, tmp_path):
    for number in ("12A", "12AA"):
        export(number=number)
        assert ingest("indiacode", f"{ACT}/section/{number}")[0]["path"] == [number]
    with pytest.raises(FetchError, match="section 12") as error:
        ingest("indiacode", DOC)
    assert str(tmp_path / ACT / "12.json") in str(error.value)


@pytest.mark.parametrize(
    "changes",
    [
        {"act_uuid": "f5bbbf6b-4247-400f-80fa-38c605132a8f"},
        {"section_number": "12A"},
        {"section_number": "12AA"},
        {"section_number": 12},
        {"html": "<br>"},
        {"html": None},
        {"html": ""},
    ],
)
def test_no_guessing(export, changes):
    path = export(**changes)
    with pytest.raises(FetchError, match="section 12") as error:
        ingest("indiacode", DOC)
    assert str(path) in str(error.value)


def test_invalid_json(export):
    export().write_text("{", encoding="utf-8")
    with pytest.raises(FetchError, match="section 12"):
        ingest("indiacode", DOC)


@pytest.mark.parametrize(
    "doc",
    [
        "https://indiacode.nic.in/handle/123456789/999/section/12",
        f"https://indiacode.gov.in.example.org/items/{DOC}",
        "https://indiacode.gov.in/",
        DOC + "?extra",
        ACT,
    ],
)
def test_invalid_links(doc):
    with pytest.raises(FetchError):
        ingest("indiacode", doc)


def test_no_historical_snapshot():
    with pytest.raises(FetchError, match="historical"):
        ingest("indiacode", DOC, as_of=date(2000, 1, 1))


def test_mixed_content_preserves_block_boundaries_and_inline_words():
    assert _text("<div>Section 12<p>Every person</p></div>") == "Section 12 Every person"
    fragment = "<div>Section <b>12</b><p>Every per<em>son</em></p>must comply.</div>"
    assert _text(fragment) == "Section 12 Every person must comply."
