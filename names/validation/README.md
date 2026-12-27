# Checking name correspondences

Run from the checkout root using the same databases and archives as the
[build](../../docs/NAMES.md). The release's `validation.json` includes
the complete counts by status, method, view, category and origin. The
tables here summarize different questions. Only the first asks whether
a label is present. None measures historical identity.

```sh
db=../girsu-names.sqlite3
lex=../girsu-name-sources.sqlite3
res=../resources
validate_names() {
  module=$1
  shift
  python3 -m "names.validation.$module" --db "$db" --lexical "$lex" "$@"
}
validate_names cdl --resources "$res" --examples
validate_names cdl --resources "$res" --tsv > ../coverage.tsv
validate_names master --resources "$res" --examples
validate_names agreements --resources "$res"
validate_names accounting
validate_names retrieval
validate_names transfer
validate_names places
validate_names reviews
python3 -m names.validation.spelling --lexical "$lex"
```

In `coverage.tsv` the first eight counts partition default-view mentions
and additional spans by status. `reported` is a subset of candidates.
`traced_union` counts supported rows in either view once. The next three
columns partition those rows by line agreement. The two final agreement
counts use only the selected `reviewed` cases. A zero sample gives no
decision evidence for that method.

## Coverage and changes

The denominators include damaged and withheld mentions in all 18,409
current sources. See [names](../../docs/NAMES.md) for the level and
status breakdown. Compare the same Girsu mention by source, view and
record pointer, independently of the numerical IDs in each build.

| Category | Earlier supported | Added | Reopened | Now supported |
|---|---:|---:|---:|---:|
| Person | 78,339 | 3,060 | 60 | 81,339 |
| Place | 6,874 | 4,092 | 11 | 10,955 |
| Institution | 3,751 | 419 | 51 | 4,119 |
| Deity | 2,209 | 228 | 0 | 2,437 |

The earlier index was built at `a209685`. All mentions supported in
both builds have the same label. The largest geographical change is
the separate indexing of whole lexical descriptions and sequences,
including gardens and canals. The [place table](../../docs/NAME_PLACES.md)
reports the three levels separately. Reopened cases include additional
editorial marks within signs, contrary uses and published disagreements.

## Source concordance

`cdl` reopens the raw ORACC project JSON and reconstructs lemma and
multiword phrase (PSU) references independently of the vocabulary
importer. It uses the existing tokenizer and transliteration keys.
For **every supported occurrence** in both views, it checks the original
witness, position, spelling, lemma fields or PSU title and links, and the
returned citation form or component sequence. It checks 10,376 marked
readings separately. For the 260 accepted sign variants, `agreements`
also checks the two spellings, explicit form and sense membership, the
second witness, sign equations and 30 paired PSUs against the archives.
See [source details](../../docs/NAME_EDITIONS.md).

The following counts include additional textual spans and count a shared
row once. A complete line agrees after encoding, mark and word-boundary
normalization. A neighbor is an immediately adjacent numbered line.
A different sign reading necessarily changes the line. The returned
labels passed the source checks in every row. Comparing the larger
passage separately helps detect potential mistakes among repetitions.

| Category | Traced occurrences | Complete line agrees | Neither line nor neighbor agrees |
|---|---:|---:|---:|
| Person | 85,483 | 82,182 | 627 |
| Place | 19,222 | 18,665 | 58 |
| Institution | 4,774 | 4,575 | 33 |
| Deity | 5,525 | 5,143 | 45 |
| Total | 115,004 | 110,565 | 763 |

The `by_method` results split these rows into 34 groups, including exact
words, alternate word boundaries, explicit inflected bases, sign
variants, whole phrases, sequences and calendar expressions.
The 99 examples use the smallest SHA-256 rank within each combination
of method and line agreement. For the 763 rows in the final column, 559
have a unique spelling in both texts, 182 have the same frequency and
ordinal position and 22 have different counts. All 22 are in the first
masked review. For example, P113582.101.4 has the separate word `da-ba`,
while .29.3 and .50.3 have `dumu-da-ba`.

