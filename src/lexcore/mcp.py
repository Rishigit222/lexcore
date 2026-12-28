"""``lexcore mcp``: a read-only Model Context Protocol server over stdio.

Lookup only: provisions by id (verbatim text and sha256), search, observations, carve-out
marker coverage, a jurisdiction coverage summary and the source-drift status. It answers from
the committed corpus, ``index/registry.json`` and ``register/`` through :mod:`lexcore.lookup`;
it never writes a file, fetches from the network or runs Lean. Resources expose the two
formalisation guides and per-module observation reports.

The transport is newline-delimited JSON-RPC 2.0 on stdin/stdout (the MCP stdio transport),
implemented here with the standard library so the server adds no dependency.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, TextIO

from . import __version__, registry
from .lookup import Lookup

PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")

_DOCS = {f"lexcore://docs/{name}": name for name in ("FORMALISATION.md", "SEMANTICS.md")}
_OBSERVATIONS = "lexcore://observations/"

INSTRUCTIONS = (
    "lexcore: financial regulation pinned to verbatim source text by sha256, formalised in Lean 4 "
    "with written observations on every interpretive choice. All tools are read-only lookups. "
    "Quote legal text only from get_provision, always with its id and sha256; never paraphrase "
    "it as a quote or compute a hash yourself. Provisions with store_text=false have their text "
    "withheld under their licence: cite them by id and hash only. A container=true provision has "
    "no text of its own (its text is in its children); its sha256 is derived from its children's "
    "ids and hashes. A provision whose text ends mid-sentence is an opening clause continued "
    "in its children (get_provision lists their ids): fetch and quote them together, and never "
    "call such text truncated. Formalisations are readings of "
    "the text, not legal advice, and have had no legal review unless a module says so."
)

_STR = {"type": "string"}
_INT = {"type": "integer", "minimum": 1}
_SEARCH_LIMIT = {"type": "integer", "minimum": 1, "maximum": 100}


def _schema(props: dict, required: tuple[str, ...] = ()) -> dict:
    return {
        "type": "object",
        "properties": props,
        "required": list(required),
        "additionalProperties": False,
    }


TOOLS: list[dict] = [
    {
        "name": "get_provision",
        "title": "Get a provision (verbatim text and sha256)",
        "description": (
            "One corpus provision by id, e.g. 'legislation-uk:ukpga/2000/8/section/21(3)': "
            "verbatim text (null if withheld under its licence), sha256 and whether it re-hashes, "
            "source URL, as_of, licence and attribution, carve-out markers, the Lean name, "
            "the formalisations and observations that cite it, and children: the ids of its "
            "direct sub-provisions in document order. Text that ends mid-sentence (e.g. with "
            "'to', '—', ':' or 'if') is an opening clause continued in its children: fetch them "
            "and quote them together."
        ),
        "inputSchema": _schema({"id": _STR}, ("id",)),
    },
    {
        "name": "search_provisions",
        "title": "Search provisions",
        "description": (
            "Provisions whose id, heading or text contain every word of the query "
            "(case-insensitive). Optional filters: source (e.g. 'ecfr') and jurisdiction "
            "(register code, e.g. 'gb', 'us', 'eu'). Returns ids, hashes and snippets; use "
            "get_provision for the full text. limit is at most 100 results."
        ),
        "inputSchema": _schema(
            {"query": _STR, "source": _STR, "jurisdiction": _STR, "limit": _SEARCH_LIMIT},
            ("query",),
        ),
    },
    {
        "name": "list_observations",
        "title": "List observations",
        "description": (
            "Recorded interpretive observations (kind, quote, provision and hash, interpretation, "
            "rejected alternatives, effect, affected Lean names). Filter by module prefix "
            "(e.g. 'Lexcore.UK.FSMA.S21'), by provision id (includes its sub-provisions), or by "
            "observation id. With no filter, returns all of them."
        ),
        "inputSchema": _schema({"module": _STR, "provision": _STR, "id": _STR}),
    },
    {
        "name": "check_marker_coverage",
        "title": "Check carve-out marker coverage of a formalisation",
        "description": (
            "For one formalisation module (e.g. 'Lexcore.US.CFR17.Rule144'): every carve-out "
            "marker in every provision it pins, with the carve-out, cross-reference or scope "
            "observations on that provision (or an enclosing one) that may account for it. "
            "'uncovered' lists markers with no candidate. A mechanical first pass; read the "
            "candidates to confirm."
        ),
        "inputSchema": _schema({"module": _STR}, ("module",)),
    },
    {
        "name": "coverage_summary",
        "title": "Jurisdiction coverage summary",
        "description": (
            "Per jurisdiction: corpus documents and provisions, formalised Lean modules, "
            "observations, and the register's planned instruments and priority tier."
        ),
        "inputSchema": _schema({}),
    },
    {
        "name": "drift_status",
        "title": "Source-drift status",
        "description": (
            "When each corpus document was last confirmed identical to its primary source "
            "(checked_at), its version date (as_of), and which documents are stale (not "
            "confirmed within 'days', default 30). Read from the manifest; nothing is fetched."
        ),
        "inputSchema": _schema({"days": _INT}),
    },
]

for _t in TOOLS:
    _t["annotations"] = {
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }


class ToolError(Exception):
    pass


class Server:
    def __init__(self, corpus: Path) -> None:
        self.corpus = Path(corpus)
        self._lookup: Lookup | None = None

    @property
    def lookup(self) -> Lookup:
        if self._lookup is None:
            self._lookup = Lookup(self.corpus)
        return self._lookup

    # -- tools ------------------------------------------------------------------------------

    def call(self, name: str, args: dict[str, Any]) -> Any:
        fn: Callable[..., Any] | None = getattr(self, f"tool_{name}", None)
        if fn is None or name not in {t["name"] for t in TOOLS}:
            raise KeyError(name)
        schema = next(t for t in TOOLS if t["name"] == name)["inputSchema"]
        unknown = set(args) - set(schema["properties"])
        if unknown:
            raise ToolError(f"unknown argument(s): {', '.join(sorted(unknown))}")
        missing = [k for k in schema["required"] if k not in args]
        if missing:
            raise ToolError(f"missing argument(s): {', '.join(missing)}")
        for k, v in args.items():
            prop = schema["properties"][k]
            if prop["type"] == "string":
                if not isinstance(v, str):
                    raise ToolError(f"argument {k!r} must be a string")
                continue
            # bool is a subclass of int, but JSON Schema's "integer" does not accept true/false.
            if isinstance(v, bool) or not isinstance(v, int) or v < prop["minimum"]:
                raise ToolError(f"argument {k!r} must be an integer")
            if "maximum" in prop and v > prop["maximum"]:
                raise ToolError(f"argument {k!r} must be at most {prop['maximum']}")
        return fn(**args)

    def tool_get_provision(self, id: str) -> dict:
        rec = self.lookup.provision(id)
        if rec is None:
            near = self.lookup.suggest(id)
            raise ToolError(
                f"no provision {id!r} in the corpus"
                + (f"; nearest ids: {', '.join(near)}" if near else "")
            )
        return rec

    def tool_search_provisions(
        self, query: str, source: str | None = None, jurisdiction: str | None = None, limit=20
    ) -> dict:
        hits = self.lookup.search(query, source=source, jurisdiction=jurisdiction, limit=limit)
        return {"query": query, "count": len(hits), "results": hits}

    def tool_list_observations(
        self, module: str | None = None, provision: str | None = None, id: str | None = None
    ) -> dict:
        obs = self.lookup.observations(module=module, provision=provision, obs_id=id)
        return {"count": len(obs), "observations": obs}

    def tool_check_marker_coverage(self, module: str) -> dict:
        rep = self.lookup.marker_coverage(module)
        if rep is None:
            mods = ", ".join(m["module"] for m in self.lookup.modules())
            raise ToolError(f"no formalisation module {module!r}; modules: {mods}")
        return rep

    def tool_coverage_summary(self) -> dict:
        return self.lookup.coverage()

    def tool_drift_status(self, days: int = 30) -> dict:
        return self.lookup.drift_status(days)

    # -- resources --------------------------------------------------------------------------

    def _report_modules(self) -> set[str]:
        return {m["module"] for m in self.lookup.modules() if m.get("observations")}

    def list_resources(self) -> list[dict]:
        docs = [
            {"uri": uri, "name": name, "mimeType": "text/markdown"}
            for uri, name in _DOCS.items()
            if (self.lookup.root / name).is_file()
        ]
        reports = [
            {"uri": _OBSERVATIONS + module, "name": module, "mimeType": "text/plain"}
            for module in sorted(self._report_modules())
        ]
        return docs + reports

    def read_resource(self, uri: str) -> dict | None:
        if uri in _DOCS:
            # Only open the two known filenames, never a path supplied by the client.
            try:
                text = (self.lookup.root / _DOCS[uri]).read_text(encoding="utf-8")
            except FileNotFoundError:
                return None
            return {"uri": uri, "mimeType": "text/markdown", "text": text}
        if uri.startswith(_OBSERVATIONS):
            module = uri.removeprefix(_OBSERVATIONS)
            # The CLI renderer accepts prefixes, but a resource names an exact module.
            if module in self._report_modules():
                text = registry.render_observations(self.lookup.root, module)
                if text and text.strip():
                    return {"uri": uri, "mimeType": "text/plain", "text": text}
        return None

    # -- JSON-RPC ---------------------------------------------------------------------------

    def handle(self, msg: Any) -> dict | None:
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
            return _error(
                msg.get("id") if isinstance(msg, dict) else None, -32600, "invalid request"
            )
        mid, method, params = msg.get("id"), msg["method"], msg.get("params") or {}
        if "id" not in msg:  # a notification (initialized, cancelled, ...): no reply
            return None
        try:
            if method == "initialize":
                asked = params.get("protocolVersion")
                return _result(
                    mid,
                    {
                        "protocolVersion": asked
                        if asked in PROTOCOL_VERSIONS
                        else PROTOCOL_VERSIONS[0],
                        "capabilities": {"tools": {"listChanged": False}, "resources": {}},
                        "serverInfo": {"name": "lexcore", "version": __version__},
                        "instructions": INSTRUCTIONS,
                    },
                )
            if method == "ping":
                return _result(mid, {})
            if method == "resources/list":
                return _result(mid, {"resources": self.list_resources()})
            if method == "resources/read":
                uri = params.get("uri") if isinstance(params, dict) else None
                if not isinstance(uri, str) or not uri:
                    return _error(mid, -32602, "resources/read requires a URI string")
                content = self.read_resource(uri)
                if content is None:
                    return _error(mid, -32002, f"resource not found: {uri}")
                return _result(mid, {"contents": [content]})
            if method == "tools/list":
                return _result(mid, {"tools": TOOLS})
            if method == "tools/call":
                name, args = params.get("name"), params.get("arguments") or {}
                try:
                    out = self.call(name, args)
                except KeyError:
                    return _error(mid, -32602, f"unknown tool {name!r}")
                except ToolError as e:
                    return _result(
                        mid, {"content": [{"type": "text", "text": f"error: {e}"}], "isError": True}
                    )
                text = json.dumps(out, indent=2, ensure_ascii=False)
                return _result(
                    mid, {"content": [{"type": "text", "text": text}], "structuredContent": out}
                )
            return _error(mid, -32601, f"method not found: {method}")
        except Exception as e:  # never crash the server on one bad request
            return _error(mid, -32603, f"internal error: {e}")

    def serve(self, inp: TextIO = sys.stdin, out: TextIO = sys.stdout) -> int:
        for line in inp:
            if not line.strip():
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                reply: Any = _error(None, -32700, "parse error")
            else:
                if isinstance(msg, list):  # batch (2025-03-26)
                    reply = [r for r in (self.handle(m) for m in msg) if r is not None] or None
                else:
                    reply = self.handle(msg)
            if reply is not None:
                out.write(json.dumps(reply, ensure_ascii=False) + "\n")
                out.flush()
        return 0


def _result(mid: Any, result: dict) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _error(mid: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def serve(corpus: Path) -> int:
    return Server(corpus).serve()
