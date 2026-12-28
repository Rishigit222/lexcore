---
name: lexcore-cite
description: Look up and quote a financial-regulation provision verbatim from lexcore, with its id, sha256, version date and source. Use when asked what a regulation, section, article or rule says (for example FSMA s21, MiCA, Rule 144, Regulation D), when quoting or citing legal text, or when checking that a quote matches the law.
---

# Cite a provision verbatim, with its hash

lexcore pins every provision to its verbatim source text and the sha256 of that text. A citation
is only as good as that pin, so quote from the tool output, never from memory.

## Steps

1. **Find the id.** If the user gave an exact id (`legislation-uk:ukpga/2000/8/section/21(3)`),
   use it. Otherwise call `search_provisions` with a few distinctive words, filtered by
   `jurisdiction` (`gb`, `eu`, `us`, ...) or `source` when known. If nothing matches, say the
   provision is not in the corpus and call `coverage_summary` to show what is; do not quote it
   from elsewhere as if it were pinned.
2. **Fetch it.** Call `get_provision` with the id. If it returns an error with nearest ids, pick
   the right one or ask.
3. **Check the pin.** `sha256_verified` must be `true`. If it is `false`, stop and report a
   corrupted corpus. If it is `null` the text is withheld under its licence (`store_text` is
   false): cite the id, hash and `source_url` only, and never reproduce the text from anywhere
   else.
4. **Complete an opening clause.** Many provisions are an opening clause whose paragraphs are
   stored as separate provisions: FSMA s21(1) ends "communicate an invitation or inducement to"
   and continues in `...21(1)(a)` and `...21(1)(b)`. If `text` ends without closing punctuation
   (`.`, `;`, `)` and the like), or ends with "—", ":" or "if", call `get_provision` on each id in
   `children` (in that order, recursing if a child is itself an opening clause) and quote them
   together before drawing any conclusion. A `container` (empty `text`) works the same way: its
   text is in its `children`. Never call the text truncated, cut off or in need of re-importing
   without checking the children first. If `children` is empty and the text still ends
   mid-sentence, say so and give the `source_url`; only `sha256_verified: false` means the corpus
   copy is damaged.
5. **Quote.** Copy `text` exactly, in a quote block. Quote the smallest unit that answers the
   question; fetch sub-provisions (`...21(2)(a)`) rather than trimming text yourself. When you
   quote an opening clause with its paragraphs, keep each one's id with its text.
6. **Cite.** Under the quote give: id, `sha256`, `as_of` (the version date of the text),
   `source_url`, and `licence` / `attribution`. Optionally call `drift_status` and add when the
   document was last confirmed against its source (`checked_at`). For an opening clause quoted
   with its paragraphs, cite every id and its `sha256`.
7. **Context, if asked.** `exception_markers` lists the exceptions and provisos the text contains;
   `cited_by` lists the Lean formalisations and observations resting on it. For how lexcore reads
   the provision, call `list_observations` with `provision` and summarise the `interpretation`,
   naming each observation `id`.

## Format

```text
> In the case of a communication originating outside the United Kingdom, subsection (1) applies
> only if the communication is capable of having an effect in the United Kingdom.

legislation-uk:ukpga/2000/8/section/21(3)
sha256 e45adcda6376975cbae854827e6b22a0449691a6b7b778be3aef63f28bd212d2, as of <as_of>
<source_url> (<licence>)
```

For an opening clause, quote it and each paragraph in turn, each with its own id and hash:

```text
> A person (“A”) must not, in the course of business, communicate an invitation or inducement to

legislation-uk:ukpga/2000/8/section/21(1), sha256 <sha256>

> engage in investment activity , or

legislation-uk:ukpga/2000/8/section/21(1)(a), sha256 <sha256>

> to engage in claims management activity.

legislation-uk:ukpga/2000/8/section/21(1)(b), sha256 <sha256>
as of <as_of>, <source_url> (<licence>)
```

## Rules

- Never say a provision's text is truncated or broken because it ends mid-sentence: fetch its
  `children` first (step 4).
- Never type legal text or a hash yourself, and never "fix" a quote's punctuation or spelling.
- Paraphrase only outside the quote block, and label it as a paraphrase.
- An observation is lexcore's reading of the text, not the law and not legal advice. Say so when
  you rely on one, and say that no module has had legal review unless it says otherwise.
