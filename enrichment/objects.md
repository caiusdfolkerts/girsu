# Reading the object and document fields

The entry separates the physical description, marks, holdings and acquisition history (`object`) from the chronology, language, script, genre and other documentary evidence (`document`). A P number can also designate a composite, a seal or an earlier catalogue entry. A CDLI redirect names its destination without importing that destination’s description.

To trace a field in a local catalogue, use the same database build throughout.

```python
from enrichment import Catalogue
from enrichment.objects import sections

with Catalogue(path) as catalogue:
    record = catalogue.get("P109033")
    evidence = {row["id"]: row for row in record["evidence"]}
    for reading in sections(record)["document"]["date"]:
        print(reading["value"], [evidence[i]["source"] for i in reading["evidence"]])
```

In the reading view, competing dates and places carry source names beside
the local evidence numbers. A catalogue place can reflect an attribution
to an archive or a group of texts. An individual findspot requires separate
evidence. The [FactGrid place statements](acquire/factgrid.md#reading-the-evidence)
retain their original scope and strength when CDLI marks the origin as
uncertain. A `qualification` on those statements explains the comparison.

Each field contains readings with a value, status and evidence IDs. Matching readings can share a line. The display omits exact historical repetitions of current readings. Check the source rows for all occurrences and the review flags for disagreements. Repetition across catalogues can reflect shared sources.

- A confirmed museum link establishes an identification. Descriptions remain source assertions. Candidate readings need review and unresolved marks or dates may be placeholders. A missing field says nothing about whether an object was sealed, measured or inscribed.
- Scope defaults to the P record. Historical readings, collection or purchase groups, and observations about a component have narrower scopes. A component can also have a historical reading. Multiple eBL keys can represent competing assignments. A key alone does not establish a join.
- A component label can be a part name, an inventory, an edition label or the registration at the end of a museum URL. For P603078 the Hamburg catalogue measures 1920.107.a (tablet) separately from 1920.107.b (envelope). The two samples also have separate mineral analyses. The suffix alone does not tell which part is the tablet.
- `museum_record` gives direct item links reported by the sources. Availability can change. A collection statement alone does not establish present custody. `acquisition_context` can concern an entire batch or lot.
- `display_status` preserves the Louvre's “non exposé”. A named room or museum is recorded under `location`.
- `collection_context` reports institutional history at its stated scope. For instance, the Istanbul excavation seasons describe a group. The catalogue assigns no individual season from this account. For P100881 the review questions the Ottawa collection label and retains the historical Hiroshima attribution.
- `catalogue_title` preserves descriptive catalogue headings separately from titles of digital models or publications. The Louvre's French descriptions give selected object and decoration notes. The original inscriptions, wording and full attribution remain available in the evidence.
- `dimensions` retains reported units, order and qualifications. An optional `mm` list converts two or three unambiguous lengths in display order. Bare BDTNS numbers remain unitless even when they match CDLI. Model measurements and impression measurements have separate fields. Check scope before comparing sizes.
- BDTNS sometimes labels tablet and case separately. An unnamed measurement stays unassigned. On P234808 eBL marks KM.89015 as the envelope and also gives its counterpart KM-85-10.4 as the accession. Its 4.7 × 3.7 cm reading leaves the measured part uncertain. BDTNS prints 47×37 for the tablet and 51×45×26 for the envelope, with no unit.
- [BDTNS 193566](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=193566) gives “Edinburgh 04” in the Measurements field for P453047. This survives as an unresolved object note. Incomplete strings such as `160××` and apparent letter forms such as `48×40×l9` remain candidate measurements in their original spelling.
- Repeated Louvre axes under one component number stay together, in museum order. For P109077 the A entry gives two heights. The B entry supplies no separate dimensions. The report retains the museum key without pairing the axes or assigning either height to a specific part.
- `seal_code` preserves source codes. Seal information about a carrier is separate from identification of the seal itself.
- On a composite seal record, `seal_carrier` identifies historical readings about the carrier of an impression. For P456388, Delaporte’s date concerns the envelope AO 4627.
- A structured BDTNS correction qualifies the specific disputed readings across current and earlier catalogues. For P317503 the proposed messenger genre and AS02.01 dating are candidates. The general administrative classification remains an assertion. For P317081 the BDTNS reading of a photograph has its own source and scope.
- For P109033, BDTNS gives AOTc 311 as an accession and the Louvre gives it as an excavation number. CDLI lists `Amar-Suen.08.06.00` under dates referenced. The date field preserves the BDTNS reading `AS08+ - 06 - 00` alongside the historical `AS08 - 06 - 00`. The plus sign is significant. No day has been supplied and no regnal year has been converted into an absolute date.

## Reading dates and provenance

The date attached to an object, a date mentioned in the document and a
year name in a modern edition can differ. `date` and `dates_referenced`
record the supplied values. A `date_note` can qualify a single reading.
For example, P100162 gives XI in the CDLI literal and in BDTNS. A shared
CDLI date table specifies an intercalation. That qualification has its
own evidence and candidate status. A zero day stays unspecified.

The [calendar index](acquire/date_lines.py) records whole numbered
expressions, including their component, surface, column, line label
and offset. It preserves restorations, damage and signs supplied by the
editor. A month name can occur in an account's body or be used in more
than one calendar. [Sallaberger 1993 I, pp. 9–10](https://epub.ub.uni-muenchen.de/6382/1/6382.pdf#page=26)
gives the calendar comparison. In the case of Simurrum, [Molina 2023,
pp. 285–286, AMB-02a](https://www.academia.edu/115342260/_I_nomi_di_anno_in_F_Pomponio_ed_Il_regno_della_Terza_Dinastia_di_Ur_Studi_Semitici_NS_25_Roma_2023_pp_259_298)
allows Šulgi 25, 32 or 44 and Ibbi-Suen 3. Finding the short formula
alone cannot decide between those years. A [citation of the particular
tablet](acquire/paris_years.py) is distinguished from a general parallel.

The [eBL ruler table](acquire/ebl_dates.py) uses the source's full ruler
keys, including the decimal values. An attribution to a later dynasty on
an Ur III record prompts review. A historical use of Bur-Sin and the
modern eBL key for Bur-Sin of Isin cannot be substituted automatically.

A place attached to an edition, an archive and an excavated object may
have different meanings. The comparison of CDLI, BDTNS, ePSD2 and
individual eBL records preserves differences and qualification marks.
For P105706 even a matching external database label cannot decide
between Girsu and Nippur. See the [source-specific checks](acquire/concordance.py).

## Comparing measurements

`measurement_audit` cites the source dataset and line of each reading.
`original` retains the full field. The review separates a disputed axis
from the remaining figures in the entry. On P109969 the ISAC third figure
of 136 mm and eBL thickness of 13.6 cm are candidates. The two face
measurements remain assertions. [HLC I p. 22 no. 91](https://archive.org/details/haverfordlibrary01bartuoft/page/n31/mode/1up)
reports 1⅛ inches. No replacement digit or conversion of bare BDTNS
figures is supplied. An earlier CDLI reading inherits a qualification
only when the mark, named axes and all the figures agree.

An automatic warning requires a difference of at least 5 mm and at least
20 percent of the larger figure. Sorting rectangular sides allows for
rotation. The axis labels describe this comparison. With unlabelled
triples, a thickness comparison uses the shortest side only when it is
the third figure. A difference confined to thickness can reflect the
position of the measurement. Check the original description before
inferring a transcription error. A reviewed objection appears separately
as `measurement_qualification`. Candidate reports stay out of automatic
comparisons, even when the original has explicit units.

- [HLC I p. 20 no. 37](https://archive.org/details/haverfordlibrary01bartuoft/page/n29/mode/1up)
  distinguishes diameter, centre thickness and edge thickness on P109915.
  Only matching named axes enter the comparison. The ISAC catalogue gives
  diameter and thickness where eBL uses length and width. Different
  thickness conventions may explain part of the difference on P109945.
- [HLC II p. 31 no. 71](https://archive.org/details/haverfordlibrary02bartuoft/page/n34/mode/1up)
  reports a tablet and just the case length. BDTNS 000947 and 000948
  repeat 123×91×30 on different marks. This reading is disputed on
  P109949. On P109950 the measured part of the composite remains open.
- [Berens no. 29](https://archive.org/details/babyloniantablet00pinc/page/n50/mode/1up)
  describes a probably cased object and distinguishes maximum thickness
  from average thickness at the edge. Nos. 26, 31 and 46 report unopened
  cases. Agreement of the eBL figures with the published sizes establishes
  no independent assignment to a measured part.
