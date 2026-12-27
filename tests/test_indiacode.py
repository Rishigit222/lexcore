"""Offline India Code domain migration and section selection tests."""

import json
from datetime import date
from urllib.parse import unquote

import pytest

from lexcore.ingest import ingest
from lexcore.ingest.http import FetchError, Response
from lexcore.ingest.sources.indiacode import _text

ACT = "3babfe62-c9c8-49b3-8247-052834d2dfa4"
SECTION = "00000000-0000-4000-8000-000000000012"
DOC = f"{ACT}/section/12"


def item(uid, collection, act_id="AC_CEN_1", **fields):
    fields.update(collection=collection, act_id=act_id)
    return {
        "uuid": uid,
        "name": "Example",
        "metadata": {"dc.identifier." + k: [{"value": v}] for k, v in fields.items()},
    }


def section(number="12", text="<p>One<br>two.</p><p>Three.</p>", **kwargs):
    return item(SECTION, "SECTION", section_number=number, section_page_note=text, **kwargs)


class Portal:
    def __init__(self, *sections, uid=ACT, total=None):
        self.uid = uid
        self.hits = [{"_embedded": {"indexableObject": s}} for s in sections]
        self.total = len(sections) if total is None else total

    def get(self, url, *, accept):
        assert accept == "application/json"
        api = "https://indiacode.gov.in/server/api"
        if url == f"{api}/core/items/{self.uid}":
            body = item(self.uid, "ACT")
        else:
            assert unquote(url) == (
                f'{api}/discover/search/objects?query=dc.identifier.act_id:"AC_CEN_1"'
                ' AND dc.identifier.section_number:"12"'
            )
            result = {"page": {"totalElements": self.total}, "_embedded": {"objects": self.hits}}
            body = {"_embedded": {"searchResult": result}}
        return Response(
            url, url, 200, accept, json.dumps(body).encode(), "2026-01-01T00:00:00Z", False
        )


@pytest.mark.parametrize(
    "handle,uid",
    [
        ("2036", ACT),
        ("2114", "f5bbbf6b-4247-400f-80fa-38c605132a8f"),
        ("22037", "c058fa9f-eaf0-4ca3-98f1-3443b087bca9"),
    ],
)
def test_domain_migration(handle, uid):
    portal = Portal(section("12A"), section("12AA"), section(), uid=uid)
    old = f"https://www.indiacode.nic.in/handle/123456789/{handle}/section/12"
    new = f"https://indiacode.gov.in/items/{uid}/section/12"
    records = ingest("indiacode", old, fetcher=portal)
    assert records == ingest("indiacode", new, fetcher=portal)
    (record,) = records
    assert record["doc"] == f"{uid}/section/12"
    assert records == ingest("indiacode", record["doc"], fetcher=portal)
    assert record["text"] == "One two. Three."
    assert record["source_url"] == f"https://indiacode.gov.in/items/{SECTION}"


@pytest.mark.parametrize(
    "portal",
    [
        Portal(),
        Portal(section("12A")),
        Portal(section(act_id="AC_CEN_2")),
        Portal(section(), section()),
        Portal(section(text="<br>")),
        Portal(section(), total=2),
    ],
)
def test_no_guessing(portal):
    with pytest.raises(FetchError):
        ingest("indiacode", DOC, fetcher=portal)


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
        ingest("indiacode", doc, fetcher=Portal())


def test_no_historical_snapshot():
    with pytest.raises(FetchError, match="current"):
        ingest("indiacode", DOC, as_of=date(2000, 1, 1), fetcher=Portal())


def test_mixed_content_preserves_block_boundaries_and_inline_words():
    assert _text("<div>Section 12<p>Every person</p></div>") == "Section 12 Every person"
    fragment = "<div>Section <b>12</b><p>Every per<em>son</em></p>must comply.</div>"
    assert _text(fragment) == "Section 12 Every person must comply."
