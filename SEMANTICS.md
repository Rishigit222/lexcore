# lexcore semantics

This file is the contract between the corpus, the Python tools and the Lean package. The Lean
transcription is `Lexcore/Core.lean`, and its generic theorems are in `Lexcore/Theorems.lean`
and `Lexcore/Lits.lean`. Change this file deliberately, and update the code and the proofs when
you do.

## Corpus provision (one JSONL line)

```json
{
  "id": "ecfr:17-CFR-240.15l-1(a)(2)(ii)",       // stable, human-readable, source-prefixed
  "source": "ecfr",                                 // ecfr | fca-handbook | legislation-uk | eurlex | uscode | ...
  "doc": "17 CFR 240.15l-1",                        // parent document
  "path": ["240.15l-1", "(a)", "(2)", "(ii)"],      // hierarchy within doc
  "kind": "rule",                                   // rule | guidance | evidential | definition | recital | other
  "heading": "Regulation Best Interest",
  "text": "verbatim text of this provision only",
  "sha256": "hex of UTF-8 text after whitespace normalisation: Python re.sub(r\"\\s+\", \" \", text).strip()  (Unicode \\s)",
  "source_url": "https://...",
  "as_of": "2026-12-01",                            // version/point-in-time of the source
  "retrieved_at": "2026-12-14T10:00:00Z",
  "licence": "public-domain | OGL-3.0 | EUR-Lex-reuse | FCA-copyright-check | ...",
  "store_text": true,                               // false when the licence doesn't allow redistribution:
                                                    //   then text is "" in the committed file and is fetched at build time
  "exception_markers": [                            // detected carve-outs; every one must be handled by rules citing this provision
    {"marker_id": "m1", "kind": "unless", "span": [120, 188], "text": "unless the firm ...",
     "refs": ["ecfr:17-CFR-240.15l-1(b)"]}        // resolved cross-references, if any
  ],
  "refs": ["..."],                                  // all cross-references found in the text
  "container": true                                 // only on container rows (see below); absent otherwise
}
```

### Container provisions

Some rows have no text of their own: an article, regulation or section whose text sits in its
numbered children (`eurlex:32024R1689:art12`, `legislation-uk:uksi/2005/1529/article/12`). Such a
row is marked `"container": true`, has `"text": ""`, and has at least one child. A row's
*children* are the rows of the same document whose nearest ancestor row (the row whose `path` is
the longest proper prefix of theirs) is that row.

A container's `sha256` is not a text hash. It is derived from its direct children, in document
order:

```
sha256( "lexcore-container/1\n" + concat( child.id + " " + child.sha256 + "\n"  for each child ) )
```

A child that is itself a container contributes its own derived hash, so any change to the text of
any descendant, and any child added, removed or re-ordered, changes the container's hash. A pin on a
container therefore moves when its paragraphs change. The `lexcore-container/1` prefix keeps a
derived hash apart from any text hash. The rule is implemented once, in `lexcore.hashing`
(`container_sha256`, `derived_hashes`), and is the same whether or not the document's text is
redistributed (children keep their hashes when their text is withheld).

`sha256("")` (`e3b0c442...b855`) pins nothing. `lexcore verify` rejects it on every row whose text
is redistributed: a row with no text must be marked as a container, and a container must carry its
derived hash.

A marker on a container (in practice an `exemption` from the container's heading, such as an
article of the UK Financial Promotion Order 2005 headed as an exemption) covers the container as a
whole, that is all of its children. It has `"span": null` and `"text": ""` rather than a
zero-width span over no text. Its `marker_id` is unchanged, so references to it stay valid.

Marker `kind` is one of: `unless`, `except`, `does_not_apply`, `other_than`, `subject_to`,
`notwithstanding`, `provided_that`, `save_where`, `exemption`, `cross_ref_exception`
("except as provided in paragraph (c)"), and the detector-v2 kinds:

- `derogation`: "by way of derogation from".
- `without_prejudice`: "without prejudice to", "shall not affect".
- `transitional`: date-bound or grandfathering text: "before/until/on or after <date>", "shall apply
  from <date>", "may continue to".
- `reasonable_belief`: "reasonably believes", "believes on reasonable grounds", "knows or ought to
  know".
- `member_state_option`: "Member States may" followed by exempt/derogate/waive/not to ….

`exemption` is emitted once at the provision that owns an exemption heading (such as an article of the
UK Financial Promotion Order 2005), on provisions whose own text grants or disapplies, and on items
under an excluding lead-in. Other paragraphs of the same provision do not inherit it.

Optional per-document fields (recorded in the manifest): `lang` (BCP 47, default `en`),
`authoritative` (default `true`; `false` for a translation) and `translation_of` (the
document a translation renders). See FORMALISATION.md, "Translations".

## Manifest

`corpus/MANIFEST.json`, schema `lexcore-corpus-manifest/1` (readers also accept the earlier name
`carveout-corpus-manifest/1`). One entry per corpus file: `path`, `source`, `doc`, `as_of`
(version at source), `checked_at` (last date the pinned text was confirmed identical to the
source, or `null`), `licence`, `store_text`, `attribution`, `lang`, `authoritative`, the
provision and marker counts, and `content_digest` (sha256 of the lines `"<id> <sha256>"` in
file order; a container contributes its derived hash). Everything except `checked_at` is derived from the file; `lexcore verify` checks
it.

