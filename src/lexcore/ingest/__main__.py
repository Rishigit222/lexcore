"""``python -m lexcore.ingest <source> <doc> [--as-of YYYY-MM-DD]``: ingest one document.

Examples::

    python -m lexcore.ingest ecfr "17 CFR 240.15l-1"
    python -m lexcore.ingest legislation-uk uksi/2005/1529
    LEXCORE_INDIACODE_DIR=~/india python -m lexcore.ingest indiacode https://www.indiacode.nic.in/handle/123456789/2114/section/42
    python -m lexcore.ingest eurlex 32023R1114
    LEXCORE_FCA_EXPORT_DIR=~/fca python -m lexcore.ingest fca-handbook "COBS 4"
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from .core import SOURCES, corpus_path, ingest, last_meta, write_corpus
from .http import Fetcher, FetchError
from .manifest import write_manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m lexcore.ingest",
        description="Ingest a regulatory document into the corpus.",
    )
    ap.add_argument("source", choices=(*SOURCES, "fca"))
    ap.add_argument("doc", help="e.g. '17 CFR 240.15l-1', 'uksi/2005/1529', '32023R1114', 'COBS 4'")
    ap.add_argument(
        "--as-of", type=date.fromisoformat, default=None, help="point-in-time version (YYYY-MM-DD)"
    )
    ap.add_argument(
        "--corpus", type=Path, default=Path("corpus"), help="corpus root (default: ./corpus)"
    )
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="raw download cache (default: $LEXCORE_INGEST_CACHE or ~/.cache/lexcore/ingest)",
    )
    ap.add_argument("--offline", action="store_true", help="use cached downloads only")
    ap.add_argument("--refresh", action="store_true", help="ignore cached downloads")
    ap.add_argument(
        "--no-manifest", action="store_true", help="do not rewrite corpus/MANIFEST.json"
    )
    args = ap.parse_args(argv)

    fetcher = Fetcher(args.cache_dir, offline=args.offline, refresh=args.refresh)
    try:
        provisions = ingest(args.source, args.doc, args.as_of, fetcher=fetcher)
    except FetchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        fetcher.close()
    source = provisions[0]["source"] if provisions else args.source
    doc = provisions[0]["doc"] if provisions else args.doc
    meta = last_meta(source, doc)
    path = write_corpus(
        provisions, corpus_path(args.corpus, source, doc, meta.slug if meta else None)
    )
    kinds = Counter(m["kind"] for p in provisions for m in p["exception_markers"])
    print(
        f"{path}: {len(provisions)} provisions, {sum(kinds.values())} markers "
        f"({', '.join(f'{k}={v}' for k, v in sorted(kinds.items()))}); "
        f"as_of {meta.as_of if meta else '?'}"
    )
    if not args.no_manifest:
        write_manifest(args.corpus)
    return 0


if __name__ == "__main__":
    sys.exit(main())
