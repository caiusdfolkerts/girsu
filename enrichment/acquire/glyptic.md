# Seal impressions, envelopes and material studies

The six study exports cover 179 distinct P numbers of the 30,256 in the
Girsu corpus. Ten have no registered ATF. The 182 observations include
separate studies of the same P number. The accompanying seal audit covers
the whole corpus and emits a row only where there is relevant evidence.

Read each row with its publication and locator. A confirmed match identifies
the cited object. A proposed reading, date, provenance or identification
can still be uncertain. The evidence distinguishes the cylinder, its
impression on a carrier, and a composite record. A documentary reference
to sealing need not describe a preserved impression. All comparisons retain
separate records, including rejected matches. An unidentified link is
identified by its link number alone.

## Rebuild

Run from the repository root with Python 3.11 or later. The study exports
and flags use the packaged evidence. Regenerating the section index also
requires the registered originals in the Girsu repository. No network
access is required.

```sh
python3 -m enrichment.acquire.glyptic
python3 -m enrichment.acquire.glyptic_material
python3 -m enrichment.acquire.glyptic_marks
python3 -m enrichment.acquire.glyptic_legal
python3 -m enrichment.acquire.glyptic_envelopes
python3 -m enrichment.acquire.glyptic_loans
python3 -m enrichment.acquire.seal_sections --repository .
python3 -m enrichment.acquire.glyptic_flags
python3 -m unittest enrichment.tests.test_glyptic enrichment.tests.test_seal_reviews
```

All six study exports check the reviewed item references against CDLI.
The material study also uses the British Museum and Hamburg museum files.
The legal editions use the British Museum registrations. The marks and
envelope studies check additional collection, Delaporte and ePSD2 records.
See the scripts for the original identifiers, locators, and distinct
conventions for printed and catalogue numbers. Use `--output` to change the
destination. The default inputs are in `enrichment/evidence`.

For optional source verification add `--cache DIRECTORY` to the following
three commands. Provide the original PDFs under the names below, with
Poppler's `pdftotext` and `pdfimages` on the path. The code checks SHA-256
before reading the files. A revised publication needs a fresh review.

- `glyptic` checks `avar.pdf` and `NABU-1989-3.pdf`, `NABU-2006-3.pdf`,
  `NABU-2019-4.pdf` and `NABU-2026-3.pdf` for item and page anchors.
- `glyptic_envelopes` checks `NABU-2018-3.pdf` and the photograph on PDF
  page 11, printed p. 101.
- `glyptic_loans` checks `notizia.pdf` for every item, date, quantity,
  seal label and collation marker in the two tables.

The reviewed factual selections and their anchors are in the Python
modules. For the other publications follow the page and figure references
in the records. The checks verify the matches and selected source fields.
Scene descriptions and interpretations come from the cited authors.

## Studies and sources

The sources were checked on 27 December 2026. Cite the corresponding
authors, publications and individual record URLs. The exports contain
bibliographic references, selected factual observations and links. Copies,
photographs, scans, article text, transliterations and translations remain
with their respective rights holders. A link to an image or scan report
does not establish the availability of the raw imaging data.

### Seals and impressions

