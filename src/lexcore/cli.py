"""``lexcore`` command line: verify, list, show, fetch, gen-lean, registry, observations,
check-imports, mcp, guide."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import drift, leangen, registry
from .corpus import default_corpus_dir
from .ingest.manifest import load_manifest
from .verify import verify


def _root(corpus: Path) -> Path:
    """Repository root: the directory holding ``corpus/`` (for Lean and the registry)."""
    return corpus.resolve().parent


def cmd_verify(a) -> int:
    rep = verify(a.corpus)
    if a.json:
        print(json.dumps(rep.as_dict(), indent=2))
    else:
        for e in rep.errors:
            print(f"error: {e}")
        state = "OK" if rep.ok else f"FAILED ({len(rep.errors)} errors)"
        print(
            f"{state}: {rep.docs} documents, {rep.provisions} provisions "
            f"({rep.hashed} re-hashed, {rep.withheld} with text withheld under their licence)"
        )
    return 0 if rep.ok else 1


def cmd_list(a) -> int:
    docs = load_manifest(a.corpus)["docs"]
    if a.stale:
        docs = drift.stale(a.corpus, a.days)
    if a.json:
        print(json.dumps(docs, indent=2, ensure_ascii=False))
        return 0
    if not docs:
        print("no documents" + (f" unchecked for more than {a.days} days" if a.stale else ""))
        return 0
    print(f"{'source':15} {'doc':28} {'as_of':10} {'checked_at':10} {'provs':>5}  licence")
    for d in docs:
        print(
            f"{d['source']:15} {d['doc']:28} {d.get('as_of') or '-':10} "
            f"{(d.get('checked_at') or 'never')[:10]:10} {d['provisions']:>5}  {d.get('licence')}"
        )
    return 0


def cmd_show(a) -> int:
    from .lookup import Lookup

    out = Lookup(a.corpus).provision(a.provision_id)
    if out is None:
        print(f"error: no provision {a.provision_id!r} in the corpus", file=sys.stderr)
        return 1
    hash_ok, cited = out["sha256_verified"], out["cited_by"]
    if a.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    print(f"{out['id']}  [{out['kind']}]  {out['heading'] or ''}")
    print(f"  doc {out['doc']}, as of {out['as_of']}, licence {out['licence']}")
    check = {True: "verified", False: "MISMATCH", None: "text withheld"}[hash_ok]
    print(f"  sha256 {out['sha256']} ({check})")
    print(f"  source {out['source_url']}")
    print(f"  lean   {out['lean']}")
    print()
    print(out["text"] if out["store_text"] else "(text not redistributed under its licence)")
    for m in out["exception_markers"]:
        print(f"  marker {m['marker_id']} [{m['kind']}]: {m['text'] if out['store_text'] else ''}")
    for c in cited:
        print(f"  cited by {c['what']} {c['name']} in {c['module']}")
    return 0 if hash_ok is not False else 1


def parse_filters(value: str) -> list[tuple[str, str]]:
    filters = []
    for item in value.split(","):
        key, _, pattern = item.partition("=")
        if key not in {"doc", "id", "path"} or not pattern:
            raise argparse.ArgumentTypeError("expected doc, id or path followed by =GLOB")
        filters.append((key, pattern))
    return filters


def cmd_export(a) -> int:
    from .corpus import export_lines

    if not a.corpus.is_dir():
        raise FileNotFoundError(a.corpus)
    lines = export_lines(a.corpus, a.filter)
    if not lines and a.filter:
        spec = ",".join(f"{key}={pattern}" for key, pattern in a.filter)
        print(f"no provisions matched --filter {spec}", file=sys.stderr)
    if a.output:
        a.output.write_bytes(b"".join(lines))
    else:
        sys.stdout.buffer.writelines(lines)
    return 0


def cmd_fetch(a) -> int:
    if not a.all and not a.docs:
        print("error: name a document or pass --all", file=sys.stderr)
        return 2
    try:
        from .ingest.http import Fetcher
    except ImportError as e:  # pragma: no cover
        print(f"error: fetching needs the 'fetch' extra ({e})", file=sys.stderr)
        return 2
    names = None if a.all else a.docs
    try:
        fetcher = Fetcher(a.cache_dir, offline=a.offline, refresh=not a.offline)
    except Exception as e:  # pragma: no cover
        print(f"error: {e}", file=sys.stderr)
        return 2
    try:
        results = drift.check(a.corpus, names, fetcher)
    except KeyError as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 2
    finally:
        fetcher.close()
    for r in results:
        line = f"{r.status:14} {r.source} {r.doc}"
        if r.status == "drift":
            line += f": {len(r.changed)} changed, {len(r.added)} added, {len(r.removed)} removed"
        elif r.reason:
            line += f": {r.reason}"
        print(line)
        for c in r.changed[:20]:
            print(f"    changed {c['id']}")
            for ln in c.get("diff", [])[:12]:
                print(f"      {ln}")
    if a.json:
        Path(a.json).write_text(
            json.dumps([r.as_dict() for r in results], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    if a.record:
        rec = drift.record(a.corpus, results)
        print(f"recorded checked_at for {len(rec)} unchanged document(s)")
    if any(r.status in ("drift", "error") for r in results):
        return 1
    return 3 if any(r.status == "check_by_hand" for r in results) else 0


def cmd_gen_lean(a) -> int:
    root = _root(a.corpus)
    if a.check:
        stale = leangen.stale_files(root)
        for f in stale:
            print(f"stale: {f}")
        if stale:
            print("generated Lean is out of date: run `lexcore gen-lean` and commit")
            return 1
        print("generated Lean is up to date")
        return 0
    changed = leangen.write(root)
    print(f"wrote {len(changed)} file(s)" + "".join(f"\n  {c}" for c in changed))
    return 0


def cmd_registry(a) -> int:
    root = _root(a.corpus)
    if a.export:
        proc = registry.export(root)
        if proc.returncode != 0:
            print(proc.stdout + proc.stderr, file=sys.stderr)
            return 1
        print((proc.stdout or "").strip())
    errs = registry.check(root, a.corpus)
    for e in errs:
        print(f"error: {e}")
    reg = registry.load(root)
    n_obs = sum(len(m.get("observations", [])) for m in reg.get("modules", []))
    n_cit = sum(len(m.get("citations", [])) for m in reg.get("modules", []))
    print(
        f"{'OK' if not errs else 'FAILED'}: {len(reg.get('modules', []))} module(s), "
        f"{n_cit} pinned citation(s), {n_obs} observation(s)"
    )
    return 1 if errs else 0


def cmd_observations(a) -> int:
    text = registry.render_observations(_root(a.corpus), a.prefix or "")
    print(text or "no observations")
    return 0


def cmd_check_imports(a) -> int:
    from .checks import check

    errs = check(_root(a.corpus))
    for e in errs:
        print(f"error: {e}")
    print(
        "OK: every Lean module is imported and every corpus module has its header"
        if not errs
        else f"FAILED ({len(errs)} errors)"
    )
    return 1 if errs else 0


def cmd_mcp(a) -> int:
    from .mcp import serve

    return serve(a.corpus)


def cmd_guide(a) -> int:
    from .guide import guide_json, guide_text

    print(json.dumps(guide_json(), indent=2) if a.json else guide_text())
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="lexcore", description="Pinned financial regulation: verify, inspect and re-fetch."
    )
    ap.add_argument(
        "--corpus",
        type=Path,
        default=None,
        help="corpus directory (default: $LEXCORE_CORPUS, else ./corpus, else the bundled one)",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("verify", help="re-hash everything against the manifest")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_verify)

    s = sub.add_parser("list", help="list corpus documents")
    s.add_argument("--stale", action="store_true", help="only documents not checked recently")
    s.add_argument("--days", type=int, default=30, help="staleness threshold (default 30)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_list)

    s = sub.add_parser("export", help="export stored provisions in id order")
    s.add_argument("--jsonl", action="store_true", required=True)
    s.add_argument(
        "--filter",
        type=parse_filters,
        default=[],
        metavar="KEY=GLOB,...",
        help="match doc, id or slash-separated path (all filters must match)",
    )
    s.add_argument("-o", "--output", type=Path)
    s.set_defaults(func=cmd_export)

    s = sub.add_parser("show", help="show one provision")
    s.add_argument("provision_id")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_show)

    s = sub.add_parser("fetch", help="re-fetch from the primary source and report drift")
    s.add_argument("docs", nargs="*", help="doc name, corpus path or file stem")
    s.add_argument("--all", action="store_true", help="every document in the manifest")
    s.add_argument("--record", action="store_true", help="write checked_at for unchanged docs")
    s.add_argument("--json", metavar="PATH", help="write the results as JSON")
    s.add_argument("--offline", action="store_true", help="use cached downloads only")
    s.add_argument("--cache-dir", type=Path, default=None)
    s.set_defaults(func=cmd_fetch)

    s = sub.add_parser("gen-lean", help="generate Lexcore/Corpus/*.lean from the manifest")
    s.add_argument("--check", action="store_true", help="fail if the generated files are stale")
    s.set_defaults(func=cmd_gen_lean)

    s = sub.add_parser("registry", help="export and check index/registry.json")
    s.add_argument("--export", action="store_true", help="re-export from Lean first")
    s.add_argument("--check", action="store_true", help="check against the corpus (default)")
    s.set_defaults(func=cmd_registry)

    s = sub.add_parser("observations", help="print recorded observations")
    s.add_argument("prefix", nargs="?", help="only modules starting with this")
    s.set_defaults(func=cmd_observations)

    s = sub.add_parser(
        "check-imports", help="every Lean module imported; every corpus module has its header"
    )
    s.set_defaults(func=cmd_check_imports)

    s = sub.add_parser("mcp", help="read-only MCP server (stdio) for provision lookup")
    s.set_defaults(func=cmd_mcp)

    s = sub.add_parser("guide", help="usage for people and coding agents")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_guide)
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    if a.corpus is None:
        a.corpus = (
            Path("corpus") if Path("corpus/MANIFEST.json").is_file() else default_corpus_dir()
        )
    try:
        return a.func(a)
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
