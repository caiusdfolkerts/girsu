# Administrative numbers and spelling comparisons

A written designation can be fully annotated for administrative purposes without a dictionary lemma for every token. A different question is whether two editions use compatible spellings. The index keeps both questions separate from the original lexical resolution.

## What the counts mean

The same 141,196 written item fields and 13,762 exact expressions underlie all rows. Counts include marked examples. Each expression needs at least one qualifying occurrence. Fields can cite the same physical text many times.

| Test | Fields | Expressions |
| --- | ---: | ---: |
| Complete lexical context, as before | 126,624 (89.68%) | 8,323 (60.48%) |
| Complete administrative annotation | 130,002 (92.07%) | 9,644 (70.08%) |
| Including whole fields supported by the two narrow editorial comparisons, for review | 131,663 (93.25%) | 9,910 (72.01%) |

These are nested counts. The last row includes **candidates**. It measures the reach of a review query. Neither a shared sign nor a second dictionary spelling establishes which reading is correct.

The [ORACC lemmatization primer](https://oracc.museum.upenn.edu/doc/help/lemmatising/primer/) prescribes `n` in administrative usage. The administrative row accepts the earlier complete lexical fields plus 3,378 additional designations. Each has a fully selected ORACC word with a citation form alongside one or more exact one-to-one `n` annotations without citation forms. For 3,193 the lexical words also match one-to-one. The other 185 have changed lexical word boundaries with complete sign agreement and a reading at every external word. A spelling that looks numeric supplies no evidence by itself. A bare tag retains its original POS and word reference without a new dictionary ID. A number with a dictionary entry stays as imported.

For example, all 119 `gu4 1(disz)` fields have a lexical word and a number tag. The 60 `tug2 guz-za 4(disz)-kam us2` fields include a segmented lexical match. In P317092 the bare tag for `3(diš)-kam` corresponds to two local tokens, so the administrative test withholds the field. Another 211 fields consist exclusively of number tags and remain separate. The index interprets no quantity, value or unit.

## Finding and inspecting evidence

Run from the repository root. Add `--marked` to include qualified or damaged matches. In Python the arguments are `completion=` and `route=`. A completion filter tests the entire field, including its marking. A route filter selects a particular reading and uses that reading's marking. Like all reading filters, `--lemma` by itself still searches unmarked context.

```sh
db=../girsu-lexical.sqlite3
python3 -m lexical --db "$db" search --kind item --completion administrative --marked --count field
python3 -m lexical --db "$db" search --kind item --completion number --lemma gud --limit 3
python3 -m lexical --db "$db" search --kind item --route saga --identifier o0011062 --limit 3
python3 -m lexical --db "$db" search --kind item --route prefix --lemma ušbar --scope whole --limit 3
python3 -m lexical --db "$db" search --kind item --route attested --identifier o0010541 --limit 3
python3 -m lexical --db "$db" inspect P100888 /entries/27/items/0/native_term_id
```

`completion` on a returned field records only the supplementary class. Null includes both ordinary contextual fields and fields without enough evidence. `--completion administrative` is a union filter covering `resolution=context`, `number` and `segmented_number`. The six supplementary classes below are mutually exclusive. Their counts overlap the original resolution categories, which remain unchanged.

| Supplement | Item fields | Requirement beyond lexical words |
| --- | ---: | --- |
| `number` | 3,193 | One-to-one word and numeral matches |
| `segmented_number` | 185 | At least one complete segmented lexical group, exact numeral tags |
| `number_only` | 211 | Only one-to-one number tags |
| `saga` | 979 | Specified Ur III quality spelling |
| `prefix` | 557 | Explicit prefixed semantic determinative on a noun |
| `combined` | 125 | Two or more of number, quality spelling and prefix |

Use `--route` for evidence at a particular position. These filters select existing hits and never promote them to context. `inspect` shows the underlying routes. The spelling comparisons remain disagreements. In particular, counting fields with a reading differs from counting fields supported in full.

* `number` selects a source `n` tag without a citation form, even inside a segmented group.
* `saga` follows [Englund, CDLN 2011/4](https://cdli.earth/articles/cdln/2011-4). Require the complete local `saga`, the Ur III written form `sag₁₀`, OGSL agreement on SIG₅, lemma `sag`, POS `V/i`, entry `o0037178` and sense `o0011062`. P106928 illustrates this comparison. P123132.18.4 has a different lemma. The spelling rule cannot decide a sense on its own.
* `prefix` checks the [ORACC grapheme description](https://oracc.museum.upenn.edu/ns/gdl/1.0/) at the exact word. A single prefixed sign must be explicitly semantic, match the separate local sign and precede the same complete body on an Ur III noun. Both this and `saga` require identical ORACC fragment and form. P100888 has `tug2 usz-bar` and `{tug₂}uš-bar`. A lone `tug2` cannot take the noun's reading. Postposed qualifications stay out. See the discussion of `zabar` in Englund.
* `group` compares all ordered signs across differing word boundaries or adjacent disagreements. Every changed reading must have one matching sign in the pinned [OGSL](https://oracc.museum.upenn.edu/ogsl/), applying the documented SIG₅ convention where relevant. The comparison uses written forms and requires complete groups with a single lemma per external word. The proof belongs to the group. In P109975 `gu4-tug2-gur10` corresponds to `gu₄ tug₂-saga₁₁`. Neither member describes the whole expression.
* `attested` requires both spellings in one sense's actual form list. It compares a complete local group, joining its words with hyphens, to one ORACC word. Local glossary IDs never cross projects. For the master dictionary both entry and sense OIDs must match, and both forms must be listed there. `inspect` returns the attesting sense and both form IDs. A match for `ninda` and `nindan` under the length sense leaves bread readings elsewhere intact.
* `aform` checks a one-to-one conflict against the actual CDL `aform` and requires that exact linked glossary form. For P107190.3.1 the witness and `aform` have `lugal-mu` while the written form is `lugal-gu₁₀`. The master attestation can therefore have a different external form ID from the source annotation.

The final three routes do not complete fields. For example, `SZIM` corresponds to both `šim` and `bappir₂` in different passages. Group similarity cannot choose between them.

## Audit

`report` includes `supplements`. Both inventories include the six supplementary counts. For a count of distinct expressions, count each inventory row once if any selected column is positive. Among the 513 expressions occurring in at least ten documents, 461 have a complete lexical example and 478 have a complete administrative example. Of the 4,118 expressions still outside the administrative measure, 3,494 occur in a single physical selection and 2,003 appear only in marked fields. These last groups overlap.

Four independent computational reviewers inspected [56 masked passages](validation/convention-review.csv), eight per route or class tested. The draw ranked distinct alignment groups by SHA-256 within each stratum, restricted the displayed pair to 3,200 characters and used each source once, excluding sources in the earlier blind, layout, multiline and visible review sheets. The number strata use item fields. The five spelling strata use all current field kinds. Reviewers saw both transcriptions, the selected Girsu words and no proposed counterpart, source ID, label of the test or sense. All 56 identified the same ORACC position. This checks placement in the presence of editorial differences. It gives no specialist judgment of meaning or corpus-wide accuracy estimate. Local physical lines start at one with zero-based half-open token ranges. External lines and inclusive word positions start at one.

Reproduce the sample in an empty folder with `mkdir -p ../review` and `PYTHONPATH=. python3 lexical/validation/convention_sample.py "$db" ../review`. The [release tests](../tests/test_lexical_conventions.py) also compare every position and passage digest with the frozen review.
