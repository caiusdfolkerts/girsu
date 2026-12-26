# Chronology coverage and verification

This release indexes the [Girsu snapshot at f22104f](https://github.com/caiusdfolkerts/girsu/tree/f22104f3deb148b2a05964afe0cff5b50e683e0d). All figures below count the 18,409 current sources unless otherwise specified. Three archival selections are available separately. The [machine-readable results](release.json) include input hashes and the logical database digest. The [guide](README.md) explains how to reproduce the results.

## What can be found

Of **11,068 documents** with an adopted year formula attached as a document date, **10,703 (96.70%)** have at least one numerical candidate from the text. Of these, 10,687 have a direct formula match and 16 depend on a [reviewed second edition](refs/year_editions.tsv).

| Numerical years across the document-date formulas | Documents | Qualification |
| --- | ---: | --- |
| One | 8,584 | 27 also have an unplaced alternative or a formula with no number |
| Several | 2,119 | 2,096 have alternatives on a single object. The other 23 have different years on different objects |
| None | 365 | An external origin is available for 279 |

For **6,552 documents** all formula-bearing document dates agree on one number, each with an unqualified reading and at least one unqualified link. The less restrictive test of at least one such reading and link gives 6,740. A source in that larger set may have other, conflicting or incomplete readings.

For 86 of the 365, neither the formula nor an external origin supplies a numerical year. Unnumbered Ur-Namma names can still be found by ruler. No catalogue assignment establishes the date of an entry.

The restriction to document dates matters. For example, P111344 belongs to the 86. Its damaged royal formula does not determine the closing year. An Eridu formula on a separate object admits SH28 or AS08. CDLI lists AS08 among the dates referenced.

The audit's narrower ePSD2 lookup gives 8,950 of these 11,068 (80.86%). It requires a ruler code followed by two digits other than 00 before the first date separator. The full current population has 9,191 such codes. For the other 2,118 formula-bearing documents the following breakdown separates the representation issue from the independent textual match.

| ePSD2 year representation | Sources | Parsed numerical ePSD2 year | Numerical textual candidate |
| --- | ---: | ---: | ---: |
| Single code ending in `+` | 1,038 | 1,038 | 1,025 |
| Alternatives with `//`, including marked lists | 558 | 558 | 537 |
| Other qualified codes | 50 | 50 | 34 |
| Dotted format | 8 | 8 | 8 |
| Lettered year | 14 | 0 | 5 |
| Placeholder | 144 | 0 | 46 |
| Empty origin | 31 | 0 | 27 |
| No matching record | 275 | 0 | 270 |
| **Total** | **2,118** | **1,654** | **1,952** |

The 1,654 catalogue candidates and 1,952 textual matches overlap. A plus remains attached to its original token. No interval or extra year follows from it. [Catalogue scope, symbols, qualifications and versions](SOURCES.md) · [Concordance and scholarly sources](refs/YEAR_NAMES.md)

### Object counts

The 14,495 sources with temporal objects contain 23,267 objects. There are 20,033 calendar objects, 1,925 durations, 731 intervals, 577 relative objects and one held kind. The upstream policy suppresses one canonical calendar kind, one formula and five days. All seven remain inspectable as evidence. The following counts are by adopted field across **all** roles, including objects without direct entry links.

* **Years.** 13,814 formulas, 3,514 distinct strings, 11,383 sources. There are 9,322 established single numerical matches, 1,464 possible single matches, 2,556 sets with multiple numbers and 14 with one number and an unplaced alternative. Nine further occurrences have only an unplaced identification and 449 remain unmatched. A lexical status does not settle a damaged witness or a qualified link. Five explicit `year_number` fields remain distinct from regnal years.
* **Months.** 12,967 of 13,040 named occurrences have a lexical reading (99.44%). Of these 12,108 are established under the chosen convention and 859 are possible. There are 197 objects with competing calendar slots and 428 with an insertion candidate, including bare `diri` with unknown position. Those subsets overlap the preceding counts. The 73 residuals include damaged expressions, combined names and forms for which the local lists supply no secure placement. The 43 numerical month fields include five 13s with no automatic inference of intercalation. See [calendar evidence](../docs/MONTHS.md).
* **Days.** 2,549 adopted day values survive. P111300 records 28–32 on physical lines 6, 8, 10, 13 and 15. The last two are exceptional. Its separate month VII on line 16 stays separate. P105795's `ba-zal` gives the adopted day 30, consistent with [Sallaberger 2024, p. 151](https://www.assyriologie.uni-muenchen.de/personen/professoren/sallaberger/publ_sallaberger/wasa_2024_ur.pdf#page=12). P380028 instead models a boundary plus a relative displacement. The index preserves that analysis without computing a new day.

## Comparison with catalogues

Each cell gives **disjoint sets / comparable sources**. On the textual side the sets come from document-date links. Compare numerical year candidates, single established named month slots including insertion status, and adopted days separately. On the catalogue side use direct P-number matches and parsed origins with the relevant coordinate, including annotated assignments. Month comparison requires a known base and insertion status. A source is comparable if each side supplies at least one value. Marginal agreement can involve different objects. No combination of year, month and day is constructed by this diagnostic.

| Snapshot | Years | Months | Days |
| --- | ---: | ---: | ---: |
| BDTNS 2021 | 168 / 10,141 | 247 / 7,796 | 39 / 1,244 |
| CDLI 2022 | 199 / 10,432 | 37 / 8,278 | 18 / 1,336 |
| ePSD2 2022 | 76 / 10,355 | 247 / 7,952 | 41 / 1,296 |
| ePSD2 2023 supplement | 0 / 258 | 3 / 193 | 0 / 15 |

The table keeps the [indirect links](SOURCES.md) separate. For 331 current texts a publication number in the bound original links the earlier catalogue records to the new P-number. In another 280 current sources a catalogue identifier supplies a BDTNS row with a blank P-number. Four current sources gain an origin year only through such links, including P362065, where a broken divination formula remains unresolved. Equations of P-numbers are searchable in a separate scope.

The sources share editions and some catalogue evidence informs local calendar choice. These are consistency checks. They do not measure independent historical accuracy.

* Of the month discrepancies, 108 in BDTNS and 109 in ePSD2 compare inserted XI with plain XI. P116398 line 12 explicitly has `diri`. CDLI gives `11d`. In P110988 line 12 the day reads twenty less one. The three direct catalogue labels give 9. Both the adopted 19 and the external 9 remain searchable.
* The three month disagreements in the supplement are P361853 (written XII against XI), P362040 (Baba VIII against X) and P362259 (inserted XI against inserted XII). For the first and third the earlier CDLI publication records, P517996 and P517647, agree with the text. P362259's BDTNS day token `XI` remains unparsed.
* P132827 has one terminal following marker for the Amorite wall. The single-step reading SS05 is qualified. CDLI explicitly describes the SS06 assignment as a double following. P128474's two Drehem readings are SH38 X and SS05 XI. A search for SS05 X finds neither. P205896 similarly pairs AS05 XI with IS04 XII. The catalogued IS02 is a separate attribution.
* The four control formulas in audit sections 07 and 08b give 1,311 expected matches among 12,785 document-date formula objects. Of 1,277 with simple ePSD2 labels, 1,270 agree. Five of the seven discrepancies occur in three accounts with several year names, P110491 (lines 51 and 58), P142594 (6 and 16) and P318007 (97). P205140 has the accession-like formula on line 14 and an earlier Kar-zida reference. In P204239 line 14 names Amar-Suen. CDLI gives AS01, while BDTNS and ePSD2 give IS01. All 162 bare Urbilum control objects retain SH45 and AS02.

### When all origin labels disagree

At revision `2cf1180`, 7,325 sources had one common numerical year across all their adopted document-date formulas, each lexically established, and at least one numerical direct origin. In 41 sources (48 objects) **every** such origin excluded that year. The review compared the bound lines, ePSD2 and the catalogue histories. The [December 2026 CDLI references](SOURCES.md#cdli-2026-qualifications) include the textual year for 20 of the 41. In 16 of those 20 the field changed after 2022. The other four already included it among several years.

* [P204603](https://cdli.earth/artifacts/204603) has the choice of the priest of Nanna, SH43 (Molina 2023, p. 273 n. 8). CDLI 2022 has AS04. The 2026 reference is SH43. [P205328](https://cdli.earth/artifacts/205328) has the following of the Dara-abzu name. The reference changed from SS02 V 11 to SS03 V 11.
* In [P202704](https://cdli.earth/artifacts/202704) the short priestly Kar-zida formula has parallels under AS09 in [CDLB 2003/5 §§6–7](https://cdli.earth/articles/cdlb/2003-5). CDLI lists SH36. The opposite disagreement occurs in [P205158](https://cdli.earth/artifacts/205158). CDLI lists AS09 but the [Šulgi concordance, year 36](https://cdli-gh.github.io/year-names/HTML/T6K2.htm) cites this very tablet, BM 18746, for the entry into the temple.
* The review changed the treatment of P110080. The bound text and ePSD2 have Ga’eš (AS09) where [BDTNS 001078](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=001078) has a damaged reading of Eridu (SH28 or AS08). All three possibilities now cite their own evidence. The 41 cases refer to the original review population.

## Accounting and arithmetic

Every attachment is retained. Of 124,381 links, 267 have a null target. The remaining 124,114 connect 112,130 distinct entries to time objects. They comprise 109,574 document dates, 2,325 entry dates, 7,390 references, 2,669 service periods, 44 due dates, 2,097 durations and 15 held roles. The 1,299 interval boundaries with no direct posting link remain searchable. Explicit searches through attached starts, ends and relative bases recover 5,035, 4,724 and 1,663 distinct entries respectively. These sets overlap. They were checked against the complete link and reference lists.

P361899 distinguishes SH39 as a reference and AS01 as the closing date, ten regnal positions apart. P320461 has 159 calendar objects and one interval. The SS08 formula on line 222 accompanies months II, III, VII, VIII and IX. The first spelling is qualified. Line 106 gives days 1 and 9 in VII, a difference of eight ordinal positions. P114796's four months less one day stay in their native units.

Of 731 intervals, 646 have both references. Only 82 yield a supported difference. These comprise 47 differences of regnal positions, 20 day-label differences within a shared month, 14 written month-ordinal differences and one explicit relative-year difference. P374211 lines 21–23 put inserted XI before VI under the same year formula. The source order survives with a conflict flag and no inferred rollover or gap. The calculation reproduces all 24 historical transitive orders and 15 common-base offset deductions, including their directions, units, endpoints and premises.

## Bounded review

I checked the 39 single-quantity loans selected by audit 07 against [Notizia 2022, table 11, pp. 178–83](https://d-nb.info/1273769201/34#page=25). All 39 have the expected named month on an object linked as a document date. **35** return the printed AS01 and month together, including two with two matching objects each. **Three** (P122885, P355947 and P355957) have AS01 and the month on separate objects. The last, [P131127](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=035764), has Amar-Suen without the kingship formula. Its AS01 remains external. An origin attribution gives the published pair on all 39, including P361886 in the joint catalogue. This fixed sample tests retrieval at different levels. It cannot measure accuracy across the corpus.

The [identity check on P320170](SOURCES.md#identity-warnings) and comparison with P202272 show why equal numbered lines cannot safely deduplicate independent source IDs.

I checked the first three objects per group after sorting by SHA-256 of the UTF-8 string `source_id/date_id` at revision `145a39c`. The groups use calendar objects, the number of numerical year candidates and whole-reading certainty, or the specified month or day attribute. The table records the resulting review set so that later corrections do not silently change the sample.

| Group | Three inspected objects (date number after slash) |
| --- | --- |
| Single definite year | P115207/1, P115303/1, P202862/1 |
| Single qualified year | P104981/1, P128557/1, P374232/1 |
| Competing numerical years | P100166/22, P110635/1, P116433/1 |
| Formula without a numerical year | P111387/1, P114461/1, P133719/1 |
| Named insertion in every reading | P102000/1, P110089/1, P128458/9 |
| Unmatched month | P108466/40, P135847/1, P406415/1 |
| Recorded day | P105795/1, P107031/1, P205652/1 |

I compared the bound lines, interpretations and external codes. P202862's anonymous royal-agent formula was downgraded after checking Ozaki's note in CDLI. A comparison with the BDTNS edition and the grammatical ending supports possible XII in P406415. The review also confirmed that P115207's catalogue day 3 does not belong on its first object and that the incomplete P133719 formula does not establish an accession. Review was limited to the available editions.

## Integrity

The additive verifier reconciles every selected source, date and link against the defaults, rechecks the published files and compares the database with the release digest. Upstream `python3 girsu.py verify` fails on the pinned README (13,959 bytes, manifest 13,970). The remaining 591 manifest files match. The exact README and manifest hashes are recorded in [verify.py](verify.py). Neither file has been edited.
