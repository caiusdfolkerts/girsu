# Checking name correspondences

Run from the repository root with the same databases and archive used for the build.

```sh
python3 -m names.validation.cdl --db ../girsu-names.sqlite3 --lexical ../girsu-lexical.sqlite3 --resources ../resources --examples
python3 -m names.validation.spelling --lexical ../girsu-lexical.sqlite3
python3 -m names.validation.accounting --db ../girsu-names.sqlite3 --lexical ../girsu-lexical.sqlite3
python3 -m names.validation.retrieval --db ../girsu-names.sqlite3 --lexical ../girsu-lexical.sqlite3
```

## Search checks

`retrieval` takes each supported row and groups it by display label,
local writing and, where available, whole authority entry. It also
reads the corresponding glossary forms directly. It runs each distinct
query through the same filters as `search`, checking the returned IDs
in both views. The default view gives the following results.

| Filter | Queries | Required results recovered | Additional results |
|---|---:|---:|---:|
| Exact authority | 8,973 | 108,352 | 0 |
| Exact normalized label | 9,394 | 110,943 | 0 |
| Label with expansion | 9,394 | 110,943 | 5,415 |
| Written form with expansion | 12,654 | 110,943 | 478,867 |
| Written form with expansion and class | 12,015 | 108,352 | 469,265 |
| Published form with expansion and class | 16,746 | 893,785 | 2,342 |

These are sums over queries. Each occurrence may be returned under
several spellings. Additional results include inflected forms and
homonyms. See the [house example](../../docs/NAME_INSTITUTIONS.md)
for a spelling shared between two entries. There are 2,591 institutional
sequences with separate constituent authorities and no single headword.
The checks on whole authorities and classes exclude those sequences.

## Source concordance

`cdl` reopens the raw project JSON, reconstructing lemma and phrase links independently of the vocabulary importer. It uses Girsu's tokenization and transliteration keys. For **every supported row**, including supplementary text spans and both record layers, it checks the exact record-bound witness, position, spelling, raw lemma fields or PSU title and links, and returned citation form or component sequence. A discrepancy fails the command. This tests the transmission of ORACC's annotation. It cannot certify its interpretation or automatically exclude a mistaken alignment between repeated identical passages.

Counts group rows by category and method. `line` means the complete numbered line agrees after encoding, mark and word-boundary normalization. `edited` means some part differs. `+neighbor` means at least one immediately adjacent numbered line also agrees. A different edition can preserve the target word while changing its surroundings. With `--examples`, the smallest SHA-256 rank of source, line, token start and method group selects one occurrence per nonempty context group for comparison.

Of 110,946 checked rows across both views, 106,869 have a matching complete line. For 728 rows neither the complete line nor either immediate neighbor matches. This last group merits particular attention when comparing editions. For example, P210009 line 22 has a gap written `[...]` in the witness and `x` in the export before `kur-ba`. The words of the name itself agree. The contextual sample covers 36 combinations of method and line agreement.

| Category and method | Traced to original and annotation | Complete line agrees | Neither line nor neighbor agrees |
|---|---:|---:|---:|
| Person, word | 85,390 | 82,167 | 617 |
| Place, word | 13,541 | 13,140 | 41 |
| Place, phrase | 2,539 | 2,503 | 4 |
| Institution, TN mention | 93 | 87 | 1 |
| Institution, additional TN | 338 | 332 | 1 |
| Institution, common noun | 786 | 732 | 11 |
| Institution, phrase | 285 | 284 | 0 |
| Institution, sequence in a mention | 2,587 | 2,518 | 13 |
| Institution, additional house sequence | 4 | 4 | 0 |
| Deity, word | 5,383 | 5,102 | 40 |

For the rows in the last column, `edited_without_neighbor` compares the position of the selected spelling among its repetitions within each document. Keep word boundaries as written in each edition and use the shared transliteration key. A spelling can occur once in each edition, occupy the same position in equal-length lists of occurrences, have a different count or fall in a different position. With `--examples`, `order_differences` gives the reference and the pair [occurrence number, frequency] on each side for the last two groups. Deleted and damaged tokens can affect counts. This check flags passages for examination without changing any reading.

Of those 728 occurrences, 534 have a unique spelling in both texts and
172 have the same frequency and ordinal position. The remaining 22 have
different frequencies. None has equal frequency with a different ordinal
position.

The reverse inventory starts from all PN, RN, AN, FN, GN, QN, SN, WN, DN and TN analyses in the bound lexical database. Each is counted once in the default view. It records the strongest use as a supported whole reading, a component of a supported expression, an open reading or outside the names index, in that order. A component can carry its own disagreement even when the phrase has direct support. Whole phrases have their own row. The word rows distinguish unmarked exact alignments, marked exact alignments, splits or joins, edition conflicts, loss and unmatched words. Coverage here measures representation, including unresolved tags. In this release all 110,740 unmarked exact words appear in the names index, including 104,477 as a supported whole and 2,483 as components of supported expressions. The other 3,780 unmarked words and all 13,622 marked exact words occur in open readings.

