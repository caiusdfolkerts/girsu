# Alternate ORACC keys

The [ePSD2 JSON archives](https://oracc.museum.upenn.edu/json/) contain editions under historical P-numbers that differ from current Girsu keys. This source adds 355 annotated editions for 353 Girsu records. Its 366 rows include six further catalogue associations and seven unresolved comparisons with no assigned edition. The four cases of multiple or uncertain edition references remain candidates. An edition concordance establishes no equivalence between the two P-numbers. Each key includes the ORACC project path and each record sets `identity_merge` to false.

The source uses the [same pinned archives](oracc.md) as the direct ORACC links. The administrative edition catalogue is dated 2022-12-07 and the combined catalogue 2023-01-19. CDLI supplied the source texts and ePSD staff the lemmatization. ORACC releases the JSON under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The links identify the archived entries, whose availability on the live service may change. Each edition lists its ZIP member and SHA-256 digest.

## Princeton

The 350 Princeton records have 352 alternate edition links. All 347 confirmed records have the same inventory and numbered item in the CDLI catalogue, [Földi and Molina 2023 §4](https://cdli.earth/articles/cdlb/2023-3), and both ORACC catalogues. An article entry marked A+B covers the combined item. P200512 already has a direct ORACC entry and also has an alternate edition of Nisaba 33, 813.

Three Princeton records have no registered Girsu ATF. The following comparisons use Chiera’s original register.

| Girsu ID | Edition key under epsd2/admin/ur3 | Comparison |
|---|---|---|
| P361796 | [P517953](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P517953) | Confirmed. The 33 lines occupy four columns, consistent with [Ex198, p. 6](https://archive.org/details/cataloguebabylo00chiegoog/page/n16/mode/1up). |
| P361847 | [P517990](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P517990) | Candidate. The parties and year formula agree with [Ex252, p. 12](https://archive.org/details/cataloguebabylo00chiegoog/page/n22/mode/1up). The commodity and line counts differ. The article points to P361857. |
| P361861 | [P518004](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P518004) and [P518005](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P518005) | Candidates. Both give eleven minas. The second agrees with the date of [Ex266, p. 14](https://archive.org/details/cataloguebabylo00chiegoog/page/n24/mode/1up). The article’s link is malformed, and the two files are labelled 829 and 829 & 830. The relation between specific files and components remains open. |

P362379 has a registered ATF and conflicting metadata. [P517759](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P517759) has nine lines, split six and three over the two faces, consistent with Ex929. [P517760](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P517760) has 19 lines, matching the count for the livestock account on Ex930. The latter shares 43 of 50 comparable word tokens with the Girsu text. Keep both candidates in the [inventory review](american.md).

## Other collections

* The duplicate records for Bod S 564 and Ifergan 875304 have corroborating catalogue references. [BDTNS 001572](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=001572) lists the two Bodleian P-numbers. The Ifergan catalogue date and [BDTNS 172943](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=172943) agree.
* The [Pushkin Museum](https://cuneiform.pushkinmuseum.art/data/cuneiforms/i2b_215/index.php?lang=ru) cites BDTNS 001530 for inventory 215, matching CTPSM 1 no. 6 under P142585. The CDLI record for P499281 cites 194992. The date attributions also differ, so this association remains a candidate.
* Four Rosen records carry explicit duplicate-entry notices. YRBC numbers are publication references. The evidence retains the different numbering in BDTNS, Nisaba 34. Two historical numbers for lettered British Museum components are separately marked as candidates.
* Seven apparent matches fail review or remain unresolved. For example, the catalogue metadata of P480068 duplicates AA.TC.66. Its edition opens with 144 cattle, consistent with [Niederreiter 2014 p. 80 no. 4](https://www.academia.edu/8112953/), on a different object from no. 1. No alternative resource, object or identifier is assigned in these seven cases.

## Text and line checks

`resources` counts typed CDL lines, word forms and citation forms across the archived editions. These total 5,131 lines, 15,363 words and 10,494 citation forms. The 976 groups in `details.concordances[].line_groups` preserve first and last labels and source references for the actual surfaces or columns. Six groups have no marked face. Each source line belongs to one group. Numbering and damage markers can interrupt a range.

The separate `text_check` uses the normalization in `edition_audit.py` against the hash-checked registered originals. It omits noncomparable tokens and reports overlap, allowing repetitions. Word counts there can differ from raw CDL counts. This check is diagnostic. No linkage is inferred solely from textual similarity.

## Rebuild

Run from the repository root with Python 3.11+, the original Girsu partitions and the published evidence files `american_nisaba`, `bdtns`, `bdtns_index` and `museums_pushkin`. The two administrative and one catalogue ZIPs belong under the private ORACC cache. The default run is offline. Add `--download` for any missing pinned archives or `--ur3` for an existing Ur III ZIP elsewhere.

```sh
python3 -m enrichment.acquire.american_oracc --cache "$CACHE/oracc"
python3 -m unittest discover -s enrichment/tests -p 'test_american_oracc.py'
```