The top-level `corpus_digest` is one value for the text of the whole corpus, to record which
corpus a decision was made against. It is the sha256 of the UTF-8 lines
`"<path> <content_digest>"`, one per document, sorted by code point and joined with `\n`, with no
newline at the end. It needs no lexcore to recompute:

```sh
jq -j '[.docs[] | "\(.path) \(.content_digest)"] | sort | join("\n")' corpus/MANIFEST.json | sha256sum
```

It changes when a document is added, removed or renamed, or when a provision's id, hash or
position changes. It does not change with the code, or with the other manifest fields, such as
`checked_at`, `as_of` and `licence`. `lexcore verify` recomputes it and fails if it does not match.

## Rules, exceptions and conditions

A rule has an `applies` condition (A), a `violated` condition (V) and exceptions. Each exception
has a status: `encoded` (with a `when` condition), `marked` (known, not yet encoded; optional
`when`) or `excluded` (deliberately out of scope, with a reason). A pack is a list of rules
with an optional `scope` condition and a `require_approved` flag. Rule status is `draft`,
`reviewed` or `approved`.

Condition grammar (as data; in Lean it is `Lexcore.Cond`): a fact name (bool), `{not: C}`, `{all: [C...]}`, `{any: [C...]}`,
`{eq: [fact, value]}`, `{in: [fact, [values]]}`, `{ge|gt|le|lt: [fact, number]}` (numeric facts:
integers only, money as integer minor units), `{ref: name}` (a named condition) and
`{pack: [pack-id, verdict]}` (delegation).

Delegation `{pack: [P, v]}` is true when pack P's verdict on the same input is v. An `escalate`
(or absent) sub-verdict makes it `unknown`, and so does its negation.

## Semantics (every implementation and the Lean model must agree exactly)

Three-valued Kleene logic over facts; an absent fact is `unknown`.

For each rule:
- `A` = applies, `V` = violated, `E_i` = each exception's value:
  - `encoded`: value of `when`;
  - `marked`: `when ∧ unknown` if it has a `when` (so `no` if `when` is `no`, else `unknown`);
    `unknown` if it has none;
  - `excluded`: `no` (ignored at runtime, listed in reports).
- `fires = A ∧ V ∧ ¬(E_1 ∨ … ∨ E_n)` (Kleene).
- `fires = yes` → finding of kind `violation`; `unknown` → finding of kind `escalate`, listing the
  unknown facts, the marked exceptions and the delegated packs (`escalated_packs`) that caused it
  (the unknown facts include those of a marked exception's `when`); `no` → no finding.

Pack verdict:
- any `violation` finding from an `approved` rule → `violation`;
- otherwise any `escalate` finding → `escalate`;
- otherwise, when `require_approved` (default true): any non-approved rule whose `applies` is not
  definitely `no` → `escalate` (listed as `unapproved_rules`). A draft rule that merely didn't fire
  can't vouch for compliance;
- otherwise `compliant`.
- Pack scope (`scope: C`, a condition) is evaluated first: `no` → `not_applicable`;
  `unknown` → `escalate` ("scope unknown"); `yes` → evaluate the rules as above.

`not_applicable` is a fourth pack-level answer, used only when scope is definitely `no`. An API must make it
impossible to read `not_applicable` as `compliant`.

## Checks for consumers (numbered L1-L6)

1. Every `exception_markers` entry of every provision a rule cites *anywhere* (its own `cites`
   and every exception's `cites`, i.e. `rule.all_cites()`) is listed in some exception's
   `handles` for that rule, or in the `handles` of a fact the rule uses. Every marker of every
   `scope_cites` provision is in some `scope_handles` entry or in the `handles` of a fact the
   scope uses.
2. Every `cites` entry (rule, exception, scope, fact) resolves to a corpus provision; every fact
   used is declared, every enum value exists; every `handles` entry names a marker of a provision
   cited by the same rule/exception (scope handles: `scope_cites`; fact handles: the fact's
   `cites`). Delegation: delegated packs load, are lint-clean, acyclic, and agree on shared fact
   types. Warnings: an unused shared exception; `{pack: [P, escalate]}`.
3. Stale: a rule's recorded `cited_sha256` (written on review) differs from the current corpus hash.
   The rule then drops to `draft` until re-reviewed.
4. `marked` and `excluded` exceptions and every `scope_handles` entry have a non-empty `reason`;
   `encoded` exceptions have `when`; a fact with `cites`/`handles` has a `doc`.
5. Scenario files pass: expected verdict and finding set match.
6. Warning only: a condition that is constant in two-valued logic (a tautology or contradiction
   such as `R ∨ ¬R`) but `unknown` under Kleene logic when its facts are unknown, so it escalates
   spuriously. Checked on compound sub-conditions (innermost first; delegation atoms are
   skipped), and, for a rule without marked exceptions, on `A ∧ V ∧ ¬(E_1 ∨ … ∨ E_n)` over its
   encoded exceptions (a rule that can never fire in two-valued logic). Bounded: at most 4096
   two-valued assignments; int facts range over the constants they are compared with, ±1.