The reverse inventory counts each name analysis in the default vocabulary
once by its strongest use. The 112,182 unmarked exact words all occur in
the index. Of these, 104,679 have a supported whole analysis, 3,575 occur
in supported expressions and 3,928 remain open. All 13,865 marked exact
words remain open. The names layer omits 313 of 3,981 phrase analyses,
45 of 377 split or joined words, 1,260 of 3,778 conflicting words, the
4,054 lost words and the 770 unaligned words. The vocabulary retains
the external annotations. A local span must have evidence.

## Search and accounting checks

`retrieval` groups occurrences by label, writing, entry, component,
reference and cited rendering. It tests the public filters in both
views. These are sums over distinct queries in the default view.
Spelling expansion can return more occurrences, including homonyms.
All required results were recovered.

| Filter | Queries | Required results | Additional results |
|---|---:|---:|---:|
| Whole authority | 8,767 | 109,629 | 0 |
| Exact supported label | 9,992 | 115,000 | 0 |
| Label with expansion | 9,992 | 115,000 | 5,655 |
| Writing with expansion | 13,424 | 115,000 | 480,814 |
| Published form and class | 16,712 | 917,766 | 3,577 |
| Component and class including marked | 2,225 | 19,744 | 45,781 |

`accounting` reads each current record in both views and verifies paths,
their exact pointers, place evidence and qualifications against the
original. This checks connectivity. See [accounting](../../docs/NAME_CONTEXT.md).
The [masked reviews](REVIEWS.md) use frozen model readings of selected
passages. The transcription agreed in 350/350, the decision in 337/350.
The review includes difficult cases, changes and controls. It cannot
estimate accuracy in the whole population.

## Hiding the whole annotation

`places` hides 1,316 supported geographical phrases and tries to recover
their labels from the annotated words. With the manual-class veto it
abstains 20 times. The citation string agrees in 1,291 of 1,296 attempts.
The other five are all granaries. For P116766 m2 the member gives
`Tir.gaba.gid₂.da` where the AN has `Tir.du₈.gid₂.da`. This checks
string recovery on known phrases, using the same editorial source.
It provides no new geographical class for a sequence.

`transfer` hides one tablet at a time. It tests 93,187 personal
mentions with one aligned Ur III word, including non-person analyses.
A single personal entry among exact, supported matches elsewhere agrees
in 79,258 of 81,627 attempts. Requiring two other tablets and excluding
competing aligned words leaves 73,874 matches in 73,887 attempts. Five
remaining discrepancies involve another class and eight another entry.
The spelling comparisons therefore remain suggestions. The output
lists all 13 references and the competing IDs.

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
| Person, word | 83,421 | 78,219 | 75,839 | 72,264 / 72,272 |
| Person, phrase | 40 | 22 | 0 | 0 / 22 |
| Place, word | 7,396 | 4,996 | 4,977 | 4,959 / 4,959 |
| Place, phrase | 1,343 | 1,305 | 1,305 | 1,305 / 1,305 |
| Institution, word (TN lookup) | 1,262 | 95 | 93 | 91 / 91 |
| Institution, phrase (TN lookup) | 333 | 0 | 0 | — |
| Deity, word | 2,644 | 2,075 | 1,998 | 1,433 / 1,434 |


## Supplementary authority comparison

Use the original [automatic list](https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/output/UrIII-Names.csv) and [edited Drehem file](https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/edited/Ur%2003%20PD%20PNs.atf) at the cited revision. See [personal names](../../docs/NAME_PEOPLE.md) for attribution and limits on reuse. Save the raw files in the resources directory.

```sh
python3 -m names.validation.authority --db ../girsu-names.sqlite3 --lexical ../girsu-name-sources.sqlite3 --automatic ../resources/UrIII-Names.csv --edited '../resources/Ur 03 PD PNs.atf'
```

