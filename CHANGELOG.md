# Changelog

All notable changes to lexcore. Versions follow semver; before 1.0 a Lean toolchain or corpus
change is a minor bump and a fix to an observation's text is a patch (see
[CONTRIBUTING.md](CONTRIBUTING.md#versions-tags-and-the-changelog)). The version is shared by the
Lake package, the Python package and the agent plugin. Release tags are `v0.x.y`.

## Unreleased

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
