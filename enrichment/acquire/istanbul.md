# Historical Istanbul inventories

Run from the repository root with Python 3.10+ and the supplied CDLI input.
The default build is offline and retains the original museum numbers.

```sh
python3 -m enrichment.acquire.istanbul
python3 -m enrichment.acquire.istanbul_editions
python3 -m enrichment.acquire.istanbul_studies
python3 -m enrichment.acquire.istanbul_maps
python3 -m enrichment.acquire.istanbul_reviews
python3 -m enrichment.acquire.istanbul_neumann
python3 -m enrichment.acquire.istanbul_suter
python3 -m enrichment.acquire.istanbul_citations
python3 -m enrichment.acquire.istanbul_huber
python3 -m enrichment.acquire.istanbul_ligri
python3 -m enrichment.acquire.istanbul_journals
python3 -m enrichment.acquire.istanbul_scheil
python3 -m enrichment.acquire.istanbul_letters
python3 -m enrichment.acquire.istanbul_sumerisch
python3 -m unittest enrichment.tests.test_istanbul
python3 -m unittest enrichment.tests.test_istanbul_huber
python3 -m unittest enrichment.tests.test_istanbul_ligri
python3 -m unittest enrichment.tests.test_istanbul_journals
python3 -m unittest enrichment.tests.test_istanbul_scheil
python3 -m unittest enrichment.tests.test_istanbul_letters
python3 -m unittest enrichment.tests.test_istanbul_sumerisch
```

The optional `--cdli` and `--output` paths default to
`enrichment/inputs/cdli.jsonl.gz` and the corresponding `istanbul_itt.jsonl.gz`,
`istanbul_editions.jsonl.gz`, `istanbul_studies.jsonl.gz`, `istanbul_maps.jsonl.gz`,
`istanbul_reviews.jsonl.gz`, `istanbul_neumann.jsonl.gz`, `istanbul_suter.jsonl.gz` or
`istanbul_citations.jsonl.gz`
in `enrichment/evidence`.
The original October 7 CDLI export works as input too. The build uses collection
IDs 326 and 443 (5,537 P numbers), the museum field, artifact types and
publication IDs with exact references. The collection history in
`museums_istanbul` and the scan and plate links in `literature_pages` are
separate. No inference depends on text similarity.

## Scope of the evidence

`istanbul_itt` has 1,915 rows. It includes 1,914 Istanbul records and one
bibliographic cross-reference. The status describes the match to a historical
entry. These data cannot confirm current custody, condition, the correctness
of a scholarly reading, or an exact location within an excavation.

| Scope in details | P numbers | Interpretation |
| --- | ---: | --- |
| `catalogue_entry` | 414 | 396 direct matches to a single L number and a corroborating CDLI edition reference, 18 candidates |
| `component` | 16 | One or more separately documented components of composite numbers in inventories or publication references |
| `inventory_range` | 1,484 | Historical consignment or campaign context, including seven candidates |
| `bibliographic_cross_reference` | 1 | P128442 cites ITT 759 and RTC 289. The printed concordance supports both without supplying an Istanbul number. |

The printed inventory comes first. `details.components` records each applicable
catalogue number independently and preserves the digits in CDLI, including
leading zeros. Only explicit `Ist L` numbers and continuations after a plus
sign qualify. A different series, suffix, or question mark interrupts that
rule. Four absent inventories have a candidate reference by TCTI 2 number
alone, with no inventory assigned. Shared numbers stay candidates.

`inventory_history` is always group evidence. The 1–616 consignments precede
the French mission cases. The early catalogues attribute 617–1038 and the
covered groups from 2544 to 4713 to Sarzec's 1894 work. The word *idem*
carries the attribution after 2819. ITT I places 1039–1476 in 1895 with
exceptions. The entry for 1426 belongs to this volume, whose Agadé heading
conflicts with the Ur III assignment in CDLI. No trench, depth or coordinates
have been attached. The 1528 component is problematic on both period and
origin. The 1900 and 1901 summaries for 1673–2543 disagree, so the two
affected records have no individual campaign year.

`group_classification` carries a reported range and form. For 3163–4342
the residual class of simple tablets is explicitly tentative. Differences
from CDLI are recorded as such. `seal_report` records only the positive
number lists and intervals in ITT II/1 p. 2 (222 matches including one
candidate). The warning for L 3912 reflects the CDLI note on P499938.
The suffixed L 3912bis is not treated as the plain number.

## Entry readings

`istanbul_catalogue.py` records all 422 consecutive entries 617–1038.
The table contains short English subject glosses and physical observations
from Genouillac's historical descriptions. The glosses are editorial aids
to locating objects. A second visual reading
of the individual entries was keyed separately and checked for number,
page, dimensions and units. The two passes agreed on 367 reported
measurements. The separate 724bis reference points to 941. The catalogue
distinguishes counterparts, textual parallels and reuse of a seal. Only
1021 and 1022 are explicitly described as fragments of the same tablet.
Groupings of names in the seal index do not establish identity of people,
seals or tablets. The 59 headings on pp. 59–61 refer to 64 numbers. Divine
determinatives appear as `{d}` and ellipses stand for incomplete names.
Some readings and iconographic identifications were tentative or vary
within the work. The catalogue and index are kept distinguishable.

`seal_mention` distinguishes 35 cases where Genouillac reports a seal
in the account from the description of an impression and the index of
legends. Six specify a person or group on whose behalf a seal was used.
The subject index also identifies possible proxy uses by comparing the
account and the legend. The historical seal and text comparisons are
available as 17 directed relations between corpus records. Three concern
explicitly shared seals, four compare similar texts, and ten point to
other examples of a practice, term or reading. Both directions of the
734 and 892 comparison are in print. The endpoint for a composite refers
to the specified entry only. A relation never merges objects.

`istanbul_topics.py` keys 611 selected subject-index references to 335
historical entries, including one outside the corpus. `subject_index`
uses the printed page as a key. The labels include 29 references to
places, including proposed readings of ancient place names. They do
not identify excavation sites. Ten doubtful or conflicting index
references carry individual cautions. The weaving entry on p. 66 has an
indistinct last digit (841 or 844). The entry for 844 explicitly names
the weavers. The six `basket_label_note` observations follow the individual
catalogue entries. The separate `basket_index_note` about microscopic
examination of suspension cords remains a group observation. That index
prints 860 where the catalogue describes a case-tablet. Entry 810
describes the label for judgments.

There are 420 matching L components from II/1. Number 759 occurs through
the RTC concordance only and 1036 is outside this input. ITT I 1426 and
ITT II/2 3160 add two measured entries. There are 347 single-object
historical measurements, eight further component measurements and thirteen
measurements on disputed candidates. The latter twenty-one stay under
`details.components[].entry.dimensions`. The others appear under
`object.dimensions`. Every measurement uses millimetres and records the
original unit and catalogue year. Unlabelled axes retain their order.
Section height, greatest diameter and maximum thickness are distinct.
For 725, 728 and 732 the printed centimetres have been converted to
millimetres. Column counts describe what was reported or preserved.

