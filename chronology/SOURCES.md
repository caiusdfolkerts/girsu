# Catalogue dates in the Girsu release

The tablet [P204239](https://cdli.earth/artifacts/204239) illustrates why the catalogues must remain separate. On reverse 4, both CDLI and [ePSD2](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P204239) read the year in which Amar-Suen became king. The current CDLI page gives Amar-Suen 1, month 11 under **Dates Referenced**. Its 2022 export gives the same value in both date fields. The [BDTNS entry 055101](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=055101), the 2021 BDTNS export and ePSD2 all label the text Ibbi-Suen 1, month 11. Counting catalogue labels would give the wrong impression of independent evidence. These public pages were checked on 26 December 2026. The observations concern editions and metadata. No fresh reading of the tablet was made.

## Data and attribution

* [Database of Neo-Sumerian Texts](https://bdtns.cesga.es/), © Manuel Molina Martos, CSIC, via the [Sumerian Networks archive](https://github.com/niekveldhuis/sumnet/blob/5a574dfed8d58d8c339af6cd62c3175968d40d44/QUERY_catalogue.txt). The Git commit dates to 12 April 2021. It establishes an archive date for the export. [Part I](https://niekveldhuis.github.io/sumnet/PartI-ExtractLemmatizationfromJSON.html) describes its 101,390 rows and linkage via CDLI numbers. The [BDTNS notice](https://bdtns.cesga.es/extras/doc/2011_12_20_Copyright_BDTNS.pdf) permits non-profit teaching, learning and research use of material under Molina's copyright with acknowledgement and proper source citation. Other owners' conditions remain applicable.
* [Cuneiform Digital Library Initiative](https://cdli.earth/), [catalogue committed 23 August 2022](https://github.com/cdli-gh/data/blob/f90ba9d295c1266bde300c0ea8ea4442a8158d3d/cdli_cat.csv). The [archive](https://github.com/cdli-gh/data) states that its last update was August 2022. The [terms](https://cdli.earth/terms-of-use) request acknowledgement and a link for substantial reuse of text in academic work. No images are used.
* [CDLI search](https://cdli.earth/search), CSV export of 26 December 2026. Compare the [metadata fields](https://cdli.earth/docs/artifact-metadata-fields#dates) with the chronology panel of [P205328](https://cdli.earth/artifacts/205328). The field `dates` supplies Dates Referenced. Keep it separate from `alternative_years`. This export supplies no separate date of origin.
* [ePSD2, Ur III administrative texts](https://oracc.museum.upenn.edu/epsd2/admin/ur3/), [Oracc JSON archive](https://oracc.museum.upenn.edu/json/epsd2-admin-ur3.zip), member `epsd2/admin/ur3/catalogue.json`. Its UTC timestamp is 2022-12-07T11:48:26. The file declares [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) and contains 80,181 members. The download URL can change in place. Verify its digest before rebuilding. The [project history](https://oracc.museum.upenn.edu/epsd2/news/index.html) documents imports from CDLI and BDTNS. A project link in a record does not establish who assigned each date.
* [ePSD2 joint catalogue](https://oracc.museum.upenn.edu/json/epsd2-catalogue.zip), member `epsd2/catalogue/catalogue.json`, 2023-01-19T23:12:39 UTC, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The 157,930 members cover many projects. Across the two registry populations below, all 18,488 IDs shared with the 2022 specialist export agree in every extracted field. Keep the 2022 series intact as `oracc` and take only the additional 11,526 IDs as `oracc_extra`. The latter locator combines the record's project and member key, for example `cdli:P362236`. The project label does not date the underlying record.

The [source definitions](catalogues.py) give the download hashes and fields. The [extractor](extract.py) matches BDTNS `CDLI_no`, CDLI `id_text` (2022) or `artifact_id` (2026) as a six-digit P-number, and the ePSD2 member key. The CDLI column named `id` is an internal row key. The tabular locator counts CSV records with header 1. Preserve leading zeros, split identifications, blank dates and differing proveniences. No links were inferred from museum numbers.

### Reproducing the extracts

The included extracts suffice for all builds and tests. To check them against the original downloads, put `QUERY_catalogue.txt`, `cdli_cat.csv`, `epsd2-admin-ur3.zip`, `epsd2-catalogue.zip` and `cdli-2026.csv` in one directory and run `python3 -m chronology.extract DOWNLOADS OUTPUT`. Each input must match its SHA-256. A new search may differ from the frozen files.

For `cdli-2026.csv` use the search URL in [catalogues.py](catalogues.py) with `Accept: text/csv`, following the `Link` header for the next page as in the [CDLI client](https://github.com/cdli-gh/framework-api-client). The Girsu, Ur III query returned 31 pages with 30,227 distinct IDs in increasing order. Concatenate the unmodified bytes in page order, omitting only the first line through LF on pages after the first. The resulting SHA-256 was `f943fed62bacfe42f3a2875a604894fac651a27af838de188da51331d6ed364d`. Append the [individual CSV for P134572](https://cdli.earth/artifacts/134572/csv), also omitting the header. Its hash with header was `3d8c8b36b965b537b94aaea4d83ea4ec4256ff76f742e990098752ae712b4b87`. This one current source had moved to an uncertain Nippur provenience. Three search hits fall outside both Girsu ID lists.

## Scope of the comparison

The release contains 19,208 registered sources and 11,048 additional catalogue-only IDs. The two sets are disjoint. The table counts rows and distinct P-numbers matched **directly**. A nonempty date can consist entirely of placeholders.

| Snapshot | Registered rows | Registered IDs | Registered rows with nonempty origin | Catalogue-only IDs |
| --- | ---: | ---: | ---: | ---: |
| BDTNS 2021 | 16,906 | 16,902 | 15,966 | 9,268 |
| CDLI 2022 | 19,195 | 19,195 | 16,929 | 10,982 |
| ePSD2 2022 | 18,430 | 18,430 | 16,467 | 60 |
| ePSD2 2023 supplement | 629 | 629 | 485 | 10,897 |
| CDLI 2026 | 19,208 | 19,208 | — | 11,017 |

Of the 601 additional **current** records, 462 have a nonempty origin. For 240 there is a numerical origin year where the other exports have none under that P-number. In [P361899](https://cdli.earth/artifacts/361899) the supplementary AS01 agrees with the closing year. In [P499198](https://cdli.earth/artifacts/499198) the supplement has SH47 VII, matching the written Šulgi festival. Both earlier catalogues have XI.

Four P-numbers have two BDTNS assignments apiece in the 2021 file. P120218, P134254 and P248978 each have differing raw dates. P135253 has identical dates but two BDTNS numbers. Among registered sources with matching P and BDTNS identifiers, the BDTNS and ePSD2 strings differ 3,224 times. That figure includes changes in notation. It cannot be used as a count of historical disagreements.

For 842 registered P-numbers CDLI 2022 `date_of_origin` differs from `dates_referenced`. Another field, `alternative_years`, is populated in 522 registered records. Keep these fields, the accounting period and date remarks distinct. In P100856 the same year, IS03, occurs as the origin and among the alternatives. Repetition adds no support.

### CDLI 2026 qualifications

All 18,409 current sources have a direct match. Of these, 16,718 have a nonempty reference field and 515 have alternative years. The 18,399 shared records include 386 reference fields that differ from 2022, of which 334 had been blank. In both exports the 255-character fields for P117152, P127824 and P128061 break off mid-date or mid-note. The final assignment carries `possibly_truncated`.

The [extract](refs/cdli_2026.csv.gz) preserves the designation, linked BDTNS numbers in order, and flags and comments on provenience and period. The 314 uncertain proveniences and explicit doubts in the comments qualify the local calendar convention. Two period flags, 55 further period queries in comments and two flags for suspected inauthenticity qualify the affected objects. These cautions report CDLI metadata. The 15 school-text flags are available for inspection without changing the reading. No link to a second BDTNS number by itself transfers a date.

## Indirect references

The [linked rows](refs/linked.csv.gz) keep `original_id`, the earlier P-number field, and `link_ref`, the basis for the match. These rows supply external attributions only. Only directly matched records enter the calendar preference and the individual catalogue comparisons.

**Publication.** [Földi and Molina, CDLB 2023/3 §§1, 4](https://cdli.earth/articles/cdlb/2023-3) identify the collections of the anonymous Nisaba 33 editions. The joint catalogue links P362236 to [BDTNS 204348](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204348), no. 459, PUL Ex 781, with `SH44//IS03+`. The 2021 export had that edition under P517634 with IS03. [CDLI](https://cdli.earth/artifacts/362236) lists P517634 as retired, cites IS03 and still links P362236 to the early collection entry 164965.

Require a single supplement identification, an exact edition number and one shared earlier P-number in all three older catalogues. The BDTNS number must agree. Check the publication again on the first line of the bound witness. This yields 331 current texts. All 331 earlier ePSD2 origins equal their CDLI counterparts. In [P361899](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204757), no. 869, the earlier ID is P518044. [BDTNS 204817](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204817) leaves no. 929 undated, as does the supplement. P361961 retains the earlier SH26 or SH31 proposals under P518104.

**Identifier.** When the BDTNS P-number is blank, require a unique source explicitly citing the BDTNS number in CDLI or ePSD2. Where their numbers differ, also require a matching publication title. For P499308–P499311 this rejects four CDLI pointers to gallery listings. Compare [194519](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=194519) with [195019](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=195019), CTPSM 1, 033. For P377959 the title PPAC 5, 0723 agrees with [173098](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=173098), whose note corrects a museum number. All original pointers remain available.

**Equivalence.** Some earlier BDTNS rows equate two P-numbers. Their dates have the separate scope `equivalence`. For example, 006071 formerly combined P127678 and P275200. Compare today's [006071](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=006071) and [211094](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=211094), which distinguish these two. A source search can find either end of the historical equation. Count the external row once by `(authority, locator)`.

## Identity warnings

The [three warnings](refs/identity.tsv) apply only to the exact P-number and bound original hash. They qualify the date and appear on the external assignments. No witnesses are merged. Two sources carry `id_conflict:CDLI-109343` because the [June 2023 metadata update](https://cdli.earth/update-events/109343) differs from the text headers.

* [P361799](https://cdli.earth/artifacts/361799) has the 49-gur text no. 779, as in [BDTNS 204667](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204667). The update lists no. 780.
* [P362379](https://cdli.earth/artifacts/362379) displays the text with the sheep, Mekigal festival and wall formula, but labels it no. 584. The Girsu header and supplement identify no. 585. [BDTNS 204474](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204474) has 585 under P362380, Puzriš-Dagān, SH38 XI. [BDTNS 204473](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204473) gives a different text, 584, SH47 VI. Retain the registered edition. Its present P-number cannot import the other tablet's date.

The remaining warning, `id_conflict:Notizia-2022-t10`, concerns [P320170](https://cdli.earth/artifacts/320170). Its bound header and numbered lines give SEL 34–36 no. 5, the same text as [P202272](https://cdli.earth/artifacts/202272). But [Notizia 2022, table 10](https://d-nb.info/1273769201/34#page=21) distinguishes no. 4, BM 22950, from no. 5, BM 20858a. Compare [BDTNS 042993](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=042993) and [041708](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=041708). The first has a receipt by Lu-egibil, the second a seal of Alla. OR22 likewise has different texts.

On 26 December 2026 CDLI displayed no. 4 and BM 022950 for P320170, alongside the 48-gur text with Alla's seal and a reference to SH48 VII. Its 2022 row gives SH48 VIII. Retain the Girsu VII convention for the actual festival in the bound text, qualified by this conflict. The older catalogue number cannot establish use of Ur's calendar or date the loan in no. 4.

## Reading the notation

* [Steve Tinney, Date Specifications for CDLI/Oracc (2019)](https://oracc.museum.upenn.edu/doc/help/editinginatf/cdliatf/dates/) distinguishes unspecified `00` and broken `--` components. Dynasty and calendar labels can occur. Year labels can be letters. Actual exports use four-part dates, shortened dates and annotations. Keep the distinction between absent fields, zeros, dashes and BDTNS X marks. For instance, `XX01` does not identify a ruler. A bare regnal year from a catalogue with `(us2 year)` has already been placed by the cataloguer. Adding another year would shift the assignment twice.
* [Sumerian Networks, Part III](https://niekveldhuis.github.io/sumnet/PartIII-HarmonizingYearNameFormulaeandProcessingDates.html) uses the one-based regnal offsets 0, 18, 66, 75 and 84 for UN, SH, AS, SS and IS. Its chronology is a relative index. Its code also demonstrates the use of `d`, `?` and `//`. Coordinate-wise minima and maxima can invent year-month pairs that no source offers. Keep alternatives paired and preserve the original token. Ambiguous symbols, unusual days, and forms with unresolved punctuation warrant review.
* [Manuel Molina, “I nomi di anno”, Studi Semitici NS 25 (2023), pp. 259–298](https://www.academia.edu/115342260/_I_nomi_di_anno_in_F_Pomponio_ed_Il_regno_della_Terza_Dinastia_di_Ur_Studi_Semitici_NS_25_Roma_2023_pp_259_298) explains the uncertainty of starred placements and the incomplete ordering of Ur-Namma year names (pp. 259–262). Consequently `SH22*` is a proposed placement. Letter labels in different catalogues should not be equated by position in the alphabet. P101913 has 2021 BDTNS SH12, CDLI Ur-Namma.P and ePSD2 SH22*.
* Molina's 24 groups of ambiguous abbreviations (pp. 281–289) provide a check on the later year suffix `+`. Of 1,649 matching rows from the 2022 ePSD2 specialist catalogue with this mark on the year, 1,085 give a single code and 564 list multiple codes. All 58 distinct marked year strings give nonempty code sets contained in at least one of Molina's groups. This observation is consistent with editorial treatment of ambiguous year names. I found no explicit catalogue legend establishing an exact meaning of this suffix. Keep the mark, preserve the listed candidates, and avoid calculating an open date range or restoring unlisted alternatives. Day suffixes require separate consideration.
* [CDLI month list](https://cdli-gh.github.io/ur3months/month.html) and [Richard Firth, CDLJ 2016:1, §1](https://cdli.earth/articles/cdlj/2016-1) document differences among local month sequences. Preserve any explicit Reichskalender or Drehem indication. The same harvest month name occupies different positions across calendars. In the Girsu data, P106893 has 11b, P120133 has 11m, and P142843 has 11d in BDTNS. All three have an explicit `iti diri` in the registered edition. This is insufficient to identify b, m and d universally or to replace them with a generic month 13. In P115238 CDLI's origin is Šulgi 43 month 2 with an intercalation annotation, while the period starts in Šulgi 42 month 11d. The annotation alone does not establish that the final month is an intercalation.
* [P100882](https://cdli.earth/artifacts/100882) has separate tablet and envelope months. Its BDTNS 2021 month reads `09-11`, ePSD2 `09//11`, CDLI origin 11, references 09 and 11. Preserve the document parts. Neither notation licenses assigning an event to month 10.
* The [later Girsu column](https://cdli-gh.github.io/ur3months/girsu_post_sh12.html) distinguishes a tentative `11m` for `min` from `11d` for `diri`. [BDTNS 038127](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=038127) gives `11m` with `diri`, and [BDTNS 191945](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=191945) gives `11a` with differing readings on tablet and envelope. Retain the suffixes. Only an explicit `d` licenses the catalogue insertion flag.

A catalogue date can be evidence for comparison even when an entry, seal, interval or formula in that document concerns another time.

## Irregular separators and checked spellings

The parser keeps the original code in `catalogue.date`. For six 2021 BDTNS strings the record number and original spelling together identify a later, more explicit spelling checked on 26 December 2026. A `BD26` flag records this comparison on the attribution. It affects no textual reading.

| BDTNS | 2021 code | Checked spelling |
| --- | --- | --- |
| [054588](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=054588) | `IS02 - 07?] 19` | `IS02 - 07?] - 19` |
| [188299](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=188299) | `SH23 08 - 00` | `SH23 - 08 - 00` |
| [196882](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=196882) | `0000 . 08 - 28` | `0000 - 08 - 28` |
| [171503](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=171503) | `0000 . 01 - 12` | `0000 - 01 - 12` |
| [066288](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=066288) | `SH48 - XIbis - 00` | `SH48 - 11d - 00` |
| [036190](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=036190) | `SH46 - 11, - 00` | `SH46 - 11 - 00` |

In the last case, P131553, the Girsu reading contains `diri`. Both versions of the catalogue string and the textual evidence are available for comparison. [BDTNS 063114](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=063114) gives an additional period in the 2021 export with the explicit separator `to`. P315645 lines on the obverse specify X.10 and XI.20. Both endpoints retain their separate scopes.

The 2021 code `SS09 - 12d - XI` in [BDTNS 204361](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=204361) has an unparsed day. The later catalogue reads `SS09 - 12d - 00`. Neither supplies an eleventh day.

CDLI values with an extra stop after `00.00` or a missing stop between the placeholder year and a two-digit month receive the flag `irregular_separator`. The two governors' expressions `Ur-Ninmar ensi2` and `Ur-Ninsun ensi2` remain intact and unplaced. Search the raw codes for other uninterpreted expressions.

Four further codes shared by both CDLI exports have readings limited to the exact P-number and spelling. A `CAT22` flag identifies the row in the 2022 download.

* [P119729](https://cdli.earth/artifacts/119729) `--00.00..--.05.00` and [P135823](https://cdli.earth/artifacts/135823) `--.00.00.--.06.13` retain the final pairs V and VI 13. Both agree with the text, BDTNS and ePSD2. Leave the prefixes unparsed.
* In [P234838](https://cdli.earth/artifacts/234838) the reference `Šū-Suen.03.,07.00` gives SS03 VII with an intrusive comma. Compare [BDTNS 167998](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=167998) and ePSD2. The 2022 origin `07.00` stays unparsed, as does the same string at the end of the accounting period.
* In [P206300](https://cdli.earth/artifacts/206300) CDLI records XI followed by `00.00.11.00d`. The 2022 date remarks explicitly identify both XI and inserted XI. The annotation states that the cataloguer supplied them from a summary covering I through XII. The misplaced suffix offers no general rule for reading a day code.
