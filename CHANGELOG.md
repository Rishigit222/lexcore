# Changelog

All notable changes to lexcore. Versions follow semver; before 1.0 a Lean toolchain or corpus
change is a minor bump and a fix to an observation's text is a patch (see
[CONTRIBUTING.md](CONTRIBUTING.md#versions-tags-and-the-changelog)). The version is shared by the
Lake package, the Python package and the agent plugin. Release tags are `v0.x.y`.

## Unreleased

- Read user-saved India Code sections offline from `LEXCORE_INDIACODE_DIR`. Current and
  legacy Act links identify the same local file. Only hashes and metadata are kept (#35).

- The `lexcore-cite` skill treats a provision whose text ends mid-sentence (without closing
  punctuation, or with "—", ":" or "if") as an opening clause: it fetches the provision's
  `children` and quotes them together, and never calls the text truncated without checking them
  (#86). `get_provision`, the server instructions, `lexcore guide`, AGENTS.md and the
  agent-harness guide now document `children`, the ids of a provision's direct sub-provisions in
  document order, and the MCP tests cover it with FSMA s21(1) and its paragraphs (a) and (b).
- README: the alt text of the terminal image now gives the counts the image shows, 40 documents
  and 12,160 provisions verified (#137).
- `lexcore list --stale` and `drift_status` now flag future check dates as stale (#5).

- `corpus/MANIFEST.json` has a top-level `corpus_digest`, one sha256 for the whole corpus
  (SEMANTICS.md, "Manifest"), and `lexcore verify` fails if it does not match (#109).
- Corpus: pin 17 CFR 242.105, 242.200, 242.203 and 242.204 (Rule 105 and Regulation SHO)
  from the GovInfo eCFR volume dated 2026-12-04 and retrieved on 2026-12-24 (#110).
- `tests/test_registry.py` checks that every cited provision with exception markers has an
  observation in the same module. The 30 current gaps are listed as known, each with a reason (#1).
- `lexcore fetch` and source-drift issues say how many changed, added or removed provisions and
  diff lines were left out when a list is cut short (#128).
- `lexcore verify` and `lexcore export --jsonl` name the file and line of a malformed corpus line
  instead of crashing with a traceback; `verify` still checks the other documents (#123).
- `lexcore observations [MODULE-PREFIX] --format markdown` renders recorded observations as
  Markdown with linked provision source URLs, blockquoted verbatim quotes, rejected
  alternatives, effects and affected definitions (#3).
- `lexcore guide` shows `--corpus DIR` before the command (`lexcore [--corpus DIR] verify`), where
  the CLI accepts it, and lists it under a new `global_options` key (#127).
- `lexcore mcp` rejects `true`/`false` for integer arguments, and `search_provisions` declares
  and enforces its maximum `limit` of 100 instead of capping silently (#129).
- Register: New Zealand (`register/nz.yml`), added beyond the G20 scope on the owner's decision
  and placed in Phase 2 next to Australia, conditional on a PCO API key.
- The CLI and MCP command honour `LEXCORE_CORPUS` before a working-directory corpus (#122).
- `lexcore show --json` exits `1` when a provision's text no longer matches its pinned sha256,
  the same as the text output (#121).
- `lexcore mcp` exposes `FORMALISATION.md`, `SEMANTICS.md` and per-module
  observation reports as read-only MCP resources (#84).
- Container provisions (an article whose text is in its paragraphs) no longer carry the
  empty-string hash (#100). They are marked `"container": true` and their `sha256` is derived from
  their children's ids and hashes (SEMANTICS.md, "Container provisions"), so a pin on one moves when
  a paragraph changes; `lexcore verify` rejects `sha256("")` on any other row with stored text, and
  a marker on a container has `"span": null` (it covers the whole container) instead of `[0, 0]`.
- `lexcore export --jsonl` writes stored provisions as JSON Lines in id order, with `--filter` on
  `doc`, `id` and slash-separated `path` (#112).
- Lean toolchain `v4.37.0`, read by CI from `lean-toolchain`.
- Lean toolchain `v4.37.1` and doc-gen4 `v4.37.1`; the daily bump workflow now waits for the
  doc-gen4 tag, also moves `docbuild/lean-toolchain`, and names the failing step in its issue (#93).
- Corpus and formalisations for more jurisdictions (see the README and `register/`).
- `lexcore mcp`, a read-only MCP server, and a plugin for Claude Code and Codex.
- `lexcore check-imports`; API docs built with doc-gen4 in `docbuild/`.
- The fetcher streams each response and stops past a size limit (1 GiB by default, after gzip
  is decoded; `LEXCORE_INGEST_MAX_BYTES` or `Fetcher(max_bytes=...)`) (#92).
- legislation.gov.uk: a response with only the metadata and a `<?largeData?>` note, as served for
  FSMA 2000 s21 on 2026-12-18, raises `TextWithheld` (a `FetchError` that quotes the site's note)
  instead of `LookupError: no provisions found` (#95).

## 0.1.0

First version, extracted from carveout in December 2026 (not tagged).

- Corpus of verbatim provisions pinned by sha256 (UK, EU, US), with `corpus/MANIFEST.json`
  recording each document's licence, attribution, `as_of` and `checked_at`.
- Lean package `Lexcore`: three-valued conditions, defeasible rules and pack verdicts with their
  generic theorems; provisions and observations as Lean data; formalisations of FSMA 2000 s21
  and Rule 144.
- Python package and CLI: `verify`, `list`, `show`, `fetch`, `gen-lean`, `registry`,
  `observations`, `guide`; weekly source-drift check.
- Lean toolchain `v4.36.0`.
