"""``lexcore fetch``: re-fetch documents from the primary source and report drift.

For each document, the current text is fetched through the same connector that built the corpus
(``lexcore.ingest``: robots.txt, a per-host rate limit, retries with back-off), segmented and
hashed, and compared with the pinned file, provision by provision:

* ``unchanged``: every pinned provision has the same hash at source, and no provision was added
  or removed;
* ``drift``: some provision's hash changed, or provisions were added or removed. The pinned corpus
  is **not** touched: re-pinning is a reviewed pull request (re-ingest, review the diff and every
  formalisation that cites the changed provisions, then commit);
* ``check_by_hand``: the source refused us (HTTP 403, a bot challenge, robots.txt) or kept
  rate-limiting (HTTP 429). That is not evidence of drift; someone has to look;
* ``error``: anything else (network failure, a parser that no longer understands the page).

``record`` writes today's date into ``checked_at`` for the documents found ``unchanged``, and
nothing else. It is the only write this module makes, and only on request.
"""

from __future__ import annotations

import difflib
import json
import textwrap
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from .ingest.core import read_corpus
from .ingest.manifest import load_manifest

MAX_DIFF_LINES = 40
MAX_CHANGED_LINES = 20
MAX_DIFF_PREVIEW_LINES = 12
MAX_LISTED = 50


@dataclass
class DocDrift:
    path: str
    source: str
    doc: str
    status: str  # unchanged | drift | check_by_hand | error
    reason: str = ""
    pinned_as_of: str | None = None
    source_as_of: str | None = None
    store_text: bool = True
    changed: list[dict] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    provisions: int = 0

    def as_dict(self) -> dict:
        return asdict(self)


def resolve_doc(corpus: Path, name: str) -> dict:
    """A manifest entry by doc name (``ukpga/2000/8/section/21``), path
    (``legislation-uk/ukpga-2000-8-section-21[.jsonl]``) or file stem."""
    docs = load_manifest(corpus)["docs"]
    for e in docs:
        stem = e["path"].rsplit("/", 1)[-1].removesuffix(".jsonl")
        if name in (e["doc"], e["path"], e["path"].removesuffix(".jsonl"), stem):
            return e
    known = ", ".join(e["doc"] for e in docs)
    raise KeyError(f"no corpus document {name!r} (known: {known})")


def text_diff(old: str, new: str, width: int = 88) -> list[str]:
    a = textwrap.wrap(old, width) or [""]
    b = textwrap.wrap(new, width) or [""]
    return [ln.rstrip("\n") for ln in difflib.unified_diff(a, b, "pinned", "source", lineterm="")]


def compare(entry: dict, pinned: list[dict], fresh: list[dict]) -> DocDrift:
    o = {p["id"]: p for p in pinned}
    n = {p["id"]: p for p in fresh}
    store = bool(entry.get("store_text", True))
    d = DocDrift(
        path=entry["path"],
        source=entry["source"],
        doc=entry["doc"],
        status="unchanged",
        pinned_as_of=entry.get("as_of"),
        source_as_of=max((p.get("as_of") or "" for p in fresh), default=None) or None,
        store_text=store,
        provisions=len(pinned),
    )
    for pid in o:
        if pid in n and o[pid]["sha256"] != n[pid]["sha256"]:
            ch = {"id": pid, "pinned_sha256": o[pid]["sha256"], "source_sha256": n[pid]["sha256"]}
            if store:  # never publish text whose licence does not allow it
                ch["diff"] = text_diff(o[pid].get("text", ""), n[pid].get("text", ""))
            d.changed.append(ch)
    d.added = [pid for pid in n if pid not in o]
    d.removed = [pid for pid in o if pid not in n]
    if d.changed or d.added or d.removed:
        d.status = "drift"
    return d


def result_lines(d: DocDrift, json_path: str | None = None) -> list[str]:
    """Console lines for one document from ``lexcore fetch``.

    A changed-provision list or diff that is cut short ends with a line saying how much was
    left out; nothing is added when the list fits.
    """
    line = f"{d.status:14} {d.source} {d.doc}"
    if d.status == "drift":
        line += f": {len(d.changed)} changed, {len(d.added)} added, {len(d.removed)} removed"
    elif d.reason:
        line += f": {d.reason}"
    lines = [line]
    for c in d.changed[:MAX_CHANGED_LINES]:
        lines.append(f"    changed {c['id']}")
        diff = c.get("diff", [])
        for ln in diff[:MAX_DIFF_PREVIEW_LINES]:
            lines.append(f"      {ln}")
        if len(diff) > MAX_DIFF_PREVIEW_LINES:
            left = len(diff) - MAX_DIFF_PREVIEW_LINES
            unit = "line" if left == 1 else "lines"
            lines.append(f"      ... {left} more diff {unit}")
    extra = len(d.changed) - MAX_CHANGED_LINES
    if extra > 0:
        noun = "provision" if extra == 1 else "provisions"
        lines.append(
            f"    ... and {extra} more changed {noun} (see --json {json_path or 'PATH'} for all)"
        )
    return lines


def check_doc(corpus: Path, entry: dict, fetcher=None) -> DocDrift:
    from .ingest.core import ingest
    from .ingest.http import FetchBlocked, FetchError

    pinned = read_corpus(corpus / entry["path"])
    base = DocDrift(entry["path"], entry["source"], entry["doc"], "error")
    base.pinned_as_of = entry.get("as_of")
    base.provisions = len(pinned)
    try:
        fresh = ingest(entry["source"], entry["doc"], None, fetcher=fetcher)
    except FetchBlocked as e:  # 401/403/451, bot challenge, robots.txt, or 429 after retries
        base.status, base.reason = "check_by_hand", str(e)
        return base
    except FetchError as e:
        base.status, base.reason = "error", f"fetch failed: {e}"
        return base
    except Exception as e:  # a connector that no longer understands the page
        base.status, base.reason = "error", f"{type(e).__name__}: {e}"
        return base
    if not fresh:
        base.status, base.reason = "error", "the source returned no provisions"
        return base
    return compare(entry, pinned, fresh)


