# Institutional expressions

In [P204404, obverse 3](https://cdli.earth/artifacts/204404) the source
reads `e2 ur-dun-ta`. Girsu has one institution mention. The
[ePSD2 Ur III](https://oracc.museum.upenn.edu/epsd2/admin/ur3/hub.html)
annotations at `P204404.5.1` and `.2` give `e[house]N` and `Ur.DUN[00]PN`.
The searchable sequence is `e Ur.DUN`. The final `-ta` stays in the source
and the ORACC analysis preserves the morphology.

In [P205975, obverse 4](https://cdli.earth/artifacts/205975) Girsu splits
the same construction into `m4` and `m5`. Support for the additional
expression requires an exact match on both words and a
`nominal_association` from the name to the institution. The builder
checks the citation and both endpoints in
the canonical and default readings. Inspecting the result retains the
separate mentions and their accounting paths.

[Palmiro Notizia, *How to “Institutionalize” a Household in Ur III Ĝirsu/Lagaš:
The Case of the House of Ur-DUN*, JCS 71 (2019), 11–34](https://doi.org/10.1086/703851) supplies
the English search label. [BDTNS 038828](https://bdtns.cesga.es/038828)
credits his edition of P204404 on p. 27, no. 3. For P205975,
[BDTNS 054648](https://bdtns.cesga.es/054648) credits his collation on
p. 28 and numbers the expression line 5, where CDLI has line 4.
The note on no. 6, obverse 4–5, cites PPAC 5, 578 as a parallel.
The index marks this as a comparison. It leaves the identity of the
estate and its owner open. Use the [search function](NAMES.md).

```sh
girsu_names search --category institution --name 'House of Ur-DUN' --count
girsu_names search --category institution --component Ur.DUN --status all --source P113407
girsu_names search --category institution --pos TN --reference george --limit 3
girsu_names search --source P204468 --category institution --component Ur.DUN --status candidate
girsu_names search --reference notizia --category institution --status all --count
girsu_names search --reference year --category institution --count
```

The second query also finds longer expressions such as
`e2-udu e2 ur-dun-sze3` in P113407. An occurrence inside a longer
expression has its own bounds. Summing the two results can count the
same writing twice.

The spelling search `--name 'e2 ur-dun'` expands each word through its
glossary entries. It retrieves 67 supported sequences. Besides the 66
with `--normalized 'e Ur.DUN'`, it finds P205852 m5, written
`e2 ur-szul`. At [P205852.24.5](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P205852#P205852.24.5)
the annotation is Urduna[0]PN. This entry lists both `ur-dun` and
`ur-šul`. The English search label selects only the 66. Use
`--spelling 'e2 ur-dun'` to limit the writing itself.

## Evidence and limits

- The [Ur III temple glossary](https://oracc.museum.upenn.edu/epsd2/admin/ur3/cbd/qpn-x-temple/summaries.html)
  assigns `TN` to named temples. Compare `Eninnu[1]TN` at `P110142.7.5`
  with [George, *House Most High*](https://www.eisenbrauns.org/books/titles/978-0-931464-80-5.html),
  p. 134 no. 897 and p. 2 n. 3. A common expression of the form é + divine
  name keeps both annotations. It receives no inferred ceremonial name.
- A whole ORACC phrase takes precedence over a sequence of citation forms.
  P100955 keeps both the granary phrase `idub Tir.du₈.gid₂.da[1]AN` and
  its constituent `Tir.gaba.gid₂.da[00]FN`. For institutions, part 0
  represents the whole. Positive part numbers index the starting pieces
  of the constituents, counting from 1.
- Otherwise a supported sequence requires complete unmarked direct
  annotations in order and a temple name or a facility noun. The
  [guide-word check](../names/institutions.py) leaves isolated occupational
  terms to vocabulary. An unsupported spelling stays a candidate.
  Class or edition disagreement stays visible, as with `e2-sukkal` tagged
  PN in P102397. A shortened final token needs the same published
  base and explicit inflection. Disjoint pieces remain separate.
- Additional TNs can be supported inside institutional mentions and in
  year formulas. A date formula gives no participation in a transaction.
  A second search finds é followed by PN, RN, DN, TN or SN on the same
  line in both editions. Adjacency alone yields candidates. In 303
  documents, 311 additional sequences have a full match to a reviewed
  date, word offset, external year-name marking and catalogue year.
  These include 214 with Šara, 92 with Puzrišdagan and five with Šulgir.
  See [formula and passage checks](NAME_PASSAGES.md).
- Search labels can coincide. In `e Namhani` the second word is a PN in
  P380103 and a TN in P206425. Check the word reference, tag and glossary
  entry before grouping results.

## Comparisons with temple lists

[George's gazetteer in *House Most High*](https://www.academia.edu/105053982/House_Most_High_The_Temples_of_Ancient_Mesopotamia)
is organized by ceremonial name. See his discussion of inclusion and
multiple names at the start of Part Two. The [comparison table](../names/references.py)
uses full project headwords and cites catalogue numbers where legible
in the digitized text. A lookup points to readings for comparison.
It never transfers a location, owner, deity or building to a tablet.
For example, compare `Bagara[1]TN` and `Ebagara[1]TN` with no. 96,
which lists the initial house sign as optional, and `Dublamah[1]TN`
with nos. 203–205. Even a single writing can have several entries.
`E-igara[1]TN` has the spelling `e₂-i₃-gara₂`. Compare both nos. 499
and 500, the latter a dairy at Girsu.

[Babylonian Topographical Texts Online](https://oracc.museum.upenn.edu/btto/)
by Karen Radner, Jamie Novotny, Frauke Weiershäuser and Giulia Lentini
includes editions of texts published by George. Its [proper-name
glossary](https://oracc.museum.upenn.edu/btto/cbd/qpn/onebigfile.html)
of 16 April 2025 contains 542 TN entries. Searching the names below
locates the associated *House Most High* references. These cover a
subset of George's entries. For example, no. 99 for Girsu is absent
from BTTo's Ebabbar references. Inspection includes `compare_name`,
separate from occurrence annotations, and the BTTo term where checked.

| Ur III entry | BTTo comparison | George (1993) as cited by BTTo |
|---|---|---|
| Eanak[1]TN | Eanna, compare é-an-na | pp. 67–68 no. 75 |
| Ebabbar[1]TN, Ebabbara[1]TN | Ebabbar | pp. 70–71 nos. 97–98, 100 |
| Emah[2]TN | Emah | pp. 119–120 nos. 715, 718, 724–726 |
| Eninnu[1]TN | Eninnuanzubabbar, the extended form | p. 134 nos. 897–898 |
| Ezikalama[1]TN | Ezikalamma, compare é-zi-kalam-ma | p. 160 no. 1245 |

BTTo lists more than one sanctuary for both Ebabbar and Emah. The
references do not identify a building. The distinction between
settlement and temple also matters. In P100958 the same `kar-zi-da`
has TN in ePSD2 and SN in MTAAC. See [*Abu Tbeirah Excavations* 1,
§16.4.4](https://www.editricesapienza.it/sites/default/files/5885_Abu_Tbeirah_interno_eBook_OA.pdf#page=486)
on the use of Karzida and Ga’eš in year names. George, pp. 108–109,
lists more than one (é.)kar.zi.da. BTTo's Ekarzida is specifically
at Nippur, so no BTTo link is made here. All 230 supported Karzida
words carry the ePSD2 year-name flag. The disagreement in P100958
stays local to the annotated word. Elsewhere TN reports the ePSD2
classification alone.

The search filters distinguish `--reference george` for a complete
headword, `--reference george-passage` for a cited passage and
`--edition-scope temple_parallel --status all` for a separate royal
parallel. Two publications of the Šulgi 10 composite, Q000964.7.1,
give 92 comparisons for 46 candidates. They cannot settle each
administrative reading. For a direct disagreement, see P110327.9.2.
The noun `egula[prison]N` and the comparison with George no. 430
and Borrelli remain visible together.

## Release checks

The [author's copy](https://www.academia.edu/39755720/How_to_Institutionalize_a_Household_in_Ur_III_%C4%9Cirsu_Laga%C5%A1_The_Case_of_the_House_of_Ur_DUN)
gives 20 numbered editions in the appendix, pp. 26–34. The extracted
text has character encoding errors. The comparison uses the museum
numbers and the legible house and personal name sequences. It makes
no corrections to the local witnesses. The [appendix test](../tests/test_institutions.py)
matches all 18 BM numbers and both 1909.05 museum numbers to
the Ur III catalogue and checks the edition numbers independently.
In `inspect`, `edition_reference` with scope `document` cites the
tablet edition regardless of the status of the selected word.

Nineteen editions contain 20 instances of the house expression.
No. 1 has two. All 20 appear with both constituent annotations.
Sixteen have supported sequences. In nos. 11, 12, 15 and 20
(P204468, P203324, P205960 and P406355) Girsu gives the whole
expression as a place. Those four institutional candidates remain open.
No. 8 (P318609.28.2) has a PN after `nu-banda3` without the house noun.
It yields no institutional match for the expression. This checks an
edited selection of tablets, distinct from the corpus-wide spelling
count below.

The [dedicated temple glossary](https://oracc.museum.upenn.edu/epsd2/admin/ur3/cbd/qpn-x-temple/onebigfile.html)
has 97 distinct headwords. All occur among the 98 TN headwords in the
Ur III JSON export. The glossary covers all 40 distinct TN headwords on
ORACC words in this corpus. The XML and JSON entry identifiers differ
for all 97, so this check compares the complete headword including guide word
and class. The index retains the identifiers of the imported export.

Of 5,818 institution mentions, 4,119 have supported correspondences,
1,026 are candidates, 411 have conflicts and 262 remain unresolved.
The supported mentions include 98 TN words and 292 AN granary names,
938 lexical analyses and 2,791 sequences. The 1,693 additional spans
include 655 supported correspondences. Across both groups 438 supported
whole TN words have 22 distinct Ur III headwords. Eighteen headwords,
covering 434 occurrences, have references for comparison with George.
Use `girsu_names report` to separate methods and recalculate counts.

An independent scan of the witnesses found 100 adjacent, nondeleted
pairs of `e2` and an attested spelling of `Ur.DUN[00]PN` on a numbered
line in 99 source records. The index covers 66 as supported, 30 as
candidates and 4 as conflicts. The test compares the exact set of
supported occurrences with the English name query.
P202065 and P361969 preserve the discrepancy `ur-dun` / `ur-DUN`.
P205955 reads `e2 <<e2>> ur-dun`. Both surviving words have contextual
analyses in the place mention m1. The deletion interrupts the written
pair, so it remains outside this count. Use
`--source P205955 --owner m1 --status all --component Ur.DUN` to see it.
These figures measure retrieval of a spelling pattern. They give no
estimate of the number of people or estates.

Set `GIRSU_NAMES_DB` and `GIRSU_LEXICAL_DB` to the release databases,
and `GIRSU_ORACC_ZIP` to the Ur III archive for the direct word checks.
Run `python3 -m unittest discover -s tests -p test_institutions.py -v`.
