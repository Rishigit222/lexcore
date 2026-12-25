"""``lexcore verify``: re-hash the whole corpus against its manifest.

Checks, for every document listed in ``corpus/MANIFEST.json``:

* the file exists and every line in it is a JSON object;
* its manifest entry (counts, content digest, licence, attribution, ...) is exactly what the file
  yields today (``checked_at`` excepted: it is recorded, not derived);
* every provision whose text is redistributed (``store_text``) has
  ``sha256 == sha256(normalise(text))``, and every marker's text is the span it claims;
* no such provision has empty text (``sha256("")``, the hash of nothing) unless it is marked
  ``container``; a container has no text, at least one child, markers without a span, and
  ``sha256`` equal to the hash derived from its children (SEMANTICS.md, "Container provisions"),
  whether or not the document's text is redistributed;
* every provision whose text is *not* redistributed carries no text at all (``store_text`` is
  respected), so withheld text cannot leak into the repository;
* the manifest's ``corpus_digest`` is the one its documents give (SEMANTICS.md, "Manifest"); a
  manifest with the legacy schema name may lack it;
* provision ids are unique across the corpus, each document has a licence and an attribution, and
  no corpus file is missing from the manifest.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .corpus import CorpusError
from .hashing import child_ids, derived_hashes, normalise_text, text_sha256
from .ingest.core import read_corpus
from .ingest.manifest import SCHEMA, ManifestError, corpus_digest, doc_entry, load_manifest


@dataclass
class VerifyReport:
    docs: int = 0
    provisions: int = 0
    hashed: int = 0
    withheld: int = 0
    containers: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict:
        return {
            "ok": self.ok,
            "docs": self.docs,
            "provisions": self.provisions,
            "hashed": self.hashed,
            "withheld": self.withheld,
            "containers": self.containers,
            "errors": self.errors,
        }


def verify(corpus: str | Path) -> VerifyReport:
    root = Path(corpus)
    rep = VerifyReport()
    try:
        manifest = load_manifest(root)
    except (OSError, json.JSONDecodeError, ManifestError) as e:
        rep.errors.append(f"MANIFEST.json: {e}")
        return rep
    seen: dict[str, str] = {}
    listed = set()
    for entry in manifest.get("docs", []):
        rel = entry.get("path", "?")
        listed.add(rel)
        path = root / rel
        if not path.is_file():
            rep.errors.append(f"{rel}: listed in the manifest but missing")
            continue
        rep.docs += 1
        try:
            fresh = doc_entry(path, root, entry.get("checked_at"))
            provs = read_corpus(path)
        except CorpusError as e:
            rep.errors.append(str(e))
            continue
        for k in sorted(set(fresh) | set(entry)):
            if fresh.get(k) != entry.get(k):
                rep.errors.append(
                    f"{rel}: manifest field {k!r} is {entry.get(k)!r}, file gives {fresh.get(k)!r}"
                )
        if not entry.get("licence"):
            rep.errors.append(f"{rel}: no licence recorded")
        if not entry.get("attribution"):
            rep.errors.append(f"{rel}: no attribution recorded")
        rep.errors.extend(check_containers(provs))
        for p in provs:
            rep.provisions += 1
            pid = p.get("id", "?")
            if pid in seen:
                rep.errors.append(f"{rel}: duplicate provision id {pid} (also in {seen[pid]})")
            seen[pid] = rel
            markers = p.get("exception_markers", [])
            if p.get("container"):
                rep.containers += 1
                if p.get("text"):
                    rep.errors.append(f"{pid}: marked container but has text of its own")
                for m in markers:
                    if m.get("span") is not None or m.get("text"):
                        rep.errors.append(
                            f"{pid}#{m.get('marker_id')}: a marker on a container must have "
                            "span null and no text"
                        )
            elif p.get("store_text", True):
                rep.hashed += 1
                if not normalise_text(p.get("text", "")):
                    rep.errors.append(
                        f'{pid}: empty text hashes to sha256(""), which pins nothing; give it '
                        "its text, or mark it as a container if its text is in its children"
                    )
                got = text_sha256(p.get("text", ""))
                if got != p.get("sha256"):
                    rep.errors.append(f"{pid}: sha256 {p.get('sha256')} but text hashes to {got}")
                for m in markers:
                    a, b = m.get("span") or (0, 0)
                    if p.get("text", "")[a:b] != m.get("text", ""):
                        rep.errors.append(f"{pid}#{m.get('marker_id')}: span text mismatch")
            else:
                rep.withheld += 1
                if p.get("text") or any(m.get("text") for m in markers):
                    rep.errors.append(f"{pid}: store_text is false but text is present")
    if manifest["schema"] == SCHEMA or "corpus_digest" in manifest:
        got = corpus_digest(manifest.get("docs", []))
        if manifest.get("corpus_digest") != got:
            rep.errors.append(
                f"MANIFEST.json: corpus_digest is {manifest.get('corpus_digest')!r}, "
                f"its documents give {got!r}"
            )
    for f in sorted(root.glob("*/*.jsonl")):
        rel = f.relative_to(root).as_posix()
        if rel not in listed:
            rep.errors.append(f"{rel}: corpus file not in the manifest")
    return rep


def check_containers(provs: list[dict]) -> list[str]:
    """Errors in the container rows of one document: each has at least one child and the hash
    derived from its children (``lexcore.hashing.derived_hashes``)."""
    errs: list[str] = []
    try:
        kids = child_ids((p["id"], p["path"]) for p in provs)
        derived = derived_hashes(provs)
    except (KeyError, TypeError) as e:
        return [f"container check failed: {e!r}"]
    for p in provs:
        if not p.get("container"):
            continue
        if not kids[p["id"]]:
            errs.append(f"{p['id']}: marked container but has no children")
        elif derived[p["id"]] != p.get("sha256"):
            errs.append(
                f"{p['id']}: sha256 {p.get('sha256')} but its children derive {derived[p['id']]}"
            )
    return errs
