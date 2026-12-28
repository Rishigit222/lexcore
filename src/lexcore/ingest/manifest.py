"""``corpus/MANIFEST.json``: one entry per corpus file.

Everything in an entry is derived from the corpus file except ``checked_at``, the date of the last
recorded drift check against the primary source (``lexcore fetch --record``). Rebuilding the
manifest keeps the ``checked_at`` already recorded for each path, so the build is deterministic
given the files on disk.

Schema ``lexcore-corpus-manifest/1``. Readers also accept the earlier name
``carveout-corpus-manifest/1`` (identical fields, without ``checked_at``).
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from pathlib import Path

from .core import read_corpus
from .markers import MARKER_KINDS

SCHEMA = "lexcore-corpus-manifest/1"
LEGACY_SCHEMAS = ("carveout-corpus-manifest/1",)
SCHEMAS = (SCHEMA, *LEGACY_SCHEMAS)


class ManifestError(ValueError):
    pass


def load_manifest(root: str | os.PathLike) -> dict:
    """Read ``<root>/MANIFEST.json``; accepts the current and the legacy schema name."""
    path = Path(root) / "MANIFEST.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") not in SCHEMAS:
        raise ManifestError(f"{path}: unknown manifest schema {data.get('schema')!r}")
    for d in data.get("docs", []):
        d.setdefault("checked_at", None)
    return data


ATTRIBUTION = {
    "indiacode": (
        "Source: India Code (user-saved, text withheld), Legislative Department, "
        "Government of India (https://indiacode.gov.in/)."
    ),
    "ecfr": "US Government work (eCFR, Office of the Federal Register / GPO); public domain.",
    "legislation-uk": (
        "Contains public sector information licensed under the Open Government Licence v3.0."
    ),
    "eurlex": (
        "© European Union, https://eur-lex.europa.eu/ "
        "(reuse under Commission Decision 2011/833/EU)."
    ),
    "fca-handbook": (
        "FCA Handbook © Financial Conduct Authority; "
        "text withheld (store_text=false) pending reuse terms."
    ),
    "uscode": "US Government work; public domain.",
    "justice-ca": (
        "Contains information licensed under the Open Government Licence – Canada "
        "(Department of Justice Canada, justicecanada/laws-lois-xml). Reproduced under the "
        "Reproduction of Federal Law Order (SI/97-5); not an official version."
    ),
    # The Register's prescribed wording; {date} is the latest download date of the pinned text.
    "legislation-au": (
        "Sourced from the Federal Register of Legislation at {date}. For the latest information "
        "on Australian Government law please go to https://www.legislation.gov.au. "
        "Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)."
    ),
    "hkel": (
        "Source: Department of Justice, Hong Kong e-Legislation (HKeL), via DATA.GOV.HK "
        "(https://data.gov.hk/). Intellectual property rights in the Data belong to the "
        "Government of the Hong Kong Special Administrative Region. Reproduced under the "
        "DATA.GOV.HK Terms and Conditions of Use; not a verified copy (Legislation Publication "
        "Ordinance, Cap. 614)."
    ),
    # PDL1.0 asks for the source and the licence; e-Gov's terms give "出典：..." examples.
    "egov": (
        "出典：e-Gov法令検索（https://laws.e-gov.go.jp/）、PDL1.0"
        "（https://www.digital.go.jp/resources/open_data/public_data_license_v1.0）。"
        "Source: e-Gov Law Search (Digital Agency), used on {date}, under the Public Data "
        "License 1.0. Japanese laws are not protected by copyright (Copyright Act, Art. 13). "
        "Not the Official Gazette text, which prevails."
    ),
}


def attribution(source: str, provs: list[dict]) -> str | None:
    """The attribution of a document; a ``{date}`` in the template becomes the latest
    ``retrieved_at`` date of its provisions, written in full ("4 December 2026")."""
    text = ATTRIBUTION.get(source)
    if text and "{date}" in text:
        got = max((p.get("retrieved_at") or "")[:10] for p in provs) if provs else ""
        if got:
            y, m, d = (int(x) for x in got.split("-"))
            months = [
                *("January", "February", "March", "April", "May", "June", "July"),
                *("August", "September", "October", "November", "December"),
            ]
            text = text.format(date=f"{d} {months[m - 1]} {y}")
    return text


def doc_entry(path: Path, root: Path, checked_at: str | None = None) -> dict:
    provs = read_corpus(path)
    kinds = Counter(p["kind"] for p in provs)
    markers = Counter(m["kind"] for p in provs for m in p.get("exception_markers", []))
    as_ofs = sorted({p["as_of"] for p in provs})
    digest = hashlib.sha256(
        "\n".join(f"{p['id']} {p['sha256']}" for p in provs).encode()
    ).hexdigest()
    source = provs[0]["source"] if provs else path.parent.name
    entry = {
        "path": path.relative_to(root).as_posix(),
        "source": source,
        "doc": provs[0]["doc"] if provs else path.stem,
        "as_of": as_ofs[-1] if as_ofs else None,
        "checked_at": checked_at,
        "licence": provs[0]["licence"] if provs else None,
        "store_text": all(p.get("store_text", True) for p in provs),
        "attribution": attribution(source, provs),
        # Language of the pinned text, and whether it has legal force (a translation does not;
        # it is pinned as its own document with ``translation_of`` naming the original).
        "lang": provs[0].get("lang", "en") if provs else "en",
        "authoritative": provs[0].get("authoritative", True) if provs else True,
        "provisions": len(provs),
        "provisions_by_kind": dict(sorted(kinds.items())),
        "provisions_with_markers": sum(1 for p in provs if p.get("exception_markers")),
        "markers": sum(markers.values()),
        "markers_by_kind": {k: markers.get(k, 0) for k in MARKER_KINDS},
        "content_digest": digest,
    }
    if provs and provs[0].get("translation_of"):
        entry["translation_of"] = provs[0]["translation_of"]
    if len(as_ofs) > 1:
        entry["as_of_values"] = as_ofs
    return entry


def corpus_digest(docs: list[dict]) -> str:
    """One sha256 for the whole corpus: over the lines ``"<path> <content_digest>"``, sorted by
    path and joined with a newline (SEMANTICS.md, "Manifest")."""
    lines = sorted(f"{d.get('path')} {d.get('content_digest')}" for d in docs)
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def build_manifest(root: str | os.PathLike) -> dict:
    root = Path(root)
    checked: dict[str, str | None] = {}
    if (root / "MANIFEST.json").is_file():
        try:
            checked = {d["path"]: d.get("checked_at") for d in load_manifest(root)["docs"]}
        except (ManifestError, json.JSONDecodeError, KeyError):
            checked = {}
    docs = [
        doc_entry(p, root, checked.get(p.relative_to(root).as_posix()))
        for p in sorted(root.glob("*/*.jsonl"))
    ]
    totals = Counter()
    for d in docs:
        totals.update(d["markers_by_kind"])
    return {
        "schema": SCHEMA,
        "corpus_digest": corpus_digest(docs),
        "docs": docs,
        "totals": {
            "docs": len(docs),
            "provisions": sum(d["provisions"] for d in docs),
            "markers": sum(d["markers"] for d in docs),
            "markers_by_kind": {k: totals.get(k, 0) for k in MARKER_KINDS},
        },
    }


def write_manifest(root: str | os.PathLike) -> Path:
    path = Path(root) / "MANIFEST.json"
    path.write_text(
        json.dumps(build_manifest(root), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path


if __name__ == "__main__":  # python -m lexcore.ingest.manifest [corpus-dir]
    import sys

    print(write_manifest(sys.argv[1] if len(sys.argv) > 1 else "corpus"))