The index omits 340 of 3,948 geographical phrase analyses, 45 of 369
split or joined words, 1,202 of 3,492 edition conflicts, all 3,940 lost
words and all 732 unaligned words. The vocabulary layer retains these
annotations. An external reference alone cannot supply a local span.

The `accounting` check reads current records in both views, independently counts the expected paths per kind and verifies that each stored path points to the named mention and entry in that record. See [accounting context](../../docs/NAME_CONTEXT.md) for what the roles mean.

## Masked passage checks

[The frozen judgments](review.tsv) give source spans, external word
references, citation forms, tags and assessments. The corpus test
`test_masked_passage_reviews` replays them by source, owner and position.
Batch letters identify separate model reviewers. Each received the complete
Girsu witness, the target span, its existing category where applicable,
and the complete raw ePSD2 word and phrase annotations for the text. The
proposed alignment, normalization, status and other reviews were withheld.
This tests transfer from one edition to the other. The reviewers were
using the same published annotations, without independent philological
adjudication.

Batches A–D cover 128 different Ur III texts under 1,000 characters in
the Girsu witness. To include every method, the draw used separate
quotas from the pre-update index on vocabulary revision `f0b11d7`.
Within each quota, take the lowest SHA-256 ranks of
`girsu-names-review-1|pool|source|line|start|end|owner`, skipping texts
already drawn and using `-` for no owner. The review was fixed before
rechecking the same passages after the vocabulary layout changes.

| Supported reading | Mention checks | Additional span checks |
|---|---:|---:|
| PN or RN | 18 | 4 |
| Geographical word | 22 | 4 |
| Geographical phrase | 8 | 4 |
| Temple name | 6 | 4 |
| Institutional common noun | 8 | 0 |
| Institutional phrase | 8 | 0 |
| Institutional sequence | 12 | 4 |
| Divine name | 6 | 4 |

The other 16 are controls, two marked targets and two class conflicts
per category. Batch E separately checks the 22 occurrences in six
longer texts where the baseline's local context and spelling counts
differed. All 150 assessments, cited words, citation forms and classes
agreed on that draw. For example, P113582.101.4 has the separate word
`da-ba`, while .29.3 and .50.3 have `dumu-da-ba`. In P100955 the
phrase citation form differs from its member reading. Preserve both.
This deliberately mixed sample cannot estimate population accuracy.

A second blinded comparison covered all 47 changed results across
23 texts after the vocabulary layer handled differences in face order
and line division. The 33 newly supported results agreed on word
references, citation form and class. Of the 14 held back, seven were
also judged conflicts, five were judged open and two had matching
constituents. For example, P205489 m6 has readings on two external
lines. The DN in m8 has support on its own. The complete institutional
expression remains a candidate.

## Manual word-class comparison

