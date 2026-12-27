"""India Code Act sections, one provision per section (including its inline notes).

Append /section/42 to an Act URL, or use <item UUID>/section/42 for repeat fetches.
The public DSpace API supplies current text only. The snapshot date is the retrieval
date, not an assertion about commencement. See register/in.yml for the statutory
reuse basis. This connector does not ingest regulator circulars or directions.
"""

from __future__ import annotations

import json
import re
from datetime import date
from urllib.parse import quote, urlsplit
from uuid import UUID

from ..core import DocMeta, Draft, finalize
from ..http import FetchError
from ..manifest import ATTRIBUTION
from ..normalize import normalize_ws

SITE = "https://indiacode.gov.in"
API = SITE + "/server/api"
# Old handles now redirect to the homepage. Their numbers are NOT item or section
# IDs. Match the three central Acts in register/in.yml to their new ACT records.
_LEGACY = {
    "2036": "3babfe62-c9c8-49b3-8247-052834d2dfa4",  # Prevention of Money-Laundering
    "22037": "c058fa9f-eaf0-4ca3-98f1-3443b087bca9",  # Digital Personal Data Protection
    "2114": "f5bbbf6b-4247-400f-80fa-38c605132a8f",  # Companies
}


def parse_doc(doc: str) -> tuple[str, str]:
    """Return the migrated Act UUID and section number without fetching an input URL."""
    act, sep, number = doc.partition("/section/")
    if not sep or not re.fullmatch(r"[0-9]+[A-Z]*", number):
        raise ValueError("expected an India Code Act URL or UUID followed by /section/<number>")
    url = urlsplit(act)
    if url.scheme:
        host = url.netloc.lower().removeprefix("www.")
        if url.scheme not in ("http", "https") or url.query or url.fragment:
            raise ValueError("expected a plain India Code Act link")
        path = url.path.rstrip("/")
        handle = re.fullmatch(r"/handle/123456789/([0-9]+)", path)
        if host == "indiacode.nic.in" and handle:
            legacy = handle[1]
            if legacy not in _LEGACY:
                raise ValueError("unmapped India Code handle; supply the new Act item URL")
            return _LEGACY[legacy], number
        if host != "indiacode.gov.in" or not path.startswith("/items/"):
            raise ValueError("expected an India Code Act item")
        act = path.removeprefix("/items/")
    return str(UUID(act)), number


def _field(item: dict, name: str) -> str:
    values = item["metadata"].get("dc.identifier." + name, [])
    if len(values) != 1 or not values[0].get("value"):
        raise LookupError(f"missing or ambiguous India Code field: {name}")
    return values[0]["value"]


def _text(fragment: str) -> str:
    from lxml import html

    root = html.fragment_fromstring(fragment, create_parent="div")
    for node in root.iter("br", "p", "div", "hr", "center", "tr", "td", "li"):
        # Separate both edges of a block without splitting words across inline tags.
        node.text = " " + (node.text or "")
        node.tail = " " + (node.tail or "")
    text = normalize_ws(root.text_content())
    if not text:
        raise LookupError("India Code section contains no text")
    return text


def ingest(doc: str, *, as_of: date | None = None, fetcher) -> tuple[list[dict], DocMeta]:
    """Resolve a central Act and fetch exactly one current section from India Code."""
    try:
        return _fetch(doc, as_of, fetcher)
    except (ValueError, LookupError, TypeError, AttributeError) as exc:
        raise FetchError(f"India Code: {exc}") from exc


def _fetch(doc, as_of, fetcher):
    if as_of is not None:
        raise ValueError("India Code only provides the current section")
    uid, number = parse_doc(doc)
    act = json.loads(fetcher.get(f"{API}/core/items/{uid}", accept="application/json").content)
    if act["uuid"] != uid or _field(act, "collection") != "ACT":
        raise LookupError(f"{uid}: expected an India Code Act")
    act_id = _field(act, "act_id")
    if not re.fullmatch(r"AC_CEN_[A-Za-z0-9_-]+", act_id):
        raise LookupError(f"{uid}: expected a central Act")

    # Search can return 12A and 12AA for 12. Never take the first hit on faith.
    query = f'dc.identifier.act_id:"{act_id}" AND dc.identifier.section_number:"{number}"'
    url = f"{API}/discover/search/objects?query={quote(query, safe='')}"
    response = fetcher.get(url, accept="application/json")
    result = json.loads(response.content)["_embedded"]["searchResult"]
    hits = result["_embedded"]["objects"]
    if result["page"]["totalElements"] != len(hits):
        raise LookupError(f"{doc}: incomplete India Code search results")
    matches = []
    for hit in hits:
        item = hit["_embedded"]["indexableObject"]
        if (
            _field(item, "collection") == "SECTION"
            and _field(item, "act_id") == act_id
            and _field(item, "section_number") == number
        ):
            matches.append(item)
    if len(matches) != 1:
        raise LookupError(f"{doc}: expected one exact section, found {len(matches)}")
    section = matches[0]
    canonical = f"{uid}/section/{number}"
    meta = DocMeta(
        source="indiacode",
        doc=canonical,
        as_of=response.retrieved_at[:10],
        retrieved_at=response.retrieved_at,
        licence="Copyright Act, 1957, s.52(1)(q) (India)",
        attribution=ATTRIBUTION["indiacode"],
        notes=[f"Act: {SITE}/items/{uid}"],
    )
    draft = Draft(
        id=f"indiacode:{canonical}",
        path=[number],
        kind="rule",
        heading=section["name"],
        text=_text(_field(section, "section_page_note")),
        source_url=f"{SITE}/items/{UUID(section['uuid'])}",
    )
    return finalize([draft], meta), meta