`glyptic` contains 25 observations. The physical match for P492207
connects an impression on AO 4213 to BM 18830, outside this corpus.
Waetzoldt credits Eva Braun's comparison. Dahl reports a subsequent
image check and discusses the earlier reservation. Dahl rejects a match
between Buchanan 466 and the impressions on P108776 and P109373.
The two distinct dedications and scenes cited for P477993 and P119663
remain separate. [Waetzoldt 1989/79](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-1989-3.pdf#page=23)
[Jacob L. Dahl, AVAR 3/2, pp. 200–201, 245 and 248–249](https://www.avarjournal.com/avar/article/download/2851/2073/9303#page=6)

The discussion of P145897 concerns a potential personal connection.
The illustration is of the separate seal. Molina tentatively identifies
ad hoc seals on P129981 and P423472. The latter is listed under uncertain
provenance. With `--cache`, the importer checks all 57 BDTNS numbers in
the note against the confirmed concordance, including those outside the
Girsu heading. The name cited on P110590 is an onomastic
parallel. [Owen 2019/92](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2019-4.pdf#page=13)
[Molina 2026/104](https://sepoa.fr/wp/wp-content/uploads/2026/10/NABU-2026-3.pdf#page=36)
[Verderame 2006/54](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2006-3.pdf#page=2)

Brenner 004, P465346, has a numbered photograph, reading and translation.
The study records measurements for two openings and reports microscopic
and CT examination. [Klein and Brenner, BiOr 70, A4 and C4](https://doi.org/10.2143/BIOR.70.5.3013234)
[Author copy](https://www.academia.edu/37182283/BIOR700506_Klein_Brenner_pdf)

The two Leiden editions distinguish the envelope and inner quantities.
For LB 2720, P525003, the authors' date, carrier description and seal
reading differ from the catalogue or registered edition. For LB 2640,
P525001, the Delft report lacks the inventory. The reported collection,
parties and quantities suggest a possible match. [Ngan-Tillard and de Boer, BiOr 75](https://doi.org/10.2143/BIOR.75.3.3285888)
[Jos Wassink, Delft Outlook](https://www.tudelft.nl/en/delft-outlook/articles/cuneiform-in-a-scanner/)

Patterson compares titles on four tablets and their impressions. His
reading of P133055 includes the military designation on the seal.
His discussion of P108504 cites the governor's authorization in the
text. His proposed date for P131349 uses the chronology of other
impressions and remains a candidate. [Daniel William Patterson, dissertation, pp. 234, 324, 491, 493–494 and 523–524](https://www.academia.edu/38149336/Patterson_2018_Elements_of_the_Neo_Sumerian_Military_pdf)

### Material and photographic evidence

`glyptic_material` includes 21 observations. Four Hamburg P numbers
account for seven X-ray powder diffraction samples. Each carries its
museum component ID and the combined weight percent of four clay
minerals as reported in table 2. Figure 2g illustrates P603078. The
question marks in the reported provenance of P603084 and P603087
remain visible. [Cameli Manzo, Földi, Jáka-Sövegjártó and Etter, npj Heritage Science 13, 605](https://doi.org/10.1038/s40494-025-02182-z)
[Checked copy](https://www.researchgate.net/publication/397967703_A_synchrotron_X-ray_powder_diffraction_study_of_cuneiform_clay_artefacts)
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The British Museum references concern tablet manufacture, later
writing and the placement of tablets within envelopes. The panel
labelled BM 13059a remains a candidate for P129807. Taylor describes
P206679 as a sealed blank. Widell discusses the generality of the
construction technique illustrated by P208254. Figure panel positions
are distinct from the faces of the objects. [Taylor and Cartwright, Scienze dell’Antichità 17](https://www.academia.edu/2225793/The_making_and_re_making_of_clay_tablets)
[Taylor, Oxford Handbook of Cuneiform Culture, chapter 1](https://www.academia.edu/2216869/Tablets_as_artefacts_scribes_as_artisans)
[Widell, Supplements to the Journal of Ancient Civilizations 7](https://www.academia.edu/51706347/Administrative_and_Archival_Procedures_in_Early_Babylonia_With_an_Addendum_on_the_Implications_on_Sealing_Practices)

### Marking tools and legal editions

`glyptic_marks` records 26 observations. Six Ur III editions come
from appendix nos. 2–7. The first entry is Sargonic and outside this
selection. Ten references concern implements and marks. The commentary
on no. 7 cites nine further carriers of S003129, including a candidate
for BM 24905a. The composite P455839 retains the separate reference
to AO 4623. [Remco de Maaijer, Fs Veenhof, pp. 301–324](https://www.academia.edu/1789898/Late_Third_Millennium_Identifying_Marks)

`glyptic_legal` gives the six editions, English translations and
copies on pp. 182–184. The British Museum registration check expands
the two-digit year to the nineteenth century. Dimensions follow the
printed order of height, width and thickness. [Manuel Molina, Fs Pettinato, pp. 175–184](https://www.academia.edu/10126758/)

### Closed envelopes and comparisons

`glyptic_envelopes` covers 22 records. Fiette publishes a
transliteration and French translation of P512843 with multiple
photographs of the envelope. The proposed recipient is uncertain.
The description of the scene belongs to the impression and the
associated composite. Three carriers share S004994 in CDLI. Fiette
distinguishes the presentation scene on P114426 from the aniconic
seal on P111027 and P141835. The author also proposes Umma for
BM 27803a. The missing suffix and different seal codes leave the
association with P205333 uncertain. [Baptiste Fiette, NABU 2018/60, pp. 100–103](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2018-3.pdf#page=10)

Two onomastic comparisons preserve the distinction between a
proposed identification and a rejected one. P107085 has an English
translation credited to an anonymous reviewer. [Christina Tsouparopoulou, JCS 60, p. 12](https://doi.org/10.1086/jcs25608618)

### Barley loans

`glyptic_loans` extracts and reorganizes facts from all 83 entries
in tables 10 and 11. The source is Palmiro Notizia, *Institutional
Lending Practices in the Ur III Period*, ZA 112/2 (2022), pp. 154–183,
© 2022 Palmiro Notizia, published by De Gruyter. [Article](https://doi.org/10.1515/za-2022-0001)
[Checked PDF](https://d-nb.info/1273769201/34#page=21)
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The barley field preserves the order of the quantities and parentheses.
The two-month period of MVN 12, 333 crosses a printed line break.
Nine rows carry a collation marker. The 43 explicit legend labels
include 38 named, four illegible and one royal. A missing label means
only that the table has no such label. The discussion of BM 21296
reports an impression on a lost envelope.

The date comparison uses explicit year and month fields and distinguishes
the intercalary month. Four year differences and one month difference
are flagged. In seven cases the comparison extends only to the year.
The article's own month differences for SAT 1, 328 and BM 25960
are recorded separately. Three inventory suffix differences retain
the exact publication anchors. Page 162 distinguishes two transactions
with matching quantities, while n. 17 allows a two-stage procedure.
The named official in two receipts on p. 164 is a reported common
sealer. The comparison does not imply a shared physical seal.

## Disputed CDLI impressions

[The event checks](seal_reviews.py) compare the carrier, composite, seal
number and CDLI event ID. The resulting candidate status applies to both
directions and to the comparison with the registered text. It leaves the
older attributions in their own catalogues.

* Events 733058–733068 link eleven carriers to [P458868](https://cdli.earth/artifacts/458868),
  S006158. The ePSD2 legends on all eleven name Ur-Lamma. The registered
  composite and [ETCSRI Q004347](https://oracc.museum.upenn.edu/etcsri/Q004347)
  name Ur-Šulpae, son of Lani, as on P121768. Earlier CDLI records and
  RDF give P458429, S005719. The readings of the title also vary.
  [P203235](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P203235)
  has di-ku₅ in ePSD2 and a damaged ša₃-tam in the registered text.
* On [P204506](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P204506)
  the name ma-an-šum₂-na agrees with the earlier P456482. Event 726763
  gives P455746, whose registered name is lu₂-uš-gi-na.
  [P207675](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P207675)
  has Ur-Baba as on the earlier P525370. Event 726755 gives P457725
  with Ur-Lamma. Its patronymic agrees more closely with the carrier,
  so the evidence for P525370 is mixed.
* Event 319275 associates P318768 with P458878, S006168. The damaged
  reading of the title on the carrier and ePSD2 support ša₃-tam, as
  on the registered P458878. The CDLI genre note gives di-ku₅, as on
  the registered P478011. See Firth's note on
  [P478011](https://cdli.earth/artifacts/478011) and the separate
  [ETCSRI exemplar evidence](oracc.md).

## Derived seal audit

`glyptic_flags` reads `cdli`, `girsu`, `seal_sections`, `specialist_seals`,
`oracc` and `bdtns` from the directory supplied by `--inputs`. Rebuild it
after updating any of these files. Each row points to the underlying
catalogue snapshot, link IDs and, where available, the registered ATF
digest and ORACC project. BDTNS source URLs, dates, digests and association
statuses remain attached to each observation. The zero-based indices of
seal credits refer to the contributor array in the corresponding BDTNS
row. Keep the original credits and reuse conditions with the data.
[BDTNS credits and reuse](bdtns.md) [ORACC projects](oracc.md)
[Section indexes](specialist.md)

The audit selects records with an impression link, registered seal marker,
ORACC seal section, BDTNS S code or seal-specific credit. A CDLI seal
state also qualifies when a BDTNS seal observation exists. A bare N in
BDTNS alone adds no cross-check. The source codes retain their uncertainty.

- CDLI counts links, including unidentified links. The dummy record
  P533185 and code S999999 never supply an identified seal.
- Registered ATF counts `@seal` sections. A `@column` heading continues
  the same section. Its line number is included in the original range.
  The next seal, envelope or other structural marker ends the section.
  ORACC counts seal portions.
  A zero means the edition exists and has no such section. A missing
  field means that the edition is unavailable. Counts of sections with
  forms or words are independent of the total section counts.
- A single confirmed BDTNS association with an explicit unqualified
  number in parentheses supplies a count. A bare S, a question mark
  or several associations supply no such count.
- `positive_counts` compares only positive values. Equality describes
  counts in different units. An empty marker may occupy a section and an
  unidentified link may duplicate another impression. No comparison
  asserts a number of cylinders or assigns a person.

For example, P112980 has four identified links and one unidentified
link. Its five registered markers include four with forms. ORACC has
four sections. P108802 has three populated sections in both editions.
The registered sections have eight, eight and three numbered lines,
matching P458734, P458815 and P457692 in that order.
P131537 has an N code alongside a seal transliteration credit. These
are checks on the catalogue and edition records, with no change to
the underlying observations.

The 29 December 2026 comparison of 4,189 registered seal sections included
206 with column headings. Retaining those columns recovered 144 matches,
bringing the total to 2,956 matching CDLI links. There were 23 records
with different numbers of populated sections among carriers with sections
in both editions. A carrier with a section in just one edition is outside
that particular comparison. These totals depend on the input versions.
