"""Read one user-saved India Code section without contacting the portal.

Set LEXCORE_INDIACODE_DIR to a private directory outside the repository.
For <Act UUID>/section/12 save <Act UUID>/12.json there as UTF-8, for example:
{"act_uuid": "3babfe62-c9c8-49b3-8247-052834d2dfa4", "section_number": "12",
 "html": "<p>Example only.</p>"}

The file modification time records provenance, not legal commencement.
Only a fingerprint and metadata are retained. URLs identify Acts, never downloads.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from ..core import DocMeta, Draft, finalize
from ..http import FetchError
from ..manifest import ATTRIBUTION
from ..normalize import normalize_ws

SITE = "https://indiacode.gov.in"
EXPORT_ENV = "LEXCORE_INDIACODE_DIR"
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
    """Read one local export. The shared fetcher is deliberately unused."""
    if as_of is not None:
        raise FetchError("India Code: historical snapshots are unsupported")
    try:
        uid, number = parse_doc(doc)
    except ValueError as exc:
        raise FetchError(f"India Code: {exc}") from exc

    directory = os.environ.get(EXPORT_ENV)
    relative = Path(uid) / f"{number}.json"
    if not directory:
        raise FetchError(
            f"India Code section {number}: set {EXPORT_ENV}; "
            f"expected ${EXPORT_ENV}/{relative.as_posix()}"
        )
    path = Path(directory).expanduser() / relative
    try:
        with path.open(encoding="utf-8") as file:
            section = json.load(file)
            modified = datetime.fromtimestamp(os.fstat(file.fileno()).st_mtime, timezone.utc)
        if not isinstance(section, dict) or section.get("act_uuid") != uid:
            raise ValueError("expected the requested Act UUID")
        if section.get("section_number") != number:
            raise ValueError("expected an exact section number")
        fragment = section.get("html")
        if not isinstance(fragment, str) or not fragment.strip():
            raise ValueError("expected non-empty section HTML")
        text = _text(fragment)
    except (OSError, ValueError, LookupError) as exc:
        raise FetchError(f"India Code section {number} at {path}: {exc}") from exc

    canonical = f"{uid}/section/{number}"
    act_url = f"{SITE}/items/{uid}"
    meta = DocMeta(
        source="indiacode",
        doc=canonical,
        as_of=modified.date().isoformat(),
        retrieved_at=modified.strftime("%Y-%m-%dT%H:%M:%SZ"),
        licence="India Code (user-saved; text withheld)",
        store_text=False,
        attribution=ATTRIBUTION["indiacode"],
        notes=[f"User-saved section {number}; date from file modification time"],
    )
    draft = Draft(
        id=f"indiacode:{canonical}",
        path=[number],
        kind="rule",
        heading=f"Section {number}",
        text=text,
        source_url=act_url,
    )
    return finalize([draft], meta), meta
