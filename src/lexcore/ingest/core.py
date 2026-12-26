"""Connector registry, provision finalisation and corpus file I/O."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from ..corpus import parse_line
from ..hashing import child_ids, derived_hashes
from .markers import RefHit, detect_markers
from .normalize import normalize_ws, sha256_text, slugify

# SEMANTICS.md field order; written in this order so files diff cleanly.
FIELD_ORDER = (
    "id",
    "source",
    "doc",
    "path",
    "kind",
    "heading",
    "text",
    "sha256",
    "source_url",
    "as_of",
    "retrieved_at",
    "licence",
    "store_text",
    "exception_markers",
    "refs",
)
# Optional per-provision flags, written right after FIELD_ORDER and only when true: ``container``
# marks a row with no text of its own whose sha256 is derived from its children (SEMANTICS.md,
# "Container provisions").
ROW_FLAGS = ("container",)
# Optional per-document fields (SEMANTICS.md), written after FIELD_ORDER when a connector sets
# them: the language of the text, whether it has legal force, and the document it translates.
DOC_FIELDS = ("lang", "authoritative", "translation_of")
PROVISION_KINDS = ("rule", "guidance", "evidential", "definition", "recital", "other")
SOURCE_DIRS = {
    "ecfr": "ecfr",
    "legislation-uk": "legislation-uk",
    "eurlex": "eurlex",
    "fca-handbook": "fca-handbook",
    "uscode": "uscode",
    "justice-ca": "justice-ca",
    "legislation-au": "legislation-au",
    "hkel": "hkel",
    "egov": "egov",
    "indiacode": "indiacode",
}


@dataclass
class Draft:
    """A segmented provision before hashing and marker detection."""

    id: str
    path: list[str]
    kind: str
    heading: str
    text: str
    source_url: str
    headings: list[str] = field(default_factory=list)  # own + ancestor headings, nearest first
    as_of: str | None = None  # per-provision override (e.g. recitals from the original OJ)


@dataclass
class DocMeta:
    source: str
    doc: str
    as_of: str
    retrieved_at: str
    licence: str
    store_text: bool = True
    slug: str | None = None
    attribution: str | None = None
    notes: list[str] = field(default_factory=list)


class Resolver:
    """Finds cross-references in a provision's text and resolves them to provision ids.

    Connectors subclass this; the base finds nothing. ``known`` holds every id in the doc so a
    resolver can verify or expand ranges ("paragraphs (a)(1) through (3)")."""

    def __init__(self, known: Iterable[str] = ()) -> None:
        self.known = set(known)

    def find(self, text: str, draft: Draft) -> list[RefHit]:  # pragma: no cover - interface
        return []


def finalize(drafts: list[Draft], meta: DocMeta, resolver: Resolver | None = None) -> list[dict]:
    """Hash, detect markers and refs, and emit SEMANTICS.md dicts in document order."""
    resolver = resolver or Resolver()
    resolver.known = {d.id for d in drafts} | resolver.known
    seen: set[str] = set()
    out: list[dict] = []
    context: dict[str, dict] = {}
    for d in drafts:
        if d.id in seen:
            raise ValueError(f"duplicate provision id {d.id!r} in {meta.doc}")
        seen.add(d.id)
        text = normalize_ws(d.text)
        hits = [h for h in resolver.find(text, d) if h.ids]
        refs: list[str] = []
        for h in hits:
            for rid in h.ids:
                if rid not in refs and rid != d.id:
                    refs.append(rid)
        context[d.id] = {"headings": list(d.headings), "hits": hits}
        prov = {
            "id": d.id,
            "source": meta.source,
            "doc": meta.doc,
            "path": list(d.path),
            "kind": d.kind,
            "heading": normalize_ws(d.heading),
            "text": text,
            "sha256": sha256_text(text),
            "source_url": d.source_url,
            "as_of": d.as_of or meta.as_of,
            "retrieved_at": meta.retrieved_at,
            "licence": meta.licence,
            "store_text": meta.store_text,
            "exception_markers": [],
            "refs": refs,
        }
        out.append(prov)
    # A row with no text of its own but with child rows is a container: its text is in its
    # children, and its hash is derived from theirs (set by ``annotate``), never sha256("").
    kids = child_ids((p["id"], p["path"]) for p in out)
    for prov in out:
        if not prov["text"] and kids[prov["id"]]:
            prov["container"] = True
    annotate(out, context)
    sink = _CONTEXT_SINK.get()
    if sink is not None:
        sink.update({p["id"]: (p["sha256"], context[p["id"]]) for p in out})
    if not meta.store_text:
        for prov in out:
            redact(prov)
    return out


def annotate(provisions: list[dict], context: dict[str, dict]) -> list[dict]:
    """(Re)compute ``exception_markers`` of one document's provisions in place.

    ``context[id]`` holds ``headings`` (own + ancestor headings, nearest first) and ``hits``
    (``RefHit`` list) as found at segmentation time. Used by :func:`finalize` and, with a saved
    context, to re-run the detector over a committed corpus file in memory (see ``migrate``)."""
    headings = {
        p["id"]: (context.get(p["id"], {}).get("headings") or [p.get("heading", "")])
        for p in provisions
    }
    by_path = {tuple(p["path"]): p["id"] for p in provisions}
    for p in provisions:
        c = context.get(p["id"], {})
        path = tuple(p["path"])
        parent = next(
            (by_path[path[:i]] for i in range(len(path) - 1, 0, -1) if path[:i] in by_path), None
        )
        p["exception_markers"] = detect_markers(
            p["text"],
            provision_id=p["id"],
            kind=p["kind"],
            headings=headings[p["id"]],
            ref_hits=c.get("hits", []),
            inherited_headings=headings[parent] if parent else [],
        )
    propagate_exclusions(provisions)
    mark_containers(provisions)
    return provisions


def mark_containers(provisions: list[dict]) -> list[dict]:
    """Give every row flagged ``container`` its derived hash and whole-container markers, in place.

    A container has no text, so a marker on it (an ``exemption`` from its heading) covers the
    container as a whole, that is all of its children: its ``span`` is ``null`` and its ``text``
    empty, rather than a zero-width span over no text. Marker ids do not change."""
    for p in provisions:
        if p.get("container"):
            for mk in p["exception_markers"]:
                mk["span"] = None
                mk["text"] = ""
    derived = derived_hashes(provisions)
    for p in provisions:
        if p["id"] in derived:
            p["sha256"] = derived[p["id"]]
    return provisions


_CONTEXT_SINK: ContextVar[dict | None] = ContextVar("lexcore_ingest_context_sink", default=None)


@contextmanager
def capture_context():
    """Collect each finalized provision's detector context: ``{id: (sha256, {headings, hits})}``."""
    sink: dict = {}
    token = _CONTEXT_SINK.set(sink)
    try:
        yield sink
    finally:
        _CONTEXT_SINK.reset(token)