def check(corpus: Path, names: list[str] | None = None, fetcher=None) -> list[DocDrift]:
    docs = load_manifest(corpus)["docs"]
    if names:
        docs = [resolve_doc(corpus, n) for n in names]
    own = fetcher is None
    if own:
        from .ingest.http import Fetcher

        fetcher = Fetcher(refresh=True)  # a drift check must see today's source, not a cache
    try:
        return [check_doc(corpus, e, fetcher) for e in docs]
    finally:
        if own:
            fetcher.close()


def record(corpus: Path, results: list[DocDrift], today: date | None = None) -> list[str]:
    """Set ``checked_at`` to today for every document found ``unchanged``. Returns their paths."""
    day = (today or date.today()).isoformat()
    ok = {r.path for r in results if r.status == "unchanged"}
    path = corpus / "MANIFEST.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for d in data["docs"]:
        if d["path"] in ok:
            d["checked_at"] = day
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return sorted(ok)


def is_stale(age: int | None, days: int) -> bool:
    """A missing check, a future date or an age above the limit needs review."""
    return age is None or age < 0 or age > days


def stale(corpus: Path, days: int, today: date | None = None) -> list[dict]:
    """Return entries with missing, empty or future check dates, or checks older than ``days``.

    Only the calendar date counts. An entry exactly ``days`` old is still current.
    """
    t = today or date.today()
    out = []
    for e in load_manifest(corpus)["docs"]:
        c = e.get("checked_at")
        age = (t - date.fromisoformat(c[:10])).days if c else None
        if is_stale(age, days):
            out.append(e)
    return out


def issue_title(d: DocDrift) -> str:
    return f"Source drift: {d.source} {d.doc}"


def issue_marker(d: DocDrift) -> str:
    return f"<!-- lexcore-drift:{d.path} -->"


def issue_body(d: DocDrift, citers: dict[str, list[dict]], run_url: str = "") -> str:
    """Markdown for the one issue per drifted document."""
    w = [
        issue_marker(d),
        f"The weekly source check found that **{d.source} `{d.doc}`** (`corpus/{d.path}`) no "
        "longer matches the text pinned in the corpus.",
        "",
        f"- pinned as of: {d.pinned_as_of}; version at source: {d.source_as_of or 'unknown'}",
        f"- provisions changed: {len(d.changed)}, added at source: {len(d.added)}, "
        f"removed at source: {len(d.removed)} (of {d.provisions} pinned)",
    ]
    if run_url:
        w.append(f"- check run: {run_url}")
    w += [
        "",
        "Nothing has been re-pinned. To re-pin: re-ingest the document, review the diff below and "
        "every formalisation and observation listed, update their pins in the same pull request, "
        "and get it reviewed.",
        "",
    ]
    affected = [c["id"] for c in d.changed] + d.removed
    cited = {pid: citers[pid] for pid in affected if pid in citers}
    w.append("### Formalisations and observations that cite the affected provisions")
    w.append("")
    if cited:
        for pid, refs in cited.items():
            w.append(f"- `{pid}`")
            for r in refs:
                w.append(f"  - {r['what']} `{r['name']}` in `{r['module']}`")
    else:
        w.append("None: no Lean module cites a changed or removed provision.")
    w.append("")
    if d.changed:
        w.append("### Changed provisions")
        w.append("")
        lines_left = MAX_DIFF_LINES * 4
        skipped = 0
        for c in d.changed:
            w.append(f"#### `{c['id']}`")
            w.append(f"pinned `{c['pinned_sha256']}` → source `{c['source_sha256']}`")
            if "diff" in c and lines_left > 0:
                diff = c["diff"][:MAX_DIFF_LINES]
                lines_left -= len(diff)
                w += ["", "```diff", *diff, "```"]
                if len(c["diff"]) > MAX_DIFF_LINES:
                    w.append(f"... diff cut after {MAX_DIFF_LINES} lines")
            elif "diff" in c:
                skipped += 1
            elif not d.store_text:
                w.append("(text not redistributed under its licence: compare at the source)")
            w.append("")
        if skipped:
            noun = "provision" if skipped == 1 else "provisions"
            w.append(
                f"... diffs for {skipped} more changed {noun} not shown: the "
                f"{MAX_DIFF_LINES * 4}-line diff budget for this issue ran out "
                f"(run lexcore fetch {d.doc} --json PATH for the full list)"
            )
            w.append("")
    if d.added:
        w.append("### Added at source")
        w += [f"- `{pid}`" for pid in d.added[:MAX_LISTED]]
        if len(d.added) > MAX_LISTED:
            w.append(
                f"- ... and {len(d.added) - MAX_LISTED} more "
                f"(run lexcore fetch {d.doc} --json PATH for the full list)"
            )
        w.append("")
    if d.removed:
        w.append("### Removed at source")
        w += [f"- `{pid}`" for pid in d.removed[:MAX_LISTED]]
        if len(d.removed) > MAX_LISTED:
            w.append(
                f"- ... and {len(d.removed) - MAX_LISTED} more "
                f"(run lexcore fetch {d.doc} --json PATH for the full list)"
            )
        w.append("")
    return "\n".join(w).rstrip() + "\n"