The additional comparison uses the [MTAAC Gold Corpus](https://github.com/cdli-gh/mtaac_gold_corpus/tree/66e0643efd230401210e27db353ebb6d7228b1bb) at the vocabulary revision. Require one unmarked word on each side, an exact match to the same source, line and token in Girsu, a nonempty segmentation and a manual class in `morph/to_dict`. Compare the first field of XPOSTAG (before any case suffix) with the ePSD2 part of speech. The manual segmentation and word reference remain visible in `mtaac_manual`. Projected analyses from `morph/external` have no vote. Neither of these streams supplies a new QPN headword.

| ePSD2 class | Comparable | Same class |
|---|---:|---:|
| Personal and royal (PN, RN) | 208 | 192 |
| Geographical (FN, GN, SN, WN) | 57 | 50 |
| Temple (TN) | 3 | 0 |
| Divine (DN) | 23 | 19 |

These are all 291 comparable ePSD2 name words, including conflicts, candidates and phrase constituents. The three TN cases all have `kar-zi-da` in a year name. No AN or QN occurs in this comparison. The report additionally lists 13 common nouns (N) for which MTAAC alone proposed a name class. These 13 were selected by disagreement and are outside the table. The comparison measures class agreement on a small overlapping selection. It does not evaluate spelling, a full phrase, a proposed site or a historical individual.

A different tag blocks support for a whole word or a sequence derived from individual words. A separately attested ORACC phrase retains its own analysis despite a component disagreement. For example, P100300 line 17 retains a complete field name while presenting both classifications of its second word. To inspect disagreements, search with `--status conflict` and check `readings[].mtaac_manual`. Use `report` for the breakdown by ePSD2 tag.

The [MTAAC contributors](https://github.com/cdli-gh/mtaac_gold_corpus/blob/66e0643efd230401210e27db353ebb6d7228b1bb/CONTRIBUTORS.txt) are Émilie Pagé-Perron, Ilya Khait, Lucas Reckling, Jinyan Wang, Bill Mcgrath, Heather D. Baker, Niko Schenk, Christian Chiarcos and Robert K. Englund. The dataset is CC0. For research use cite [Chiarcos et al. (2018), *Information* 9, 290](https://doi.org/10.3390/info9110290). The projected annotations in the lexical database also credit Gábor Zólyomi, Bálint Tanos and Szilvia Sövegjártó, [*The Electronic Text Corpus of Sumerian Royal Inscriptions*](https://oracc.museum.upenn.edu/etcsri/), 2008–, Eötvös Loránd University, Budapest, with Steve Tinney.

## What would spelling alone recover?

`spelling` hides the contextual annotation of each unmarked default-view Ur III mention with one whole, entry-linked ORACC reading. This includes disagreements with the Girsu category. It searches complete glossary spellings, using the same lexical key. It counts separate glossary entry IDs, retaining guide words and namespace distinctions. `ur3` uses the project's own glossaries. `combined` adds the master ePSD2 glossary. The candidate classes are PN/RN, AN/FN/GN/QN/SN/WN, DN and TN. For institutions this tests **only** temple-name retrieval, even where an institutional expression is actually a common noun.

`none`, `single` and `multiple` count class-compatible choices. `other_pos` counts mentions which also have at least one reading outside the requested class, even when no candidate fits. `includes_context_entry` tests whether any compatible choice matches the exact contextual entry ID. Its last, stricter counterpart also requires no outside class. Word and phrase results are separate. The glossaries include these tablets, so this is an in-sample test of ambiguity. No match is promoted by the test.

For example, the Ur III spelling `ab-ba-iri` can return Ab.ba.iri[00]PN even though P108467 m13 is lemmatized as the phrase abba irik[official]N. For P110799 m2, `lu2-{d}nin-szubur-ka-ke4` returns Lu₂.nin.šubur.ka[00]PN, while the contextual reading is Luninšubur[0]PN.

### Masked retrieval in the bundled 18,409-record snapshot

These are Ur III-only results. “One choice” counts mentions with a single class-compatible entry. The final column further excludes spellings listed under other parts of speech and reports matches divided by the remaining mentions.

| Girsu category and ORACC unit | Tested | One choice | Exact matches among those | Matches with no other POS |
|---|---:|---:|---:|---:|
| Person, word | 82,332 | 77,203 | 74,852 | 71,343 / 71,351 |
| Person, phrase | 39 | 22 | 0 | 0 / 22 |
| Place, word | 7,339 | 4,962 | 4,943 | 4,925 / 4,925 |
| Place, phrase | 1,333 | 1,295 | 1,295 | 1,295 / 1,295 |
| Institution, word (TN lookup) | 1,239 | 94 | 92 | 90 / 90 |
| Institution, phrase (TN lookup) | 325 | 0 | 0 | — |
| Deity, word | 2,616 | 2,048 | 1,975 | 1,413 / 1,414 |


## Supplementary authority comparison

Use the original [automatic list](https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/output/UrIII-Names.csv) and [edited Drehem file](https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/edited/Ur%2003%20PD%20PNs.atf) at the cited revision. See [personal names](../../docs/NAME_PEOPLE.md) for attribution and limits on reuse. Save the raw files in the resources directory.

```sh
python3 -m names.validation.authority --db ../girsu-names.sqlite3 --lexical ../girsu-lexical.sqlite3 --automatic ../resources/UrIII-Names.csv --edited '../resources/Ur 03 PD PNs.atf'
```

This checks supported default-view mentions with a direct personal, geographical, divine or temple word. In the edited file, convert `c`, `sy` and `ty` to `š`, `ṣ` and `ṭ` following the [Veldhuis notebook](https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/UrIII_name-authority.ipynb). The automatic list already uses Unicode. Apply the same case-folded transliteration key as a spelling query. For each matching spelling, take the set of published citation form and class pairs. Count a missing spelling, several possible pairs and an unparsed or absent label separately. A unique pair is compared first by class, then by exact citation form. The lists leave the guide word blank.

The fractions give exact agreements divided by occurrences with one parseable pair. The two lists have different overlaps with Girsu.

| Direct word | Supported mentions | Automatic | Edited Drehem |
|---|---:|---:|---:|
| Personal or royal | 78,339 | 10,813 / 52,383 | 24,046 / 40,419 |
| Geographical | 5,567 | 2,722 / 4,342 | 2,714 / 3,129 |
| Temple | 93 | 0 / 55 | 1 / 1 |
| Divine | 2,209 | 287 / 1,440 | 1,036 / 1,190 |

This comparison counts labels as printed, including those with comments expressing doubt. Frequent words carry more weight. Differences in orthography and editorial conventions contribute to disagreement. All 55 overlapping temple words in the automatic file have a different class. The edited file concerns a different archive and overlaps just one temple occurrence. Neither list resolves a reading.
