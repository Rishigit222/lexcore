# AGENTS.md

Instructions for coding agents (Claude Code, Codex, Cursor, Copilot and others) that use or change
lexcore. People are welcome to read it too.

lexcore is financial regulation pinned to verbatim source text (sha256), formalised in Lean 4,
with a written observation for every interpretive choice. Formalisations are readings of the
text, not legal advice.

## Use the CLI

```sh
uv sync --all-extras
uv run lexcore guide --json        # the stable CLI contract; read it instead of scraping --help
uv run lexcore verify              # exit 0 iff every hash and manifest entry checks
uv run lexcore show "legislation-uk:ukpga/2000/8/section/21(3)" --json
uv run lexcore list --stale --days 30 --json
uv run lexcore observations Lexcore.UK.FSMA.S21
```

Exit codes: 0 success, 1 a check failed, 2 usage error, 3 (`fetch`) a source must be checked by
hand.

## Look things up over MCP (`lexcore mcp`)

`lexcore mcp` is a read-only MCP server on stdio. It writes nothing, fetches nothing and runs no
Lean; it answers from `corpus/`, `index/registry.json` and `register/`.

```sh
claude mcp add lexcore -- uv run --project /path/to/lexcore lexcore mcp
codex mcp add lexcore -- uv run --project /path/to/lexcore lexcore mcp
```

| tool | answers |
|---|---|
| `get_provision` | one provision by id: verbatim text (null if withheld), sha256 and whether it re-hashes, source URL, licence, markers, Lean name, citers, and `children` (ids of its direct sub-provisions, in document order) |
| `search_provisions` | provisions containing every query word; filter by `source` or `jurisdiction` |
| `list_observations` | observations by module prefix, provision (and its sub-provisions) or id |
| `check_marker_coverage` | every carve-out marker in the provisions a module pins, with the observations that may account for it |
| `coverage_summary` | per jurisdiction: documents, provisions, modules, observations, register tier |
| `drift_status` | `as_of`, `checked_at` and staleness of each document |

The Claude Code and Codex plugin in this repository (`.claude-plugin/`, `.mcp.json`, `skills/`)
installs this server with three skills: cite a provision, check marker coverage, and author a
formalisation. See [docs/integrations/agent-harnesses.md](docs/integrations/agent-harnesses.md).

## Proof work with lean-lsp-mcp

For Lean editing and proofs, point [lean-lsp-mcp](https://github.com/oOo0oOo/lean-lsp-mcp) at
the checkout. It drives the Lean language server: diagnostics, goals, hover, `lean_run_code`,
`lean_multi_attempt`, `lean_verify` and `lean_build`.

```sh
lake build        # build once first: the language server then loads .olean files, not sources
claude mcp add lean-lsp -s local \
  -e LEAN_PROJECT_PATH="$PWD" \
  -e LEAN_MCP_DISABLED_TOOLS=lean_leansearch,lean_loogle,lean_leanfinder,lean_hammer_premise \
  -- uvx lean-lsp-mcp
# Codex
codex mcp add lean-lsp --env LEAN_PROJECT_PATH="$PWD" \
  --env LEAN_MCP_DISABLED_TOOLS=lean_leansearch,lean_loogle,lean_leanfinder,lean_hammer_premise \
  -- uvx lean-lsp-mcp
```

Other MCP clients take the same command (`uvx lean-lsp-mcp`) and environment in their JSON
configuration.

- The external search tools are disabled above: they index Mathlib, which lexcore does not use,
  and they send your queries to third-party services. Use `lean_local_search` and
  `lean_hover_info` on `Lexcore.Core` and `Lexcore.Theorems` instead.
- `lean_run_code` and `lean_multi_attempt` are for trying tactics. What you keep must still pass
  the checks below: in particular `lean_verify` is not a substitute for
  `lake env lean scripts/AuditAxioms.lean`.
- The language server elaborates generated corpus modules like any other; never edit them to
  make a proof go through. Pins and quotes come from `lexcore show` or `get_provision`.

## Hard rules

- **Never write legal text or a hash yourself.** Text comes from the corpus. The corpus comes from
  a primary source through `python -m lexcore.ingest`. A hash comes from `lexcore show`.
- **Never edit `corpus/`, `Lexcore/Corpus/` or `index/registry.json` by hand.** Regenerate them
  with `lexcore gen-lean` and `lexcore registry --export`.
- **Never re-pin silently.** If a source changed, the re-pin goes in a pull request that also
  updates every formalisation and observation citing the changed provisions.
- **Respect licences.** A document with `store_text: false` must never have its text committed,
  quoted in an issue, or printed in logs.
- **Proofs are real.** No `sorry`, `admit`, `native_decide` or new axioms.
  `lake env lean scripts/AuditAxioms.lean` must pass.
- **Every interpretive choice gets an `@[observation]`** with a verbatim quote, the chosen
  reading, the rejected alternatives with reasons, and the effect on the model. See
  [FORMALISATION.md](FORMALISATION.md).
- **Fail closed.** An unknown fact must never lead to `compliant`. Prove it.
- No mathlib (disk and build time). Lean core only.

## Checks before you hand back work

```sh
uv run ruff check . && uv run ruff format --check .
uv run pytest
uv run lexcore verify && uv run lexcore gen-lean --check && uv run lexcore check-imports
lake build && lake env lean scripts/AuditAxioms.lean
uv run lexcore registry --export && git diff --exit-code index/registry.json
```

## Layout

```
corpus/                 verbatim provisions + MANIFEST.json
src/lexcore/            corpus.py, hashing.py, verify.py, drift.py, leangen.py, registry.py, cli.py,
                        lookup.py (read-only queries), mcp.py (lexcore mcp)
src/lexcore/ingest/     connectors (sources/), segmenter, marker detector, polite fetcher
Lexcore/                Core, Theorems, Lits, Audit, Provision, Observation; formalisations
Lexcore/Corpus/         generated provision definitions
index/registry.json     generated citations and observations
scripts/                ExportRegistry.lean, AuditAxioms.lean, drift_issues.py
```