def propagate_exclusions(provisions: list[dict]) -> None:
    """Items listed under an excluding lead-in ("... does not include:", "This Title shall not apply
    where any of the following applies:") are the content of that exclusion, so each descendant
    gets an ``exemption`` marker too (unless it already has one)."""
    from .markers import EXCLUSION_LEAD_IN, assign_marker_ids

    lead_ins = [
        tuple(p["path"]) for p in provisions if p["text"] and EXCLUSION_LEAD_IN.search(p["text"])
    ]
    if not lead_ins:
        return
    for p in provisions:
        path = tuple(p["path"])
        if p["kind"] == "guidance" or any(m["kind"] == "exemption" for m in p["exception_markers"]):
            continue  # notes and instructions are commentary, not items of the list
        if any(len(path) > len(lp) and path[: len(lp)] == lp for lp in lead_ins):
            p["exception_markers"].append(
                {
                    "marker_id": "",
                    "kind": "exemption",
                    "span": [0, len(p["text"])],
                    "text": p["text"],
                    "refs": list(p["refs"]),
                }
            )
            p["exception_markers"].sort(key=lambda m: (m["span"][0], -m["span"][1], m["kind"]))
            assign_marker_ids(p["id"], p["exception_markers"])


def redact(prov: dict) -> dict:
    """Strip verbatim text for sources whose licence does not allow redistribution.

    sha256, spans, kinds, refs and marker ids are kept (ids are hashes, not text), so lint and
    staleness checks still work; the text is fetched at build time and verified against sha256."""
    prov["text"] = ""
    for mk in prov["exception_markers"]:
        mk["text"] = ""
    return prov