This checks supported default-view mentions with a direct personal, geographical, divine or temple word. In the edited file, convert `c`, `sy` and `ty` to `š`, `ṣ` and `ṭ` following the [Veldhuis notebook](https://github.com/niekveldhuis/UrIII-names/blob/6c297e34a6de8c123c873ae6072f272d35603b6b/UrIII_name-authority.ipynb). The automatic list already uses Unicode. Apply the same case-folded transliteration key as a spelling query. For each matching spelling, take the set of published citation form and class pairs. Count a missing spelling, several possible pairs and an unparsed or absent label separately. A unique pair is compared first by class, then by exact citation form. The lists leave the guide word blank.

The fractions give exact agreements divided by occurrences with one parseable pair. The two lists have different overlaps with Girsu.

| Direct word | Supported mentions | Automatic | Edited Drehem |
|---|---:|---:|---:|
| Personal or royal | 79,314 | 10,991 / 53,158 | 24,423 / 41,092 |
| Geographical | 5,600 | 2,750 / 4,379 | 2,737 / 3,155 |
| Temple | 98 | 0 / 56 | 1 / 1 |
| Divine | 2,233 | 293 / 1,461 | 1,052 / 1,208 |

This comparison counts labels as printed, including those with comments expressing doubt. Frequent words carry more weight. Differences in orthography and editorial conventions contribute to disagreement. All 56 overlapping temple words in the automatic file have a different class. The edited file concerns a different archive and overlaps just one temple occurrence. Neither list resolves a reading.

## Repeating the checks

These [translation controls](TRANSLATIONS.md) and [edition checks](../../docs/NAME_EDITIONS.md)
document the optional external inputs. The following commands use the
function at the start of this file. The first group needs only the
release. The next group expects private copies of the cited
[publications](../../docs/NAME_PASSAGES.md) and Poppler's `pdftotext`.
The validators check addresses and local evidence. They cannot verify
a proposed historical interpretation.

```sh
validate_names year_passages --archive "$res/epsd2-admin-ur3.zip"
validate_names temple_passages --archive "$res/epsd2-admin-ur3.zip"
validate_names cbt2
validate_names inventories
validate_names translations --published
validate_names translations --table names/basket.tsv

validate_names cbt2 --scan cbt2.pdf
validate_names inventories --catalogue cdli-2026-12-26.csv --itt2 itt2.pdf
validate_names gabbay gabbay.pdf bdtns-001905.html
validate_names notizia12 notizia2012.html
python3 -m names.validation.zanetti zanetti.pdf "$lex" "$db" names/zanetti*.tsv
python3 -m names.validation.greco greco2021.html "$lex" "$db" names/greco-labels.tsv names/greco.tsv
python3 -m names.validation.loans notizia2022.pdf "$lex" "$db" names/notizia22.tsv
python3 -m names.validation.alivernini alivernini.html "$lex" "$db" names/alivernini.tsv
```

Run the regression tests against the extended pair. Optional reference
files are described in [geographical names](../../docs/NAME_PLACES.md).
Without them a few identifier checks are skipped. The ordinary vocabulary
tests use the unextended edition inventory. To run the complete repository
suite together, build a second names index against the ordinary vocabulary
file, set both database variables to this pair and run
`python3 -m unittest discover -s tests -v`. The two tests specific to
the new edition links then skip.

```sh
export GIRSU_NAMES_DB="$db" GIRSU_LEXICAL_DB="$lex"
export GIRSU_ORACC_ZIP="$res/epsd2-admin-ur3.zip" GIRSU_ROYAL_RESOURCES="$res"
for pattern in 'test_name*.py' test_geography.py test_institutions.py test_place_sequences.py
do
  python3 -m unittest discover -s tests -p "$pattern" -v
done
```
