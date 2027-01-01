<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme/banner-dark.svg">
    <img src="docs/assets/readme/banner-light.svg" width="100%" alt="lexcore: financial regulation, word for word. Pinned to the official text, watched for changes, modelled in Lean. Covers the UK, EU, US, Canada, Australia, Hong Kong and Japan.">
  </picture>
</p>

<p align="center">
  <b>Ask your coding agent what a financial regulation says, word for word, and whether it has changed.</b>
</p>

<p align="center">
  <a href="#use-it-from-claude-code-or-codex">Use it from Claude Code or Codex</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#whats-in-it">What's in it</a> ·
  <a href="#status">Status</a> ·
  <a href="#quick-start">Quick start</a>
</p>

## What lexcore does for you

lexcore is a library of financial regulation that you can use from Claude Code or Codex.

- **It keeps the exact words of the law.** Each rule is copied from the official
  source, and the copy is fingerprinted (with a sha256 hash), so you can tell at once whether a
  quote is exact.
- **It checks for changes.** Every week it compares its copies with the official sources and
  opens an issue when the text has changed.
- **It models some rules precisely.** A few rules are written in Lean, a language that lets a
  computer check reasoning step by step. Each reading of the law comes with a written note (an
  **observation**) that says why it was read that way.

So when you ask "what does the law say, exactly, and has it changed?", your agent can answer
with the verbatim text, where it comes from, and how lexcore reads it. lexcore is not legal
advice, and no formalisation has had legal review yet (see [Status](#status)).

## Use it from Claude Code or Codex

The repository is also a plugin for Claude Code and Codex. It adds the read-only `lexcore mcp`
server (MCP is how agents call outside tools) and skills to cite a provision verbatim with its
hash, check that a formalisation covers every exception it cites, and write a formalisation.
Install lexcore with `uv tool install git+https://github.com/esploro-group/lexcore`, then:

```sh
claude plugin marketplace add esploro-group/lexcore && claude plugin install lexcore@lexcore
codex plugin marketplace add esploro-group/lexcore && codex plugin add lexcore@lexcore
```

Cursor, Gemini CLI and the details: [docs/integrations/agent-harnesses.md](docs/integrations/agent-harnesses.md).

Then ask in plain words, for example:

- "Does the UK ban on financial promotions apply to an ad that comes from outside the UK? Quote
  the law exactly."
- "What does MiCA say about who needs authorisation to provide crypto-asset services? Give me
  the article text and its hash."
- "Which readings did lexcore choose for the UK financial promotion rule, and what alternatives
  did it reject?"
- "Does lexcore's model of Rule 144 account for every exception in the rule's text?"
- "When was the Hong Kong licensing requirement last checked against its official source?"

Here is the first of those, asked in a real session:

<p align="center">
  <img src="docs/assets/readme/session.svg" width="100%" alt="A real Claude Code session with the lexcore plugin. Asked whether the UK ban on financial promotions applies to an ad from outside the UK, Claude calls the lexcore-cite skill and the get_provision and list_observations tools, quotes FSMA 2000 section 21(3) verbatim with its id, verified sha256, version date and source, and gives lexcore's recorded reading, noting it has had no legal review.">
</p>

## How it works

```mermaid
flowchart TB
    src["Official sources"]
    corpus["Pinned corpus: verbatim text and sha256"]
    lean["Lean formalisations"]
    obs["Observations and theorems"]
    ans["Answers with citations: plugin, MCP, CLI"]
    drift["Weekly drift check"]
    src -->|"fetched and hashed"| corpus
    corpus -->|"pinned by hash"| lean
    lean --> obs
    corpus --> ans
    obs --> ans
    drift -.->|"re-fetch and compare"| src
    drift -.->|"issue when text changes"| corpus
```

1. Text comes only from official sources and is stored word for word, with a hash of each provision.
2. A formalisation cites the hash it read. If the source changes, the build fails until someone
   reviews the formalisation against the new text.
3. Agents and people read the corpus, the observations and the models through the plugin, the
   MCP server or the `lexcore` command line.

## What's in it

<p align="center">
  <img src="docs/assets/readme/coverage.svg" width="100%" alt="Coverage by jurisdiction, counted from the corpus manifest and the registry: documents, provisions, Lean modules and observations for the UK, EU, US, Canada, Australia, Hong Kong and Japan.">
</p>

lexcore is a library of financial regulation that people and tools can build on. Every provision
is pinned to its verbatim source text and the sha256 of that text. Formalisations in Lean 4 say
what the provisions mean, record each interpretive choice as a written **observation**, and come
with proofs.

It has two halves:

- **The corpus** (`corpus/`): verbatim provisions from primary sources, one JSONL file per
  document. Each document records its source licence and attribution in `corpus/MANIFEST.json`.
  The Python package `lexcore` reads, verifies and re-fetches it.
- **The Lean package** `Lexcore`: three-valued (strong Kleene) conditions, defeasible rules with
  exceptions, and pack verdicts, with their generic theorems (`Lexcore/Core.lean`,
  `Theorems.lean`, `Lits.lean`, `Audit.lean`). It also holds provisions as Lean data
  (`Provision.lean`, plus the generated `Lexcore/Corpus/`), observations (`Observation.lean`), and
  the formalisations (`Lexcore/<jurisdiction>/<instrument>/<section>.lean`).

The corpus covers the UK (FSMA 2000 s21, the Financial Promotion Order 2005 and the Money
Laundering Regulations 2017), the EU (MiCA, DORA, the AI Act, the AML Regulation 2024/1624 and
the Transfer of Funds Regulation 2023/1113) and the US (17 CFR: Rule 144, Regulation D,
Regulation S, Rule 15c3-5, Regulation Best Interest and others; 15 U.S.C. 77e and 77q,
Securities Act sections 5 and 17). The aim is
to cover as many G20 economies as possible. Beyond those three, the corpus pins Canadian federal
law (Bank Act s413, English and French) from the Department of Justice XML, Australian
Commonwealth law (Corporations Act 2001 s911A) from the Federal Register of Legislation,
Hong Kong law (Securities and Futures Ordinance s114, English and Chinese) from the Department of
Justice's open-data XML on DATA.GOV.HK, and Japanese law (Financial Instruments and Exchange Act
Arts. 29 and 33-2, in Japanese) from the e-Gov law API.

Formalisations so far:

- [`Lexcore/UK/FSMA/S21.lean`](Lexcore/UK/FSMA/S21.lean): the UK restriction on financial
  promotion and its exemption routes. This is the worked example that sets the pattern.
- [`Lexcore/US/CFR17/Rule144.lean`](Lexcore/US/CFR17/Rule144.lean): the Rule 144(b)(1) safe
  harbour for resales by non-affiliates (holding period and current public information).
- [`Lexcore/US/CFR17/Rule144Conditions.lean`](Lexcore/US/CFR17/Rule144Conditions.lean): every
  condition of the Rule 144 safe harbour ((c)-(i) and the Preliminary Note), for affiliates and
  non-affiliates, with proofs that it agrees with the (b)(1) model (`refines_b1`,
  `b1_available_clears`).
- [`Lexcore/UK/FPO/Investors.lean`](Lexcore/UK/FPO/Investors.lean): the Financial Promotion
  Order's high net worth and sophisticated investor exemptions (arts 48, 50 and 50A), added to
  the s21 rule, with a proof that they supply the s21 module's Treasury-order input.
- [`Lexcore/US/CFR17/Rule504.lean`](Lexcore/US/CFR17/Rule504.lean): the Rule 504 exemption
  (eligible issuers, the USD 10 million limit, bad actors, and the 502(a), (c) and (d)
  conditions with the 504(b)(1) state routes), with Rule 508 insignificant deviations.
- [`Lexcore/EU/MiCA/Art16.lean`](Lexcore/EU/MiCA/Art16.lean),
  [`Art59.lean`](Lexcore/EU/MiCA/Art59.lean) and [`Art67.lean`](Lexcore/EU/MiCA/Art67.lean):
  MiCA's restriction on offering asset-referenced tokens, the crypto-asset service provider
  authorisation requirement, and CASP prudential minimums (Annex IV classes and the overheads
  test), with the Art 143 transitional regimes.
- [`Lexcore/EU/MiFID2/Art16_7.lean`](Lexcore/EU/MiFID2/Art16_7.lean): MiFID II Article 16(7)
  recording, notification, telephone-service, private-equipment, durable-medium, client-access
  and retention duties, with a [JSON facts-file evaluator](docs/integrations/mifid2-art16-7.md).
- [`Lexcore/EU/AIAct/Art6.lean`](Lexcore/EU/AIAct/Art6.lean): AI Act high-risk classification
  for Annex III point 5(b)-(c) (creditworthiness and insurance pricing) with the Art 6(3)
  derogation and its profiling limit.
- [`Lexcore/CA/BankAct/S413.lean`](Lexcore/CA/BankAct/S413.lean): the Canadian Bank Act's
  restriction on deposit taking (s413(1)) and its three permitted routes, read from the English
  and French texts (both authoritative, both pinned).
- [`Lexcore/AU/CorpAct/S911A.lean`](Lexcore/AU/CorpAct/S911A.lean): the Australian financial
  services licence requirement (Corporations Act 2001 s911A(1)) with its exemptions and their
  limits (s911A(2), (4), (4A)).
- [`Lexcore/HK/SFO/S114.lean`](Lexcore/HK/SFO/S114.lean): the Hong Kong restrictions on carrying
  on a business in a regulated activity (SFO s114(1)) and on performing regulated functions
  (s114(3)), with the exempt classes of s114(2), (4), (5) and (6).
- [`Lexcore/JP/FIEA/Art29.lean`](Lexcore/JP/FIEA/Art29.lean): the Japanese registration
  requirement for financial instruments business (FIEA Art. 29), read from the Japanese text;
  other routes such as Art. 33-2 registration escalate.

> **Not legal advice.** A formalisation is a reading of legal text. Its observations record the
> choices behind that reading. No module has had legal review unless it says so.

## Status

lexcore is pre-1.0 and was extracted from carveout in December 2026.

- **Coverage is still partial.** The corpus covers seven jurisdictions (UK, EU, US, Canada,
  Australia, Hong Kong and Japan), but only for selected documents, and only the formalisations
  listed above exist. The [register](register/README.md) lists the sources planned for the other
  G20 economies, Singapore, the UAE and New Zealand, and what blocks each one (often the reuse
  licence).
- **No legal review yet.** The S21 and Rule 144 readings have not been reviewed by a lawyer
  ([#13](https://github.com/esploro-group/lexcore/issues/13)).
- **The Lean API may change** before 1.0, including the module layout and the toolchain version.

## Guarantees

| guarantee | how it is enforced |
|---|---|
| Corpus texts are verbatim and unchanged | `lexcore verify` re-hashes every provision (sha256 of the whitespace-normalised UTF-8 text; for a container row with no text of its own, a hash derived from its children) and every manifest entry (CI) |
| Licences are respected | each document records `licence`, `attribution` and `store_text`; text whose licence does not allow redistribution is never committed (`verify` fails if it is) |
| A formalisation cites only pinned provisions | each module pins its citations with literal hashes, and `decide` proves them equal to the generated corpus; re-pinning the corpus breaks `lake build` until the module is reviewed (CI tests this) |
| Observations quote the law, not a paraphrase | `lexcore registry --check` checks that every quote appears verbatim in its provision and that every observation hash matches (CI) |
| Proofs are proofs | no `sorry`, `admit`, `native_decide` or extra axioms. `scripts/AuditAxioms.lean` checks that every theorem depends only on `propext`, `Classical.choice` and `Quot.sound` (CI) |
| Fail-closed semantics | unknown facts are `unknown`, never a default. The generic theorems prove that learning facts never changes a definite verdict, and that `compliant` needs a definite basis |
| Generated files are current | `lexcore gen-lean --check` and the registry export are re-run in CI and must match the committed files |

## Quick start

You need [uv](https://docs.astral.sh/uv/) for the Python side and
[elan](https://github.com/leanprover/elan) for Lean; elan installs the toolchain pinned in
`lean-toolchain` on first use.

```sh
git clone https://github.com/esploro-group/lexcore && cd lexcore
uv sync --all-extras
uv run lexcore verify                       # re-hash the corpus against the manifest
uv run lexcore list                         # documents, versions, last source check, licences
uv run lexcore show "legislation-uk:ukpga/2000/8/section/21(3)"
uv run lexcore observations Lexcore.UK      # the written observations
lake build                                  # Lean (toolchain in lean-toolchain; no mathlib)
```

What `lexcore verify` and `lexcore show` print, run at the commit that made this image:

<p align="center">
  <img src="docs/assets/readme/terminal.svg" width="100%" alt="Real terminal output. lexcore verify reports 40 documents and 12,160 provisions verified (11,501 re-hashed and 659 containers hashed from their children). lexcore show prints FSMA 2000 s21(3) with its version date, licence, verified sha256, source URL, Lean name, carve-out markers, and the formalisation and observation that cite it.">
</p>

`lexcore guide --json` prints the CLI contract for coding agents; see [AGENTS.md](AGENTS.md).

## Use it from a Lean project

lexcore is a Lake package with no dependencies beyond Lean core (no mathlib). Add it to your
`lakefile.toml`, use the same toolchain as lexcore's `lean-toolchain`, and import the modules you
need; Lake builds only what you import.

```toml
[[require]]
name = "lexcore"
git = "https://github.com/esploro-group/lexcore"
rev = "main"
```

```lean
import Lexcore.UK.FSMA.S21

#observations Lexcore.UK.FSMA.S21   -- prints the module's observations while it elaborates
```

### Lean toolchain

A project that requires lexcore must build with the same Lean toolchain as lexcore's
`lean-toolchain`:

| lexcore | Lean toolchain |
|---|---|
| `main` (0.1.0) | `leanprover/lean4:v4.37.1` |

lexcore follows each stable Lean release, usually within a week. A toolchain bump forces every
consumer onto the new toolchain, so it is a breaking change: before 1.0 it gets a minor version
bump (see [CHANGELOG.md](CHANGELOG.md)).

There are no tagged releases yet, so pin `rev` to a commit if you need a fixed corpus. Rule
packs built on the semantics in `Lexcore/Core.lean` live in
[carveout](https://github.com/esploro-group/carveout), which vendors a checksummed snapshot of
lexcore.

## How to cite a provision

Every corpus provision is a generated Lean definition. Its name comes from the provision's place
in its document. `lexcore show <id>` prints it:

```
legislation-uk:ukpga/2000/8/section/21(2)(a)
  -> Lexcore.Corpus.LegislationUK.Ukpga_2000_8_s21.s21_2_a
```

A formalisation imports the document module, pins each provision it relies on with the hash it
read, and proves the pins:

```lean
import Lexcore.Observation
import Lexcore.Corpus.LegislationUK.Ukpga_2000_8_s21

open Lexcore Lexcore.Corpus.LegislationUK

@[citations] def citations : List Pin := [
  pin Ukpga_2000_8_s21.s21_2_a "426264ec69d83d46beb753772101a1805af1de11dbb19670dc45ca009daf4f94"]

theorem citations_pinned : allPinned citations = true := by decide
```

If the source text changes and the corpus is re-pinned, the generated hash changes, this `decide`
fails, and the library does not build until someone reviews the formalisation against the new
text.

From Python:

```python
from lexcore import Corpus, default_corpus_dir, text_sha256
from lexcore.registry import load_corpus

c = load_corpus(default_corpus_dir())
p = c.get("legislation-uk:ukpga/2000/8/section/21(3)")
assert text_sha256(p.text) == p.sha256
```

**Used by [shadowdesk](https://github.com/esploro-group/shadowdesk).** `shadowdesk kb pin-lexcore` runs `lexcore show ID --json` and stores the provision id and its `lexcore-sha256` hash as a draft item in the desk's knowledge base, so trade decisions can cite the exact text. It refuses article-level container ids and stores the verbatim text only when lexcore's `store_text` allows it.

## How to read an observation

An observation sits next to the code it explains. It records one interpretive choice:

```lean
@[observation] def obsTerritorial : Observation where
  id := "uk.fsma.s21.territorial-limit"
  kind := .scope
  provision := Ukpga_2000_8_s21.s21_3
  sha256 := "e45adcda6376975cbae854827e6b22a0449691a6b7b778be3aef63f28bd212d2"
  quote := "In the case of a communication originating outside the United Kingdom, subsection (1) applies only if the communication is capable of having an effect in the United Kingdom."
  interpretation := "s21(3) limits when s21(1) applies ... It is part of `applies`, not an exception."
  alternatives := [{ reading := "Model s21(3) as an exemption ...", rejectedBecause := "The text says s21(1) \"applies only if\" ..." }]
  effect := "`applies` requires: not `originatesOutsideUK`, or `capableOfEffectInUK`."
  affects := [``originatesOutsideUK, ``capableOfEffectInUK, ``applies]
```

Read it in this order:

1. **kind**: what sort of choice it is. One of `ambiguity`, `carve-out`, `cross-reference`,
   `definition-dependency`, `discretion`, `temporal`, `scope` or `translation`.
2. **quote** and **provision**: the exact words the choice rests on, and where they are. The hash
   says which version of the text was read.
3. **interpretation**: the reading the model adopts.
4. **alternatives**: the other readings that were considered, and why each was rejected.
5. **effect** and **affects**: what the choice changes in the model, and which Lean definitions it
   shapes.

To print them, use `#observations Lexcore.UK.FSMA.S21` in Lean, or
`lexcore observations Lexcore.UK.FSMA.S21` without a Lean toolchain (this reads the committed
`index/registry.json`). [FORMALISATION.md](FORMALISATION.md) says when an observation is required.

## Keeping the corpus up to date

Every manifest document carries two dates. `as_of` is the version date of the text at its source.
`checked_at` is the last date the pinned text was confirmed identical to the source.

- **Weekly drift check.** `.github/workflows/drift.yml` runs every Monday, and can also be started
  by hand. It runs `lexcore fetch` for every document, re-hashes the text and compares it with the
  pinned hashes. Each document that changed gets one issue labelled `source-drift`. The issue
  lists the changed provisions with a short text diff, and the Lean modules and observations that
  cite them. A source that refuses the check (HTTP 403 or 429, a bot challenge, robots.txt) is
  not counted as drift. It goes into one `source-check` issue, to be checked by hand. The job uses
  only the workflow's `GITHUB_TOKEN`, with `issues: write`. It is rate-limited, retries with
  back-off, and respects robots.txt. It stops reading any response whose body passes 1 GiB,
  counted after gzip is decoded; set `LEXCORE_INGEST_MAX_BYTES` to change the limit.
- **Nothing is re-pinned automatically.** To re-pin, re-ingest the document
  (`python -m lexcore.ingest <source> <doc>`) in a pull request. Review the diff, update every
  formalisation and observation that cites a changed provision (the build fails until you do),
  and get the pull request reviewed.
- **Recording checks.** `lexcore fetch --all --record` writes today's date into `checked_at` for
  every document found unchanged. Maintainers commit that at least monthly.
  `lexcore list --stale --days 30` lists documents not confirmed within 30 days.

## Layout

```
corpus/                     verbatim provisions (JSONL) and MANIFEST.json (schema lexcore-corpus-manifest/1)
src/lexcore/                Python: corpus model, hashing, verify, drift, Lean generator, CLI
src/lexcore/ingest/         source connectors (legislation.gov.uk, EUR-Lex, eCFR, ...), segmenter,
                            carve-out marker detector, polite HTTP fetcher
Lexcore/Core.lean ...       semantics: Core, Theorems, Lits, Audit (generic proofs)
Lexcore/Provision.lean      provisions as Lean data; pins
Lexcore/Observation.lean    observations, @[observation], @[citations], #observations
Lexcore/Corpus/             GENERATED from the manifest (lexcore gen-lean)
Lexcore/UK/FSMA/S21.lean    worked formalisation (FSMA 2000 s21)
Lexcore/UK/FPO/Investors.lean  Financial Promotion Order arts 48, 50 and 50A, investor exemptions
Lexcore/US/CFR17/Rule144.lean  Rule 144(b)(1) safe harbour
Lexcore/US/CFR17/Rule144Conditions.lean  Rule 144, every condition (c)-(i)
Lexcore/US/CFR17/Rule504.lean  Rule 504, exemption for offerings up to $10,000,000
Lexcore/US/CFR17/Rule15c3_5.lean  SEC Rule 15c3-5, market access risk controls
Lexcore/EU/MiCA/Art16.lean  MiCA Art. 16, who may offer an asset-referenced token
Lexcore/EU/MiCA/Art59.lean  MiCA Art. 59, who may provide crypto-asset services
Lexcore/EU/MiCA/Art67.lean  MiCA Art. 67, prudential safeguards
Lexcore/EU/MiCA/TitleVI.lean  MiCA Arts 89, 91 and 92, market abuse in crypto-assets
Lexcore/EU/AIAct/Art6.lean  AI Act Art. 6(2)-(3), high-risk AI in credit and insurance
Lexcore/CA/BankAct/S413.lean  Bank Act s413, restriction on deposit taking (Canada)
Lexcore/AU/CorpAct/S911A.lean  Corporations Act 2001 s911A, AFS licence requirement (Australia)
Lexcore/HK/SFO/S114.lean  Securities and Futures Ordinance s114, licensing requirement (Hong Kong)
Lexcore/JP/FIEA/Art29.lean  Financial Instruments and Exchange Act Art. 29, registration (Japan)
index/registry.json         GENERATED citations and observations per module (lexcore registry --export)
scripts/                    ExportRegistry.lean, AuditAxioms.lean, drift_issues.py,
                            check_plugin.py, lean_rc.py, readme_assets.py
SEMANTICS.md                corpus format and rule semantics (the contract)
FORMALISATION.md            style guide for formalisations
```

## Contributing

Corrections to a formalisation or an observation, citing the provision text, are the most valuable
contribution, and you don't need to know Lean to report one. See [CONTRIBUTING.md](CONTRIBUTING.md),
the issues labelled `good first issue`, and the [Code of Conduct](CODE_OF_CONDUCT.md). Report
security issues privately as described in [SECURITY.md](SECURITY.md).

Related projects: [carveout](https://github.com/esploro-group/carveout) (fail-closed rule packs
whose decisions the Lean kernel checks, built on lexcore) and
[regulog](https://github.com/esploro-group/regulog) (compliance checks inside agent frameworks,
which can use carveout packs). [regllm](https://github.com/esploro-group/regllm) turns regulation
text into fine-tuning and test data for language models; `regllm --source lexcore` reads lexcore's
pinned corpus and refuses any provision whose text no longer matches its hash
([regllm#31](https://github.com/esploro-group/regllm/issues/31)).

```mermaid
flowchart LR
    lexcore["lexcore: pinned regulation text and Lean readings"]
    carveout["carveout: fail-closed rule packs, decisions checked by the Lean kernel"]
    regulog["regulog: compliance checks inside agent frameworks"]
    regllm["regllm: fine-tuning and test data from regulation text"]
    lexcore -->|"semantics and corpus"| carveout
    carveout -->|"rule packs"| regulog
    lexcore -->|"pinned corpus"| regllm
```

<!-- contributors:start -->
## Contributors

Thank you to everyone who has contributed:

<a href="https://github.com/haseemajaz" title="haseemajaz"><img src="https://github.com/haseemajaz.png?size=96" width="48" height="48" alt="haseemajaz"></a> <a href="https://github.com/suirindo" title="suirindo"><img src="https://github.com/suirindo.png?size=96" width="48" height="48" alt="suirindo"></a><a href="https://github.com/techkayacodes" title="techkayacodes"><img src="https://github.com/techkayacodes.png?size=96" width="48" height="48" alt="techkayacodes"></a><a href="https://github.com/NeonKern3l" title="NeonKern3l"><img src="https://github.com/NeonKern3l.png?size=96" width="48" height="48" alt="NeonKern3l"></a><a href="https://github.com/Rishigit222" title="Rishigit222"><img src="https://github.com/Rishigit222.png?size=96" width="48" height="48" alt="Rishigit222"></a><a href="https://github.com/jishnu1202" title="jishnu1202"><img src="https://github.com/jishnu1202.png?size=96" width="48" height="48" alt="jishnu1202"></a><a href="https://github.com/yonyonyong-web" title="yonyonyong-web"><img src="https://github.com/yonyonyong-web.png?size=96" width="48" height="48" alt="yonyonyong-web"></a><a href="https://github.com/AnkitPandit120" title="AnkitPandit120"><img src="https://github.com/AnkitPandit120.png?size=96" width="48" height="48" alt="AnkitPandit120"></a><a href="https://github.com/ayeshha-ak" title="ayeshha-ak"><img src="https://github.com/ayeshha-ak.png?size=96" width="48" height="48" alt="ayeshha-ak"></a><a href="https://github.com/Aaryanvyas" title="Aaryanvyas"><img src="https://github.com/Aaryanvyas.png?size=96" width="48" height="48" alt="Aaryanvyas"></a><a href="https://github.com/pizzaeaterman10" title="pizzaeaterman10"><img src="https://github.com/pizzaeaterman10.png?size=96" width="48" height="48" alt="pizzaeaterman10"></a><a href="https://github.com/ayush12102004" title="ayush12102004"><img src="https://github.com/ayush12102004.png?size=96" width="48" height="48" alt="ayush12102004"></a><a href="https://github.com/6kCraze" title="6kCraze"><img src="https://github.com/6kCraze.png?size=96" width="48" height="48" alt="6kCraze"></a><a href="https://github.com/KaranDev316" title="KaranDev316"><img src="https://github.com/KaranDev316.png?size=96" width="48" height="48" alt="KaranDev316"></a> <a href="https://github.com/Disha-01-alt" title="Disha-01-alt"><img src="https://github.com/Disha-01-alt.png?size=96" width="48" height="48" alt="Disha-01-alt"></a><a href="https://github.com/JoseFernandoMunguiaZertuche" title="JoseFernandoMunguiaZertuche"><img src="https://github.com/JoseFernandoMunguiaZertuche.png?size=96" width="48" height="48" alt="JoseFernandoMunguiaZertuche"></a><a href="https://github.com/shivasync0" title="shivasync0"><img src="https://github.com/shivasync0.png?size=96" width="48" height="48" alt="shivasync0"></a><a href="https://github.com/humoge7502" title="humoge7502"><img src="https://github.com/humoge7502.png?size=96" width="48" height="48" alt="humoge7502"></a><a href="https://github.com/zhuzihao0912-ui" title="zhuzihao0912-ui"><img src="https://github.com/zhuzihao0912-ui.png?size=96" width="48" height="48" alt="zhuzihao0912-ui"></a><a href="https://github.com/paridagourav-sys" title="paridagourav-sys"><img src="https://github.com/paridagourav-sys.png?size=96" width="48" height="48" alt="paridagourav-sys"></a><a href="https://github.com/devkappiushon" title="devkappiushon"><img src="https://github.com/devkappiushon.png?size=96" width="48" height="48" alt="devkappiushon"></a><a href="https://github.com/alvarotechdev" title="alvarotechdev"><img src="https://github.com/alvarotechdev.png?size=96" width="48" height="48" alt="alvarotechdev"></a><a href="https://github.com/CerealNose" title="CerealNose"><img src="https://github.com/CerealNose.png?size=96" width="48" height="48" alt="CerealNose"></a><a href="https://github.com/thisgitbelongtoyash" title="thisgitbelongtoyash"><img src="https://github.com/thisgitbelongtoyash.png?size=96" width="48" height="48" alt="thisgitbelongtoyash"></a>

Want to join them? Pick a [good first issue](https://github.com/esploro-group/lexcore/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22+no%3Aassignee), comment to claim it, and see [CONTRIBUTING.md](CONTRIBUTING.md).
Your merged work also counts toward **[Esploro talent](https://github.com/esploro-group/talent)**, the hub where organisations find and hire people who have shipped esploro-group projects.
<!-- contributors:end -->

## Licence

The code is licensed under Apache-2.0 (see [LICENSE](LICENSE)). The corpus texts are not: each
keeps its source licence, which is recorded per document in `corpus/MANIFEST.json`. See
[NOTICE](NOTICE).