# -- registry ------------------------------------------------------------------------------

Connector = Callable[..., tuple[list[dict], DocMeta]]
_REGISTRY: dict[str, str] = {
    "ecfr": "lexcore.ingest.sources.ecfr",
    "legislation-uk": "lexcore.ingest.sources.legislation_uk",
    "eurlex": "lexcore.ingest.sources.eurlex",
    "fca-handbook": "lexcore.ingest.sources.fca",
    "uscode": "lexcore.ingest.sources.uscode",
    "justice-ca": "lexcore.ingest.sources.justice_ca",
    "legislation-au": "lexcore.ingest.sources.legislation_au",
    "hkel": "lexcore.ingest.sources.hkel",
    "egov": "lexcore.ingest.sources.egov",
    "indiacode": "lexcore.ingest.sources.indiacode",
}
SOURCES = tuple(_REGISTRY)
_LAST_META: dict[tuple[str, str], DocMeta] = {}


def _connector(source: str):
    import importlib

    if source == "fca":
        source = "fca-handbook"
    if source not in _REGISTRY:
        raise ValueError(f"unknown source {source!r}; expected one of {', '.join(SOURCES)}")
    return importlib.import_module(_REGISTRY[source])


def ingest(source: str, doc: str, as_of: date | str | None = None, *, fetcher=None) -> list[dict]:
    """Fetch, segment and annotate one document. Returns provisions in document order.

    ``as_of`` selects a point-in-time version where the source supports it (eCFR: must not predate
    the section's latest amendment, because only the current bulk XML is robots-permitted;
    legislation.gov.uk: point-in-time URL; EUR-Lex: latest consolidation on or before the date).
    """
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of)
    mod = _connector(source)
    own = fetcher is None
    if own:
        from .http import Fetcher

        fetcher = Fetcher()
    try:
        provisions, meta = mod.ingest(doc, as_of=as_of, fetcher=fetcher)
    finally:
        if own:
            fetcher.close()
    _LAST_META[(meta.source, meta.doc)] = meta
    return provisions


def last_meta(source: str, doc: str) -> DocMeta | None:
    return _LAST_META.get((source, doc))


# -- corpus files -------------------------------------------------------------------------


def corpus_path(root: str | os.PathLike, source: str, doc: str, slug: str | None = None) -> Path:
    return Path(root) / SOURCE_DIRS.get(source, source) / f"{slug or doc_slug(source, doc)}.jsonl"


def doc_slug(source: str, doc: str) -> str:
    if source == "legislation-uk":
        return slugify(doc.replace("/", "-"))
    return slugify(doc)


def _ordered(prov: dict) -> dict:
    out = {k: prov[k] for k in FIELD_ORDER if k in prov}
    out.update({k: True for k in ROW_FLAGS if prov.get(k)})
    out.update({k: v for k, v in prov.items() if k not in out and k not in ROW_FLAGS})
    out["exception_markers"] = [
        {k: mk[k] for k in ("marker_id", "kind", "span", "text", "refs") if k in mk}
        for mk in prov.get("exception_markers", [])
    ]
    return out


def read_corpus(path: str | os.PathLike) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    lines = p.read_bytes().splitlines()
    return [parse_line(line, p, n) for n, line in enumerate(lines, 1) if line.strip()]


def write_corpus(provisions: list[dict], path: str | os.PathLike) -> Path:
    """Write provisions as JSONL (one object per line, SEMANTICS.md field order, document order).

    Deterministic: if a provision already in the file has the same sha256 and the same markers,
    its ``retrieved_at`` is kept, so re-ingesting unchanged text yields a byte-identical file."""
    p = Path(path)
    old = {o["id"]: o for o in read_corpus(p)}
    lines = []
    for prov in provisions:
        prov = _ordered(prov)
        prev = old.get(prov["id"])
        if (
            prev
            and prev.get("sha256") == prov["sha256"]
            and prev.get("exception_markers") == prov["exception_markers"]
            and prev.get("as_of") == prov["as_of"]
        ):
            prov["retrieved_at"] = prev.get("retrieved_at", prov["retrieved_at"])
        lines.append(json.dumps(prov, ensure_ascii=False, separators=(", ", ": ")))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return p
