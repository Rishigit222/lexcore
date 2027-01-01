# Changelog

All notable changes to lexcore. Versions follow semver; before 1.0 a Lean toolchain or corpus
change is a minor bump and a fix to an observation's text is a patch (see
[CONTRIBUTING.md](CONTRIBUTING.md#versions-tags-and-the-changelog)). The version is shared by the
Lake package, the Python package and the agent plugin. Release tags are `v0.x.y`.

## Unreleased

- Report export write failures with the output path instead of a traceback.

- Add `lexcore eval <module> --facts facts.json`: a general evaluator that runs any
  formalisation's pack on a JSON facts file through the shared `Lexcore.Eval` module, printing
  the pack, verdict, per-rule results and `unknown_facts` as JSON (or `--text`), with exit
  codes 0 compliant or not applicable, 1 violation, 2 input error, 3 escalate.
  `scripts/EvalMiFID2Art16_7.lean` is now a thin wrapper over the same code path, and
  `docs/integrations/facts-eval.md` documents the command (#193).
- Add a skill-triggering eval for the Claude Code plugin: `evals/skill-triggering/prompts.jsonl`
  (10 prompts per skill, 10 negatives), `scripts/eval_skill_triggering.py` (headless `claude -p`
  runs with the plugin loaded; records the `Skill` call and the MCP tools used) and the
  committed `results.jsonl` and `RESULTS.md` — each skill 10/10, no negative prompt loads a
  skill. `lexcore-formalise`'s description now names the regimes and worked examples, which
  fixed the two prompts that missed before (8/10) (#82).
- Read part-level appendices in the eCFR connector and document their IDs in `SEMANTICS.md` (#171).
- Formalise MiFID II Article 16(7) recording, notification, telephone-service, private-equipment,
  durable-medium, client-access and retention duties in `Lexcore/EU/MiFID2/Art16_7.lean`, with
  observations and a JSON facts-file evaluator documented in
  [`docs/integrations/mifid2-art16-7.md`](docs/integrations/mifid2-art16-7.md) (#188).
- Add the read-only MCP tool `verify_refs`, which checks `lexcore-ref/1` references and returns
  the same report as `lexcore verify-ref --json` because it uses the same code. `llms.txt` now
  lists `verify-ref` in the CLI commands (#111).
- Register four EU, UK and US recording and record-keeping sources for voicegate and refresh the coverage counts (#187).
- Add the `lexcore-ref/1` citation-reference schema (`schemas/lexcore-ref-1.json`) and
  `lexcore verify-ref`, which reports each stored reference as `ok`, `changed`, `unknown` or
  `malformed` and exits `0`, `1` or `2` (`2` takes precedence over `1`). Unknown fields are
  ignored; consumer fields should use an `x_` prefix. Documented in SEMANTICS.md and
  `lexcore guide` (#111).
- Split the Lake build into `LexcoreCore` (semantics, provision and observation modules)
  and `LexcoreCorpus` (generated corpus and jurisdiction formalisations). `Lexcore` keeps
  its existing umbrella imports for one release; downstream projects should migrate to
  the core or corpus modules they need. See the
  [library layout](docs/ecosystem/lake-reservoir.md#library-layout-for-downstream-users) (#59).
- Add a reproducible identifier crosswalk between lexcore's 37 pinned 17 CFR sections
  and lean-us-law. The [report](docs/ecosystem/lean-us-law-crosswalk.md) and
  [full JSON mapping](docs/ecosystem/lean-us-law-crosswalk.json) record section ids,
  lean-us-law statuses and subdivision paths, and mark source hashes as unavailable
  from lean-us-law (#78).
- Verify all 938 pinned 17 CFR provision hashes against official eCFR versioner XML.
  All reproduce at lexcore's `as_of` dates; 937 match the 2026-12-03 edition and
  40.11's section root differs at that earlier edition. See the
  [hash report](docs/ecosystem/lean-us-law-hashes.md) and
  [JSON](docs/ecosystem/lean-us-law-hashes.json) (#78).
- Add a nested `lint/` package using Batteries' `runLinter`, wired into CI, and enable core
  `linter.missingDocs` for `Lexcore` with explicit legacy-module exemptions. The root
  `lakefile.toml` remains dependency-free (#63).
- Add an independent Lean kernel-replay CI job using `lean-action` with `--wfail`, axiom audit,
  `leanchecker` and `nanoda`. It fails if `nanoda` stops reporting success (#61).
- Pin EU MAR (Regulation (EU) No 596/2014, CELEX 32014R0596) through the eurlex connector:
  633 provisions, consolidated 2026-06-05 (#106).

- Record the core-only runtime dependency decision as
  [ADR 0001](docs/adr/0001-no-runtime-dependencies.md), with a CI guard that rejects a root
  Lake `[[require]]` while leaving nested tooling packages exempt (#58).
- Add the read-only MCP tool `diff_versions`: two kept versions of one provision (both texts,
  hashes, `as_of` dates and a unified diff), reporting explicitly when only one version is
  kept and never returning withheld (`store_text: false`) text (#83).
- Add a weekly, advisory Lean release-candidate canary that builds against the newest `-rcN`
  newer than the pinned stable toolchain, and skips cleanly when none is available (#81).
- Generated corpus `Provision` docstrings now lead with the citation, source URL and `sha256`,
  followed by the provision's verbatim text for searchable API documentation (#64).
- Keep numbered paragraphs under their own unnumbered eCFR definitions when numbering
  restarts, as in 17 CFR 40.1 (#166).

- Pin 14 CFTC sections from 17 CFR Parts 38 and 40 for designated contract markets and
  product review, including event contracts. Section 40.1 now has separate IDs for all eight
  definitions. Add both parts to the US register. Part 38 Appendix C remains unpinned (#115).

- Close the remaining `check_marker_coverage` gaps: mark the MiCA Art 89(4) knowledge condition as a
  scope observation and the Rule 15c3-5 (f) Commission exemption as a carve-out observation (#85).
- Formalise MiCA Title VI (Arts 89, 91 and 92: insider dealing, market manipulation, prevention and
  detection) in `Lexcore/EU/MiCA/TitleVI.lean` and SEC Rule 15c3-5 (market access risk controls) in
  `Lexcore/US/CFR17/Rule15c3_5.lean`, with observations (#108).
- Rule 15c3-5: split the (d) direct-control requirement into the (c)(1) and (c)(2) controls, so
  the (d)(1) allocation is an exception to the (c)(2) controls only; add `allocation_does_not_excuse_c1`.
- Pin MiFID II Art 17 (CELEX 32014L0065) and Commission Delegated Regulation (EU) 2017/589
  (RTS 6 on algorithmic trading, CELEX 32017R0589) from the EUR-Lex connector, and add the
  `eu-mifid2-rts6` register entry (#107).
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
- `llms.txt`, README and AGENTS.md: the command list and the layout blocks name every command,
  formalisation, module and script (#148).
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