A second comparison of the subjects and seal names with the archived CDLI
readings exposed conflicts even where the L numbers agree. In particular,
[Sallaberger, ZA 82 (1992), p. 138](https://epub.ub.uni-muenchen.de/6413/1/6413.pdf#page=7)
equates RT 18 p. 66b and ITT II/1 761 with TCTI 1 791. ITT II/1 791 itself
also describes offerings and points to 761. The two entries have different
heights. Meanwhile, CDLI's L 761 concerns barley for brickmakers, with
parties and date like ITT II/1 792, reported missing in a later citation.
No object or measurement is transferred by these comparisons. The three
heights remain under the historical entries, as do measurements where
the records differ over garments and journeys (885), livestock and names
(899), or the sealer and inventory (981). The TCTI 1 reference on P110694
adds L 27774 to L 824. Its measurement remains with fragment 824.

The introduction gives 421 numbers for the inclusive span 617–1038,
19 missing in prose and 18 enumerated in its note. Individual entries give
21 missing. Numbers 816, 854, 898 and 1026 are absent from the introductory
list. Number 1025 is on that list but is measured on p. 57. The 23 items
reported destroyed by damp and four transfers to Heuzey for the Louvre
agree between introduction and entries. The date 1896-07-21 belongs to
the decree. Later missing or destroyed annotations in CDLI's TCTI 1
citations remain secondary reports.

The appendix of II/2 repeats nine numbers under 1895. Those associations
remain candidates, including when a description resembles the CDLI
inscription. The accounts of 1005 and 1006 also differ from the readings
available in CDLI. Comparisons refer to the archived October 7 input.
The entry for 3160 in II/2 explicitly says Ur despite its treatment in
the Agadé group of II/1.

## Sources and reuse

Reviewed 2026-12-26. The *Inventaire des tablettes de Tello conservées au
Musée impérial ottoman* was published by Ernest Leroux in Paris. The
Internet Archive links identify the Toronto scans. Page 1 is scan n10
in all three. Citation links open the start of an entry and the
`measurement_page` field identifies the end page when different.

- F. Thureau-Dangin, [ITT I (1910), p. 1](https://archive.org/details/inventairedestab01consuoft/page/n10/mode/1up)
  and [p. 27, no. 1426](https://archive.org/details/inventairedestab01consuoft/page/n36/mode/1up).
  [ETANA scan](https://etana.org/sites/default/files/coretexts/20360.pdf#page=31).
- H. de Genouillac, [ITT II/1 (1910), pp. 1–3](https://archive.org/details/p1inventairedestab02consuoft/page/n10/mode/1up),
  [pp. 5–58](https://archive.org/details/p1inventairedestab02consuoft/page/n14/mode/1up),
  [seal legend index, pp. 59–61](https://archive.org/details/p1inventairedestab02consuoft/page/n68/mode/1up)
  and [subject index, pp. 63–66](https://archive.org/details/p1inventairedestab02consuoft/page/n72/mode/1up).
- H. de Genouillac, [ITT II/2 (1911), p. 18](https://archive.org/details/inventairedestab02consuoft/page/n27/mode/1up)
  and [unpaginated appendix](https://archive.org/details/inventairedestab02consuoft/page/n64/mode/1up).

Only factual observations, original short glosses and source pointers are
distributed. No scan images, OCR streams or CDLI inscriptions are included.
The historical works are credited above. Consult each service's conditions
for its digital files. To check a reading, compare the numbered entry and
cited notes or index pages. Use the high-resolution scans when fine strokes
are absent in the PDF mask. The source checksums are SHA-256.

| Toronto source | Digest |
| --- | --- |
| `inventairedestab01consuoft_djvu.xml` | `550ed5c7f2bf95825c389356eb45430c9092e5761db210efc61b792a7674cae4` |
| `p1inventairedestab02consuoft_jp2.zip` | `a832556e1ea32f86018b31ad28027f1d6d4207c693b40f2192f8d85ed55e5c5f` |
| `p1inventairedestab02consuoft.pdf` | `d2d6bbd1021d50dc86d6c7e6a250b45bcf9a94533fa4186b6731d98c09cfc22a` |
| `inventairedestab02consuoft.pdf` | `d531d9858837d7401246f64a28cadae109f84df3bfb5cbfa97a67566eca7b8ea` |

## Context of later editions

`istanbul_editions` has 2,870 rows (2,754 asserted, 116 candidates).
These links concern the **editions** cited by CDLI. A group history cannot
establish which campaign recovered a particular tablet, which parts of a join
were present on the date of copying or a current identification. Several
editions may be present on one record. The first sets the row status and
secondary references retain their own cautions. Read `details.editions` for
the source, locator and original CDLI reference or designation. The secondary
works below are cited for their accounts of the editions. They do not each
discuss every tablet.

- Delaporte's ITT IV (831 records) names Sarzec's 1898 and 1900 excavations
  in its title according to the [Reallexikon der Assyriologie register, ITT 4](https://rla.badw.de/fileadmin/user_upload/Files/RLA/03_Abkverz_Ende_Nov2018.pdf#page=97).
  P115087 and P115225 have different ITT and L numbers. P114735 includes
  a joined L 9151. The printed spans of MVN 6 and 7 (403 and 427 records)
  provide a second check on the range alone.
  [Eva-Maria Huber, *Girsu-Texte der Akkade-Zeit im Louvre* (2022), MVN 6 and 7](https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/a463ff06-c5be-4697-a786-8a9859927453/content#page=529)
  gives 7001–7600 and 7601–8200. No offset converts publication numbers to
  L numbers. Two MVN references have atypical locators.
- [Huber, p. 5](https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/a463ff06-c5be-4697-a786-8a9859927453/content#page=12)
  treats the summaries in ITT V 9390–9472 in her discussion of
  Akkadian texts and cautions that some groups are difficult to place.
  Seven records have this context and a conflicting Ur III attribution,
  already queried in CDLI. No period is reassigned.
- [Josef Bauer, *Altorientalistische Notizen* 9–17 (1980), §9](https://www.phil.uni-wuerzburg.de/fileadmin/04080300/Team/Dokumente/AoN_9_17.pdf#page=2)
  identifies Donbaz's copies and the scope of the Donbaz and Hallo
  article (*Oriens Antiquus* 15, 1976, pp. 1–9). The article's title names
  pre-Sargonic Lagash. CDLI cites p. 9 for P513686, a vase assigned to
  Ur III. Bauer does not name EŞ 5295. The period remains open and no
  illustration, inscription or state of preservation is assigned to it.
  The SHA-256 of the Würzburg PDF is
  `7f9d5c8a19c39d76dcd6432ca7bec3d3ea4b4af3d251fbca64e0067bc34d299b`.
- [J. Nougayrol, *Charles Virolleaud* (1968), p. 97](https://www.persee.fr/doc/ephe_0000-0002_1968_num_81_77_16523)
  dates the copying of the 310 texts he reports to July and August 1900
  at the Musée impérial ottoman. See also the
  [Reallexikon register, TEL](https://rla.badw.de/fileadmin/user_upload/Files/RLA/03_Abkverz_Ende_Nov2018.pdf#page=157).
  The copying date gives no excavation date. CDLI supplies 333 references
  to TÉL on Istanbul records, with 331 unique labels reaching 312 and
  including suffixes. Two labels, 111e and 111h, recur. The 315 records
  lacking a numeric L inventory retain the original placeholder.
- [Manuel Molina, *Il corpus della documentazione economico-amministrativa* (2023), §1.4.1](https://www.academia.edu/115342373/_Il_corpus_della_documentazione_economico_amministrativa_in_F_Pomponio_ed_Il_regno_della_Terza_Dinastia_di_Ur_Studi_Semitici_NS_25_Roma_2023_pp_39_87)
  described a third TCTI volume as forthcoming with over 1,600 texts.
  This evidence makes no claim of subsequent publication. There are 1,508
  CDLI references using ID 223528 and five title-specific publication IDs.
  Another 94 artifacts have a TCTI 3 designation alone and remain candidates.
  A reference to ITT 3 alone never qualifies. P110851 and P114660 disagree
  with their museum numbers. P501854 and P501855 share L 06063. The string
  090XX on P502390 remains unresolved.
- The two reviews below identify edition sections. For TCTI 1 the
  88 distinct CDLI page references correspond to texts or collations
  (63), hand copies (6) and photographs (19). These describe sections.
  The photographs and copies were not independently viewed. The citation
  of p. 194 for L 731 is out of sequence. The 19 destroyed and 13 missing
  annotations retain their source. Three TCTI 1 and five TCTI 2 joined
  references keep every cited component, including two outside L 2544–4713.
  The references on P110694 and P110780 differ from the museum numbers.
  Across the 418 TCTI 1 and 1,454 TCTI 2 CDLI records, only the 91 with
  explicit pages or joins have these entries. The TCTI 2 edition has
  transcriptions on pp. 31–266, seals on pp. 269–277 and commentary on
  pp. 279–294. No individual page is implied for an inventory number alone.

Reviewed 2026-12-26. These records distribute original contextual summaries
and bibliographical facts only. Consult the cited publications for their
full argument, tables and reuse conditions.

## Individual studies

`istanbul_studies` gives 110 references on 108 records. Two cite both
Virolleaud and Zólyomi. Each entry in `details.studies` records the source's
reading and locator. The 35 confirmed matches have an L number, a CDLI
reference and a matching inventory or edition locator in the study.
The 71 asserted links rely on a citation. Two duplicate references remain
candidates. Historical subjects, dates, places, persons and quantities all
belong to the readings reported. They supply no modern inventory, physical
measurement or prosopographic identification.

- [Charles Virolleaud, *Comptabilité chaldéenne* (Poitiers, 1903), preface](https://archive.org/download/comptabilitchal00virogoog/comptabilitchal00virogoog.pdf#page=13).
  The Harvard copy digitized by Google has separate title pages for
  [part I](https://archive.org/download/comptabilitchal00virogoog/comptabilitchal00virogoog.pdf#page=11)
  and [part II](https://archive.org/download/comptabilitchal00virogoog/comptabilitchal00virogoog.pdf#page=149).
  The first preface dated 8 March 1903 places copying in Constantinople
  in September 1900 and attributes the texts to Sarzec's 1894 excavation.
  This group observation applies only to part I. For 53 references the
  related TÉL notice by Nougayrol has different months. The two accounts
  may concern different copying sessions. The scan omits pp. 1–7.
  Six references therefore have the preface only. The 53 accessible texts
  have original subject glosses. The [erratum](https://archive.org/download/comptabilitchal00virogoog/comptabilitchal00virogoog.pdf#page=154)
  affects 12 of these readings. The three citations of IX retain the CDLI
  forms `09` and `009`. Only P133651 fits the named parties and date.
  For P107537 see [pp. 46–49, XXXVII](https://archive.org/download/comptabilitchal00virogoog/comptabilitchal00virogoog.pdf#page=82).
  The 32 and 38 sheepskins sum to the 70 recorded by the editor.
- [Fatma Yıldız, *Sumerce yazılı kısa iş mektupları*, Anadolu Araştırmaları 15 (1999), 257–267](https://dergipark.org.tr/en/pub/iuanadolu/article/13612).
  DergiPark lists a later online date in 2011. The [transliterations and
  Turkish translations](https://dergipark.org.tr/en/download/article-file/12673#page=5)
  cover 19 letters. Numbers 1–18 match both the inventories and the
  references on the Istanbul records. Number 19 belongs to another period.
  For no. 3 the translation starts on the next page. The author reports
  illegible seal impressions on nos. 8 and 18. Nos. 9 and 10 show a
  difference between the damage reports and the CDLI reverse markers.
- [Gábor Zólyomi, *The Secret Life of Lu-Ningirsu, the Judge*, CDLB 2017:2](https://www.academia.edu/34428312/The_Secret_Life_of_Lu_Ningirsu_the_Judge).
  The 31 pointers include five L numbers reported from unpublished readings
  by Bertrand Lafont (p. 2 n. 5). The other links follow explicit references
  to TCTI 2, ITT, TÉL and NG. The index notes four seal numbers and retains
  uncertain names in the judicial panels as such. Differences in amounts or
  place names on L 4768, 4867 and 5941 remain open. No quantity has been
  silently converted to a modern unit.

Read on 2026-12-26. Only bibliographic links, factual notes and original
index descriptions are included. Copyright remains with the respective
rights holders. SHA-256 of the consulted copies follows.

| File | Digest |
| --- | --- |
| `comptabilitchal00virogoog.pdf` | `d184c316c25694caaee288cd5e055904bdc67872803b9c7cd68b1df83ff43319` |
| DergiPark `article-file/12673` | `0ca726374bfc9387621a20ff020793b0168c07cdb43467d133427d007a35762d` |

## Review concordances and corrections

`istanbul_reviews` links 101 observations to 97 records. The notes index
editorial readings, group observations, comparisons and formal concordances.
They retain the reviewer's scope. A proposed correction cannot by itself
change the edition, museum series, date or reading of a canonical record.
Comparison witnesses outside Istanbul require an exact P number, museum
string and publication reference. No inscriptions or copied translations
are included.

- [W. Sallaberger, ZA 82 (1992), pp. 137–141](https://epub.ub.uni-muenchen.de/6413/),
  review of TCTI 1, covers 70 of these records. The LMU scan includes
  five pages of front matter, placing the [RT 18 concordance](https://epub.ub.uni-muenchen.de/6413/1/6413.pdf#page=7)
  on PDF page 7. Seven entries preserve exact labels. Other observations
  include the round and wedge-shaped numerals in livestock accounts,
  negative impressions inside envelopes, locations named on labels, earlier
  editions, chronological corrections, and readings of damaged passages.
  The review equates TÉL 46 with ITT V 9667. The placeholder on P133553
  remains unchanged. On P110768 the review cites 898 for a messenger
  account, while the older catalogue reports 898 missing. The review's
  comparison at 1004 with PDT 2 1336 leaves competing catalogue descriptions.
  Both are candidates. The reviewed PDF has SHA-256
  `9e3d6784e87abcba904fefaca499ba7bde393ca3bf34032911c0b836992807d8`.
- [M. Molina, JAOS 121.1 (2001), pp. 143–144](https://www.jstor.org/stable/606761),
  review of TCTI 2, covers 27 records. The [author-posted copy](https://www.academia.edu/10126973/B_Lafont_and_F_Yildiz_Tablettes_Cun%C3%A9iformes_de_Tello_au_Mus%C3%A9e_dIstanbul_datant_de_l%C3%A9poque_de_la_IIIe_Dynastie_dUr_II_Journal_of_the_American_Oriental_Society_121_1_2001_143_144)
  supplies 12 earlier references, ten specific reading notes and five
  comparisons within this corpus. The additional reference to L 4338
  falls outside it. L 3600 is cited as Michalowski, *Letters*, p. 60
  no. 89. The note on branding at L 2816 includes the editor's reading
  and English translation of BM 27844 on p. 144.

Reviewed 2026-12-26. The bibliographic and descriptive notes are original.
Consult the publishers or repositories for full readings and reuse terms.

## Field plans

`istanbul_maps` covers four Istanbul plans and the Harvard comparison in
Wheat. Each record requires a reviewed P number, museum string, collection
and exact CDLI edition reference. Three descriptions concern only the
layout of the copies in [ITT II/1 pl. 28](https://archive.org/details/p1inventairedestab02consuoft/page/n138/mode/1up),
[III/2 pl. 55](https://archive.org/details/inventairedestab03consuoft/page/n118/mode/1up)
and [III/2 pl. 78](https://archive.org/details/inventairedestab03consuoft/page/n164/mode/1up).
No size, physical condition or archaeological provenance is deduced from
these drawings. ITT V 6814 still lacks a checked study or plate here.

The concordance of MIO 1107, Ist O 1107 and RTC 416 on P128569 is especially
important. [ITT I p. 7](https://archive.org/details/inventairedestab01consuoft/page/n16/mode/1up)
explicitly excludes the excavations of Ernest de Sarzec. According to
[p. 1 n. 2](https://archive.org/details/inventairedestab01consuoft/page/n10/mode/1up)
it entered the museum alongside the 1895 tablets. The field plan carries
no campaign assignment. Later secondary accounts have different levels of
specificity about the origin. The modern BDTNS number L 01107 remains
separate from CDLI's series O.

- [Jacques Quillien, RHM 9 (2003), 9–31](https://www.numdam.org/item/RHM_2003__9_1_9_0/)
  gives the physical dimensions on [p. 14](https://www.numdam.org/article/RHM_2003__9_1_9_0.pdf#page=6).
  They were checked in the PDF image and text. The axes are unspecified.
  Figures 1 and 2 provide a copy of both faces and a scale drawing.
  [Pages 22–23](https://www.numdam.org/article/RHM_2003__9_1_9_0.pdf#page=14)
  give a transcription and French translation of the twelve reverse lines.
  The reported land areas, names and dating alternatives remain attributed
  to the article. Its second plan is Wengler 36. P124820 is Wengler 32.
  The consulted PDF has SHA-256
  `751c3a9209b3b9bbcdc6ea255a55e09644b4de1f1a249a410c27c815a48c0aa1`.
- [E. R. J. Wheat, *Terrestrial Cartography in Ancient Mesopotamia*, Birmingham PhD thesis, September 2012](https://etheses.bham.ac.uk/id/eprint/4350/1/Wheat13PhD.pdf),
  pp. 51–55, nn. 116 and 120–123 and figs. 23 and 25. The Harvard plan
  matches P111941 by the HSM 1659 number in the JCS reference. On Ist O
  1107 Wheat's overall total agrees with Quillien's, but their assignments
  of the central and outer areas are reversed. The thesis was consulted
  via publicly indexed text. Direct PDF access may encounter an access check.
- [Paola Corò and Massimo Maiocchi, *Writing as Visual Experience*, ch. 9](https://www.degruyterbrill.com/document/doi/10.1515/9783112228760/pdf?licenseType=open-access#page=182),
  pp. 169–170 and fig. 9.6. The publisher's indexed volume displayed a
  2027 copyright notice at consultation on 2026-12-26. The evidence records
  that notice separately from any date of publication. The chapter bears
  a CC BY-NC-ND 4.0 notice. No page, drawing or extended passage is
  reproduced from these works.

## Two witnesses of a marriage contract

Hans Neumann, [*Bemerkungen zu Ehe, Konkubinat und Bigamie in
neusumerischer Zeit*](https://doi.org/10.11588/propylaeumdok.00000599),
in J.-M. Durand (ed.), *La femme dans le Proche-Orient antique* (Paris,
1987), pp. 131–137, identifies L 11067 as a duplicate of L 11004.
See [p. 132 with n. 9](https://d-nb.info/1227949146/34#page=2) and
[p. 134 n. 18](https://d-nb.info/1227949146/34#page=4). The repository
DOI identifies a later deposit. The publication year is 1987.

The two `textual_duplicate` links refer to Neumann’s identification.
The two tablets remain distinct. So do their witness lists and line
divisions in the October CDLI readings. ORACC gives the pair as ZA 53
p. 75 nos. 17a and 17b. CDLI lists 17 (P142552) and 17b (P500221).
BDTNS supplies 17a for the former. The six other Istanbul items and six
comparison items are checked against exact CDLI edition references and
museum inventory. The links include [p. 136 on manumission formulas](https://d-nb.info/1227949146/34#page=6)
with the individual NG line locators. Several page numbers refer to
different places within an article. On P101747 the AOAT 25 reference
is p. 440 no. 5 in Neumann and BDTNS, p. 438 BM 19360 in CDLI.

The `istanbul_neumann` evidence contains 16 citations on 14 P numbers.
Its builder checks seven BDTNS references and the two ORACC designations
from the released evidence files. An alternate directory can be specified
with `--evidence-dir`. The open DNB copy was consulted via indexed text on
2026-12-26. Links and short original observations are supplied. Rights
to the publication remain with the author and publisher.

## Seal impressions in Suter

Claudia E. Suter, [*The Divine Gudea on Ur III Seal Images*](https://doi.org/10.5913/2013116.ch17),
in B. J. Collins and P. Michalowski (eds.), *Beyond Hatti. A Tribute to Gary
Beckman* (Lockwood Press, 2013), pp. 309–324. The
[publisher's contents](https://lockwoodpressonline.com/index.php/ebooks/catalog/book/27)
and [author's copy](https://www.academia.edu/3286158/The_Divine_Gudea_on_Ur_III_Seal_Images)
were consulted on 2026-12-26. CDLI publication 1753094 and BDTNS B006406
identify the same chapter. The release includes factual locators and original
summaries. The publisher and author retain rights in the text and drawings.

`istanbul_suter` has 48 locators on 35 records, including 14 in Istanbul.
Row status refers to the document cited. The separate `attribution_status`
and relationship status preserve Suter's uncertainty. In particular:

- All 20 entries for Lu-Dumuzi's impressions in table 1 (p. 312) have
  inventory matches. ORACC confirms Amherst 149 and 150 on P114421 and
  P114422, where CDLI uses other labels. ND preserves the article's lack of a
  date for nos. 11, 12 and 20. The image descriptions refer to what the
  article reports in 2013. No image availability today is implied.
- Suter distinguishes three seals and two legends (table 2 on p. 313 and
  figs. 1–3 on p. 316). CDLI explicitly cites the figures on composites
  P455790, P455786 and P455787. The 21 links to them retain seven affirmative
  and fourteen tentative identifications. Both directions of each existing
  CDLI impression were checked. No. 14 (P133068) allows S2 or S3. Only S2
  has a CDLI link. For no. 19 (P107348), p. 313 n. 12 questions even the
  owner. For no. 20 the study gives L 10059a–b, but CDLI has L 10059 without
  suffixes. The discussion of L 10059b on p. 315 n. 18 is separate.
  No. 11 is L 9935, distinct from the L 19935 entry on P274437. That other
  record is checked as an exclusion.
- Twelve further citations preserve the distinction between an impression
  and a written mention. P340536 refers to the seal in column ii line 6′.
  Suter's note 14 proposes five attributions to Mani, including BM 98144A.
  ORACC confirms the suffix on P355941. The ITT II plate reference to L 3880
  in note 15 remains a candidate on P133076 as CDLI cites only TCTI 2 there.

The build uses `oracc.jsonl.gz` for the three exact alternative labels. Change
the directory containing that file with `--evidence-dir`.

## Comparative citations on temple personnel and basket labels

`istanbul_citations` has 24 locators on 22 records. These are references
to the ancient documents and their editions. The bibliography and document
citations follow each author. The line references in `checked_cdli_lines`
are editorial checks against the October export. The build compares a stored
SHA-256 for each inscription with the supplied CDLI profile or the full ATF.
It also checks five alternative labels in `oracc.jsonl.gz` under
`--evidence-dir`. Both studies were consulted on 2026-12-26.

- Walther Sallaberger, [*The Cupbearer and the Cult-Priest in the Temple*](https://doi.org/10.1163/15692124-12341306),
  *Journal of Ancient Near Eastern Religions* 19 (2019), pp. 90–111,
  © Koninklijke Brill NV. The
  [article at LMU](https://www.sprachwiss.uni-muenchen.de/ueber_uns/personen/lmu/sallaberger/publ_sallaberger/wasa_2019_janer19_cupbearer.pdf#page=11)
  discusses RTC 401 (P110600) at p. 100. At p. 103 it contrasts the
  occupational titles in three receipts with those on their seals. The
  author assigns the title of cupbearer to the father in one case. The three
  BDTNS numbers also occur on the respective CDLI records. JCS 52 no. 97
  is cited at p. 18 in the article and in ORACC, at p. 53 in CDLI.
- Marek Stępień, [*The New “pisan-dub-ba” Tablet*](https://journals.ur.edu.pl/anabasis/article/view/12297),
  *Anabasis. Studia Classica et Orientalia* 14–15 (2023–2024), pp. 7–21,
  published 2025-12-27. © Anabasis, [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/).
  The article's central object MNWr XXI-90 has no identified P number in
  the input. Its measurements and provenance are left out. The
  [comparanda on pp. 11 and 13](https://journals.ur.edu.pl/anabasis/article/download/12297/11166/27759#page=5)
  include ITT 5 8215, an account label whose date range ends in Šu-Suen 9.
  The eleven Ur-abba references of n. 29 lead to ten P numbers. The pair
  DAS 234 and RA 62 p. 7 no. 9 is indexed on one record, P108972. The
  spelling AO 12933 is retained alongside the checked AO 12993 on P109374.
  The records preserve one page difference, two damaged names, a BDTNS
  discrepancy and the reading of a silver amount in RIAA 200. No claim is
  made that one person occurs throughout or that the Wrocław reading is secure.

Only bibliographic facts and new editorial descriptions are included.
Neither article nor its illustrations are redistributed.

## Comparative references in Huber

Eva-Maria Huber, [*Girsu-Texte der Akkade-Zeit im Louvre*](https://doi.org/10.25358/openscience-7775),
Johannes Gutenberg-Universität Mainz, 2022. The dissertation is licensed
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The
original [PDF](https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/a463ff06-c5be-4697-a786-8a9859927453/content)
was checked on 2026-12-27. The index supplies citation locators and new
English summaries of the subjects discussed.

`istanbul_huber` records 65 citations on 63 P numbers, including 23
Istanbul records. These are selected Ur III comparisons in the commentary.
The `huber_text` identifier denotes the earlier document being discussed.
The `cited` label identifies the comparison witness. For example, on
[p. 155](https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/a463ff06-c5be-4697-a786-8a9859927453/content#page=162)
the author cites L 10020 and L 10051 among the references to Nindara.
The note belongs to text 54. Text 55 starts further down the same page.
The inventory numbers in the table expand abbreviated lists. None of the
Louvre measurements in Huber’s main catalogue apply to these witnesses.

The table requires unique CDLI edition references and the archived
inscription digest. Nine labels have BDTNS cross-checks.
For BM 14615, CDLI supplies the Mesopotamia volume and page in the title,
with an empty reference. BDTNS provides the page separately. The study
assigns MVN 15 354 to Umma on
[p. 285](https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/a463ff06-c5be-4697-a786-8a9859927453/content#page=292).
The unique reference, obverse 2, Šū-Suen 2 and the inventory SI 344991 H
identify the citation. BDTNS 034360 and ePSD2 also give Umma. CDLI gives
Girsu. The catalogues also differ on the month number. For 19
further records, a difference in line numbering or reading concerns the
passage, with the edition citation retained. For example, the
[discussion of Lu-bi on p. 137](https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/a463ff06-c5be-4697-a786-8a9859927453/content#page=144)
cites TCTI 2 3655 line 3. The archived CDLI reading at that locus gives a
different name. Text 261, AO 31404, has a possible Ur III date but no
identified P number in the input.

The standard build uses `istanbul_huber.tsv`, the CDLI input and
`bdtns.jsonl.gz` under `--evidence-dir`. Use `--pdf` to verify the source
digest and locator strings with Poppler's `pdftotext -layout`. The PDF page
offset is +7. SHA-256 of the consulted PDF is
`58a1a689b700f5d13d8c6085cf1849be3e7d5a0a3f3d703804f197cb7b0671c7`.

## Ligri

Bertrand Lafont, [*The Toponym Ligriᵏⁱ*](https://cdli.earth/articles/cdlb/2002-3),
*Cuneiform Digital Library Bulletin* 2002:3, 11 September 2002.
© Cuneiform Digital Library Initiative, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The list in §3 supplies the numbers and dates. The index normalizes spacing,
summarizes the beneficiary categories in English, and adds cross-checks to
the CDLI inscription and metadata. No images are distributed.

`istanbul_ligri` links 24 of the 28 cited tablets, including 19 in Istanbul.
Lafont’s proposed archive in §6 comprises nos. 2–23 and 26. The first 22
have links. The four unresolved references are BM 105359, DCS 64, TSU 108
(two loci) and an unnamed Yale text. The proposed assignment of TSU 108
to Tello is a hypothesis, as is the interpretation of the dossier as
evidence for a delegation. The publication dates nine TCTI 3 citations to
the period when the editors were preparing that volume. Eight corresponding
records lack an ATF. No. 7, P111112, has a TCTI 3 designation and a note
instead of numbered lines. Its association remains a candidate.

The study records Šulgi 46 and Šu-Suen 1–2. Four dates are more precise than
the CDLI metadata. The ATF lines support days 10, 18, 20 and 22 in the
study. P133547, TÉL 40, has day 20 with an exclamation point, where CDLI
and BDTNS metadata give 02. The collection history in §9 speaks of two
tablets in Pennsylvania. The Haverford item P110168 is catalogued in
Chicago and P117153 in Philadelphia. The study puts the Ligri reference
on SET 297 at ii 4. CDLI gives ii 5 and a different page in ASJ 8.

Ten CDLI inscriptions retain the interpretation of the place name that
Lafont retracts in §1. The index records that difference separately from
the bibliographic links. The optional `--article` checks the HTML or
gzipped HTML table against the copy consulted on 2026-12-27. Its SHA-256
before compression is
`c513fe5b6f43185ce177cc1503b91232fe9362b0b8eb97fca48543894729aa67`.

## Journal concordances and provenience

`istanbul_journals` checks 41 publication references against the archived
CDLI metadata and the ORACC designations. BDTNS contributes 40 individual
records. The supplied `oracc` and `bdtns` evidence files are required
under `--evidence-dir`. The two
modern journal links identify articles at their publishers. The locators
come from the catalogues. The full articles were unavailable for inspection.
The links were checked on 2026-12-27 and the catalogue concordances
were checked again on 2026-12-29.

- [Çiğ, Kızılyay and Falkenstein, ZA 53 (1959), 51–92](https://doi.org/10.1515/zava.1959.53.1.51).
  Twenty-seven records cover nos. 1–26, with two witnesses for no. 17.
  The suffix on 17a comes from BDTNS and ORACC. No. 19, P142554, has no
  BDTNS key in either CDLI or ORACC. A separate reference to p. 57 on
  P134582 concerns a Jena tablet and lies outside this concordance.
- [Ozaki and Yıldız, JCS 54 (2002), 1–23](https://doi.org/10.2307/1360039).
  Eight records belong to the Ni and PD series. ORACC gives Ni. and P.
  with leading zeros omitted. The collection labels concern museum grouping.
  BDTNS 157786 records Ni 02198 as JCS 54, p. 6 no. 43, matching P332248.
  BDTNS qualifies the Ĝirsu readings on P332260 and P332281.
- The [Scheil bibliography in BDTNS](https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts=B000010)
  supplies six ZA 12 locators in three articles. The two Istanbul records
  have placeholders in all three catalogues. Four others have unknown
  inventory and a qualified Istanbul attribution in BDTNS. They remain
  candidates. P142525 has p. 265 under the article ending at p. 264 in
  CDLI. BDTNS identifies the [next article](https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts=B000011).

Five records preserve competing geographic attributions. CDLI gives Girsu
for all five. ORACC gives Nippur for P142553, P142555, P142556, P142561
and P332248. BDTNS also gives Nippur for all five.
The record status describes the edition association. Provenience remains
an open question for these tablets.

## Scheil’s printed passages

`istanbul_scheil` verifies the six ZA 12 records against the
[Getty Research Institute scan](https://archive.org/details/zeitschriftfuras1218deut)
of *Zeitschrift für Assyriologie und verwandte Gebiete* 12, Weimar,
1897. The printed page plus ten gives the PDF page. The build accepts
`--pdf` to check the file digest and printed headings with Poppler’s
`pdftotext -layout`. All six passages were examined visually on
2026-12-27. The cuneiform is typeset. The count excludes dotted lines.
The links refer to the passages and the author’s descriptions.

- V. Scheil, *Assimilation de trois nouveaux signes archaïques*, pp.
  258–264. On [p. 260](https://archive.org/download/zeitschriftfuras1218deut/zeitschriftfuras1218deut.pdf#page=270)
  he identifies no. 2 as unnumbered in Constantinople and no. 3 as a
  Mosul text of unknown current location. No. 3 continues on
  [p. 261](https://archive.org/download/zeitschriftfuras1218deut/zeitschriftfuras1218deut.pdf#page=271).
  There he reports no. 4 as unclassified in Constantinople. His use of
  the letter x is deliberate in the discussion of the sign. P332631,
  no. 5, belongs to the separate Munich review.
- V. Scheil, [*Le dieu-roi Bur-Sin-Planète*, pp. 265–266](https://archive.org/download/zeitschriftfuras1218deut/zeitschriftfuras1218deut.pdf#page=275).
  The new heading confirms the separate BDTNS article for P142525.
  Scheil reports copying this tablet in Mosul in 1894 and says that its
  whereabouts were unknown. The [French translation](https://archive.org/download/zeitschriftfuras1218deut/zeitschriftfuras1218deut.pdf#page=276)
  covers the eleven printed lines. The identification of the ruler in
  the historical commentary differs from the later CDLI reading.
- V. Scheil, [*Le sens du mot namrak*, pp. 266–268](https://archive.org/download/zeitschriftfuras1218deut/zeitschriftfuras1218deut.pdf#page=277).
  The heading and copying note for no. 65 occur on p. 266. Both texts
  are printed on p. 267. The notebook number for no. 66 is explicit.
  Only no. 65 carries the explicit 1894 Mosul copying statement.

The six confirmed passage links leave the four tentative BDTNS museum
assignments open. No modern inventory, collection transfer or excavation
date is inferred from the historical notes. The scan digest is
`9df4ff8cf2f35bffdce53eb0940cc0aff48ed3a5a47b196e7a12704543013927`.

## Correspondence in the Istanbul collection

The [opening page of Fatma Yıldız’s survey](https://dergipark.org.tr/en/download/article-file/12673#page=1)
credits Edmond Sollberger with the bulk of the previously published
Istanbul Lagaš letters and Bertrand Lafont with four in RA 84.
The [article](https://dergipark.org.tr/en/pub/iuanadolu/article/13612)
is *Sumerce yazılı kısa iş mektupları*, Anadolu Araştırmaları 15 (1999),
257–267. The survey is group evidence. The individual references in
`istanbul_letters` come from CDLI, BDTNS and ORACC. The survey’s own
numbered editions are in `istanbul_studies`.

The 88 matches cover all 84 Istanbul CDLI links to TCS 1 and all four to
RA 84. Each has a unique edition number and a matching BDTNS key. BDTNS
records transliterations and translations for all 88, with 23 hand copies.
The published editions were unavailable for inspection. The source labels
were reviewed on 2026-12-27. The `bdtns`, `bdtns_remarks` and `oracc`
evidence files are required under `--evidence-dir`. Use `--pdf` to check
the digest of Yıldız’s article given above.

- Edmond Sollberger, [*The Business and Administrative Correspondence under the Kings of Ur*](https://catalogue.bnf.fr/ark:/12148/cb36608731c),
  Texts from Cuneiform Sources 1, 1966. P111360 retains the two components
  under TCS 1 082. The edition 177 refers to the Geneva tablet of P145700.
  The Istanbul envelope appears separately as L 866. On P145705, BDTNS
  cites pp. 10 and 152 for the proposed correction of L 11051 to L 11041.
  CDLI retains a question mark after 11051bis. The unsuffixed L 11051
  belongs to P142555 in the supplied catalogue.
- Bertrand Lafont, [*Nouvelles lettres du temps des rois d’Ur*](https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts=B000726),
  RA 84 (1990), 165–169. The four references to p. 169 are also cited
  under TCTI 2. They concern L 3372, 3600, 3608 and 3697.

## Sumerisch

The two volumes of *Sumerisch. Eine Einführung in Sprache, Schrift und
Texte* were published by PeWe-Verlag in 2023. The publisher PDF files carry
[CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/).
Third-party illustrations retain their separate credits and rights.
Copyright © PeWe-Verlag, Laurent Colonna d’Istria and Walther Sallaberger.
The evidence supplies links, factual measurements and original comments.
The illustrations and text remain with their sources.

- [Walther Sallaberger, Band 1. Die sumerische Sprache](https://doi.org/10.5282/ubm/epub.105074).
  Eight cited examples link to passages with German translations.
  The locators are the numbers as printed. For instance, [p. 133](https://epub.ub.uni-muenchen.de/105074/1/Sallaberger_Sumerisch_Band_1.pdf#page=133)
  cites TCTI 2 3916 lines 10–11. The corresponding passage on P133112
  is reverse 4–5 in CDLI. The PDF and printed numbers coincide here.
- [Laurent Colonna d’Istria, Band 2. Sumerische Texte in Keilschrift, Zeichenlisten](https://doi.org/10.5282/ubm/epub.105075),
  translated by Walther Sallaberger. Six Girsu entries have explicit
  CDLI and BDTNS numbers. The [illustrations of T.34](https://epub.ub.uni-muenchen.de/105075/1/Colonna_d%27Istria_Sumerisch_Band_2.pdf#page=82)
  show the tablet, envelope and seal of P145700. The one pair of
  measurements belongs to the entry as a whole. The 1910 catalogue
  records 54 mm for L 866 separately. The [two letters on p. 261](https://epub.ub.uni-muenchen.de/105075/1/Colonna_d%27Istria_Sumerisch_Band_2.pdf#page=83)
  supply three dimensions each. For BM 14745 the second value is
  38 mm, where the 2014 British Museum data report 37 mm. For BM 24108
  the third value is 19 mm. The axes are preserved in printed order.

`istanbul_sumerisch` was checked on 2026-12-27. The optional
`--volume1` and `--volume2` arguments check the PDF digests and locators
with Poppler’s `pdftotext -layout`. Subtract 178 from the printed page
for the second volume.

| Volume | SHA-256 |
| --- | --- |
| I | `f1c87bc1d5b4d1fc149eabeda5b8705e2147991713b9f108663e17984b9214f2` |
| II | `3e3d3274728a33007b977942ac0413d398b0c8799430cb0c8f5b5282f9bf0f9f` |

## Royal inscriptions

`python3 -m enrichment.acquire.istanbul_royal --cdli ../cdli.jsonl.gz --cache ../cache/oracc`
uses the local ORACC releases of [ETCSRI](https://oracc.museum.upenn.edu/etcsri/)
and [ePSD2 Royal](https://oracc.museum.upenn.edu/epsd2/royal/) under
[CC0](https://creativecommons.org/publicdomain/zero/1.0/). The script
checks the hashes and records the catalogue timestamps. It takes the
94 Girsu P records cited under RIME 3/2 and listed as non-seal exemplars
in both catalogues. These belong to 26 compositions. All 14 Istanbul
EŞEM records appear in four Šulgi compositions.

The 77 page references come from the ePSD2 composition entries for
Douglas R. Frayne, *Ur III Period (2112–2004 BC)*, Toronto 1997. They
locate the composition, with the separate exemplar locator from CDLI.
The placeholder `p. xx` is retained only in the source field. For
[Šu-Suen 13](https://oracc.museum.upenn.edu/etcsri/Q000997), the
four P numbers and three inventory labels cannot be paired by order.
The two catalogues still link all four exemplars to the same composition,
including P226944, P227480 and P227482 without CDLI ATF. For other
compositions, the parallel inventory lists are checked against CDLI.

The line counts refer to numbered entries in the respective electronic
texts. They describe the editions, with no inference about the extent of
preserved writing. For [Šulgi 55](https://oracc.museum.upenn.edu/etcsri/Q001687),
ETCSRI gives ten lines. The CDLI ATF for the Louvre–Istanbul statuette
P226530 gives nine lines and a broken second column. ETCSRI and the
[Louvre](https://collections.louvre.fr/ark:/53355/cl010119588) specify
steatite, whereas the CDLI material field gives clay.

## Toledo and tablet-container labels

Run `istanbul_toledo` before `istanbul_nelson`, both with
`python3 -m enrichment.acquire.NAME --cdli ../cdli.jsonl.gz`
from the repository root, substituting the module name for `NAME`.
The modules use the local BDTNS, BDTNS remarks and ORACC evidence.

The three Toledo entries cover all the Girsu records in CDLI collection
236. The public search index displayed the inventory, dimensions, credit,
dates and bibliography of [1908.89](https://emuseum.toledomuseum.org/objects/68868/sumerican-clay-tablet-recording-barley-delivery),
[1930.197](https://emuseum.toledomuseum.org/objects/68886/sumerian-clay-tablet-with-cylinder-seal-impression)
and [1908.91](https://emuseum.toledomuseum.org/objects/68866/sumerian-clay-tablet-recording-a-receipt-of-silver)
on 2026-12-27. Direct requests returned HTTP 403. The links printed
in the index identify the P and BDTNS numbers. The cited RA 79 article
is by Marc Van De Mieroop and Tremper Longman III. Toledo cites only
the first author. The 1930 Maggs catalogue reference concerns lot 9.
The museum credits all three acquisitions as purchases.

[Richard Carroll Nelson’s dissertation](https://vergil.uni-tuebingen.de/keibi/Record/KEI00077120),
*Pisan-dub-ba Texts from the Sumerian Ur III Dynasty*, Minnesota 1976,
is cited in 180 CDLI records, including 81 Istanbul labels. The
concordance checks the 150 item references shared with BDTNS.
Of the other 30, four are marked `unusable` in the CDLI bibliography
and are retained as historical references. The other 26 are British
Museum labels with CDLI references. The thesis was unavailable for
direct comparison. For P104756, Toledo supplies pp. 308–309 for no. 153.

- CDLI cites no. 180 for P129824 and P316280. The BDTNS note on the
  first distinguishes the copies and an additional label, BM 015001.
- For three Kelsey Museum labels, BDTNS and ORACC supply two-part
  references. P234868 has `p. 037 KM 89078` in CDLI and `183 037`
  in the other two sources. The BDTNS remarks preserve UofM 89078.

## Zinbun

`python3 -m enrichment.acquire.istanbul_zinbun --cdli ../cdli.jsonl.gz`
checks 25 editions in volumes 14, 18, 21 and 34/2 against BDTNS and
ORACC. The 10 entries for volume 18 include four Istanbul tablets.
The BDTNS bibliography credits both Fatma Yıldız and Kazuya Maekawa.
For P142605 the two authorities agree on p. 103, whereas CDLI cites
p. 102. For P142607 the CDLI range extends through plate 4 and BDTNS
specifies plate 1. The source fields retain both readings.

Kyoto’s [volume 18 index](https://repository.kulib.kyoto-u.ac.jp/handle/2433/298992)
had zero archived items on 2026-12-27. Its [volume 34/2 record](https://repository.kulib.kyoto-u.ac.jp/handle/2433/48783)
gives March 2000, where the CDLI and BDTNS links give 1999. Kyoto
supplies metadata only. The optional `--kyoto ../cache/istanbul/zinbun-34.json`
checks the repository date and rights against the public [issue index](https://repository.kulib.kyoto-u.ac.jp/server/api/discover/search/objects?scope=9b142b52-67bc-4a3e-8f12-6036d4900234&size=10).

## Legal records in Marrocchi Savoi

`python3 -m enrichment.acquire.istanbul_savoi --cdli ../cdli.jsonl.gz`
checks six citations in Andrea Rebecca Marrocchi Savoi’s
[*Legami d’argilla*](https://hdl.handle.net/11573/1722315), Sapienza
Università di Roma, 2024. The publicly indexed excerpts identify
the case of Nin-hilisu in ITT 2 3547, the opening of RTC 288 and
four Istanbul records in the table preceding the transliterations.
The [PDF page 45](https://iris.uniroma1.it/bitstream/11573/1722315/1/Tesi_dottorato_MarrocchiSavoi.pdf#page=45)
table lists ITT 5 6837 without the uncertain second component in CDLI.
The author’s rights are reserved. These are excerpt-level citations.
The repository returned HTTP 403 for the policy check on 2026-12-27.

## Recueil de travaux, volume 19

`python3 -m enrichment.acquire.istanbul_rt19 --cdli ../cdli.jsonl.gz`
uses the local BDTNS, remarks, ORACC and ITT evidence. The optional
`--ocr ../cache/istanbul/rt19.txt --index ../cache/istanbul/rt19-pages.json --folios ../cache/istanbul`
checks the [OCR](https://archive.org/download/recueildetravaux00mas/recueildetravaux00mas_djvu.txt),
[page index](https://archive.org/download/recueildetravaux00mas/recueildetravaux00mas_page_numbers.json)
and seven folios of the [Harold B. Lee Library scan](https://archive.org/details/recueildetravaux00mas)
at the Internet Archive, sponsored by Brigham Young University.
The images were checked on 2026-12-27 via the public page URLs
`https://archive.org/download/recueildetravaux00mas/page/n{leaf-1}.jpg`
and saved as `rt19-{printed page}.jpg`. The bound volume contains
the 1897 issue. The printed and scan page numbers differ.

The eight CDLI references and three related citations span two studies.

- Vincent Scheil, *Notes d’épigraphie et d’archéologie assyriennes*,
  pp. 44–64. On [p. 49](https://archive.org/details/recueildetravaux00mas/page/n60/mode/1up)
  the name at no. 5 is Ur-Bau, against Ur-Adad in the ITT seal index.
  [Page 50](https://archive.org/details/recueildetravaux00mas/page/n61/mode/1up)
  contains nos. 7–9. The three lines of no. 8 match the seal of
  P132345, for which the BDTNS note on P128382 proposes a link.
  This association remains a candidate.
- On [p. 51](https://archive.org/details/recueildetravaux00mas/page/n62/mode/1up)
  Scheil cites the cadastral tablet 1107, given to the Constantinople
  museum by M. Calawassi of Chatra. The number, office and year
  formula agree with P128569. The prefixes in CDLI and BDTNS differ.
- The [two closing formulas](https://archive.org/details/recueildetravaux00mas/page/n73/mode/1up)
  on pp. 62–63 are printed without numbers. Scheil identifies Djokha
  as the source. The records P128383 and P128384 remain in scope,
  with the Umma attribution explicitly recorded.
- François Thureau-Dangin, *Le culte des rois dans la période
  prébabylonienne*, pp. 185–187. His [recollected height](https://archive.org/details/recueildetravaux00mas/page/n204/mode/1up)
  of 5–6 cm for P110663 differs from 40 mm in ITT II/1. His
  [copy and French translation](https://archive.org/details/recueildetravaux00mas/page/n205/mode/1up)
  appear on p. 186. The same page’s second note refers to museum
  no. 737. P110606 is a candidate for this reference.

## Early collections

These modules accept `--cdli ../cdli.jsonl.gz` and an optional `--pdf`
argument to check scan digests and page anchors. Both were checked on
2026-12-27. The URLs preserve the original plate labels and the
corresponding PDF pages.

- `istanbul_hilprecht` uses Hermann V. Hilprecht’s
  [*Old Babylonian Inscriptions Chiefly from Nippur*, II](https://archive.org/details/old-babylonian-inscriptions-chiefly-from-nippur-part-ii-plates-36-70-and-xvi-xxx)
  (Philadelphia 1896). The [preface, pp. 12–13](https://archive.org/download/old-babylonian-inscriptions-chiefly-from-nippur-part-ii-plates-36-70-and-xvi-xxx/Old%20babylonian%20inscriptions%2C%20chiefly%20from%20Nippur%2C%20part%20II%20Plates%2036-70%20and%20XVI-XXX.pdf#page=10)
  records the gift of nos. 124 and 126 to the Imperial Ottoman Museum.
  The [description, p. 63](https://archive.org/download/old-babylonian-inscriptions-chiefly-from-nippur-part-ii-plates-36-70-and-xvi-xxx/Old%20babylonian%20inscriptions%2C%20chiefly%20from%20Nippur%2C%20part%20II%20Plates%2036-70%20and%20XVI-XXX.pdf#page=61)
  gives their Rifat Bey collection numbers, 242 and 256. The second
  is P105554, catalogued as Ist — in CDLI. For P132415 the printed
  dimensions are 20.1 × 18.5 × 4.3 cm. The 1911 catalogue records
  105 × 160 mm for a fragment. Each tablet has two plate links.
- `istanbul_trouvaille` uses Henri de Genouillac’s
  [*La trouvaille de Dréhem*](https://archive.org/details/latrouvaillededr00genouoft),
  Paris 1911. The Toronto scan has both faces of no. 59 on
  [plate XII](https://archive.org/download/latrouvaillededr00genouoft/latrouvaillededr00genouoft.pdf#page=55)
  and no. 63 on [plate XIV](https://archive.org/download/latrouvaillededr00genouoft/latrouvaillededr00genouoft.pdf#page=59).
  The introduction describes the collection as a group. No. 59
  has a Tello month according to p. 16. For no. 63, P141771,
  CDLI tentatively gives Girsu. Both ePSD2 and BDTNS give Umma and
  differ from CDLI on the date.

## Remaining edition links

`python3 -m enrichment.acquire.istanbul_remaining --cdli ../cdli.jsonl.gz`
uses the local BDTNS, ORACC and literature-page evidence for 29
additional Istanbul records. It covers the four numbered AnOr 45
entries for L 8937–8940, AOAT 25 no. 13, the two MVN 14 records,
five PDT 2 items, three Dantinne references, four MIO numbers in
RA 19 p. 44, four UNT entries, NG 2 no. 152, Akkadica 42 pp. 22–23,
the ITT 2 label 3912bis and three records without CDLI ATF.
The publication formats come from the corresponding BDTNS entries.
The historical publications in this subset were not available for
direct comparison.

- The Dantinne references preserve the Vd and Th labels, with the
  unresolved 1900 and 1912? dates. For P126173 and P126634 CDLI tentatively
  gives Girsu and BDTNS gives Puzriš-Dagān. The ePSD2 catalogue gives
  Girsu for the first and Puzriš-Dagan for the second. P126302 is PDT 2 947, with a
  secondary reference to 946.
- The heading of P499938 gives 3959, but the catalogue and ORACC
  identify 3912bis. P110984, P133108 and P499938 have separate seal
  numbers. The [plate II image](https://archive.org/details/p1inventairedestab02consuoft/page/n80/mode/1up)
  remains a candidate for P499938.
- P274317 and P274435 have the unidentified seal placeholder.
  BDTNS reports a photograph of L 10065 on ITT 5 plate I.
  P429435 is catalogued without ATF and has an interpretive CDLI
  comment about the work total.

The Istanbul, Jagersma and Sallaberger evidence files together cover
5,014 of 5,537 Istanbul records, including all 1,496 without CDLI ATF.
The 523 outside that group have ITT 3 or ITT 5 designations. Public
scans of the relevant catalogue pages were unavailable in this pass.
These counts apply to these sources alone. Other evidence layers
provide additional links.
