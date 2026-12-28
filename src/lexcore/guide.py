"""``lexcore guide``: concise, stable usage for people and coding agents (text or ``--json``).

The JSON shape is part of the CLI contract: keys are only ever added, not renamed or removed,
while ``guide_version`` stays 1.
"""

from __future__ import annotations

from typing import Any

from . import __version__

GUIDE: dict[str, Any] = {
    "guide_version": 1,
    "summary": (
        "lexcore is a library of financial regulation: every provision is pinned to its verbatim "
        "source text by sha256, formalised in Lean 4 with written observations about each "
        "interpretive choice, and proved consistent. The Python package reads, verifies and "
        "re-fetches the corpus; the Lean package holds the semantics and the formalisations."
    ),
    "caveat": (
        "Formalisations are readings of legal text, recorded with their observations. They are "
        "not legal advice and have had no legal review unless a module says otherwise."
    ),
    "exit_codes": {
        "0": "success (verify: corpus intact; fetch: no drift; registry --check: consistent)",
        "1": "a check failed (hash mismatch, drift, stale generated files, unknown id)",
        "2": "usage error",
        "3": "fetch: no drift found, but some document must be checked by hand (403/429)",
    },
    "global_options": {
        "--corpus DIR": (
            "Goes before the command and applies to every command: lexcore --corpus DIR <command>. "
            "Default: $LEXCORE_CORPUS, else ./corpus, else the bundled corpus."
        ),
    },
    "commands": [
        {
            "name": "verify",
            "usage": "lexcore [--corpus DIR] verify [--json]",
            "does": "Re-hash every provision and manifest entry against corpus/MANIFEST.json.",
        },
        {
            "name": "list",
            "usage": "lexcore list [--stale [--days N]] [--json]",
            "does": "Corpus documents with source, as_of, checked_at, licence and counts. "
            "--stale: only those not confirmed against the source in the last N days (30).",
        },
        {
            "name": "export",
            "usage": "lexcore export --jsonl [--filter KEY=GLOB,...] [-o FILE]",
            "does": "Export records sorted by id. Filter by doc, id or slash-separated path.",
        },
        {
            "name": "show",
            "usage": "lexcore show <provision-id> [--json]",
            "does": "One provision: verbatim text, sha256 (re-checked), source URL, licence, "
            "carve-out markers, its Lean name, the formalisations that cite it, and the ids of "
            "its direct sub-provisions (children).",
        },
        {
            "name": "fetch",
            "usage": "lexcore fetch <doc>|--all [--record] [--json PATH] [--offline] "
            "[--cache-dir DIR]",
            "does": "Re-fetch from the primary source and report drift per provision. Never "
            "re-pins. --record writes checked_at for documents found unchanged. Needs the "
            "'fetch' extra.",
        },
        {
            "name": "gen-lean",
            "usage": "lexcore gen-lean [--check]",
            "does": "Generate Lexcore/Corpus/*.lean from the manifest (--check: fail if stale).",
        },
        {
            "name": "registry",
            "usage": "lexcore registry [--export] [--check]",
            "does": "Re-export index/registry.json from Lean (--export, after lake build) and "
            "check every pin, hash and verbatim quote against the corpus (--check).",
        },
        {
            "name": "observations",
            "usage": "lexcore observations [MODULE-PREFIX] [--format text|markdown]",
            "does": "Print the observations recorded in the registry as text or Markdown.",
        },
        {
            "name": "check-imports",
            "usage": "lexcore check-imports",
            "does": "Check that every Lean file under Lexcore/ is imported from Lexcore.lean, and "
            "that every generated corpus module has its header (citation, version date, content "
            "digest, and a sha256 and url per provision).",
        },
        {
            "name": "mcp",
            "usage": "lexcore mcp",
            "does": "Read-only MCP server on stdio: get_provision, search_provisions, "
            "list_observations, check_marker_coverage, coverage_summary, drift_status. Writes "
            "nothing, fetches nothing, runs no Lean.",
        },
        {"name": "guide", "usage": "lexcore guide [--json]", "does": "This guide."},
    ],
    "cite_a_provision": (
        "In Lean: import Lexcore.Corpus.<Source>.<Doc> and write "
        'pin <Doc>.<name> "<sha256>" in a @[citations] list; prove '
        "allPinned citations = true := by decide. `lexcore show <id>` prints the Lean name."
    ),
    "hash_rule": (
        'sha256 of the UTF-8 text after re.sub(r"\\s+", " ", text).strip() (Unicode \\s).'
    ),
    "layout": {
        "corpus/": "verbatim provisions, one JSONL file per document, and MANIFEST.json",
        "src/lexcore/": "Python: corpus model, loaders, verification, fetchers (ingest/)",
        "Lexcore/": "Lean: Core, Theorems, Lits, Audit, Provision, Observation, formalisations",
        "Lexcore/Corpus/": "generated; one module per corpus document",
        "index/registry.json": "generated; citations and observations per Lean module",
    },
}


def guide_json() -> dict[str, Any]:
    return {**GUIDE, "version": __version__}


def guide_text() -> str:
    g = GUIDE
    lines = [f"lexcore {__version__}", "", g["summary"], "", g["caveat"], "", "Global options:"]
    lines += [f"  {k}  {v}" for k, v in g["global_options"].items()]
    lines += ["", "Commands:"]
    for c in g["commands"]:
        lines.append(f"  {c['usage']}")
        lines.append(f"      {c['does']}")
    lines += ["", "Exit codes:"]
    lines += [f"  {k}  {v}" for k, v in g["exit_codes"].items()]
    lines += ["", "Cite a provision:", f"  {g['cite_a_provision']}"]
    lines += ["", "Hash rule:", f"  {g['hash_rule']}"]
    return "\n".join(lines)
