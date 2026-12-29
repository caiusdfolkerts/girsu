# Historical Ur III editions and glossaries

[Walter Sommerfeld's Akkadische und sumerische Texte (AST)](https://dnms.org/ast.html), Centrum für Nah- und Mittelost-Studien, Philipps-Universität Marburg, publishes two historical Ur III editions with separate four-volume glossaries. These files supply PDF locators for the 30,256-record catalogue. Each observation retains its historical identifier and edition date. No text was matched by similarity. No headword index, transliteration body, publication scan or photograph is distributed.

| Historical source | AST version 1.0 | Main PDF | Glossaries in volume order |
|---|---|---|---|
| [Cuneiform Digital Library Initiative](https://cdli.earth/), `ur3_20110805_public.atf`, dates and provenance from `cdlicat_20110826.fp7` | 30 May 2014 | [Transliterationen](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen.pdf) | [1](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar1.pdf), [2](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar2.pdf), [3](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar3.pdf), [4](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar4.pdf) |
| Manuel Molina Martos, [Database of Neo-Sumerian Texts](https://bdtns.cesga.es/), CSIC, December 2014 | 8 April 2015 | [Transliterationen](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen-2.pdf) | [1](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar1-2.pdf), [2](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar2-2.pdf), [3](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar3-2.pdf), [4](https://mcdci.pages.uni-marburg.de/dnms-data/ast/glossar4-2.pdf) |

Consult the editors' notes on PDF page 2. The CDLI edition converts the ATF conventions for display. The BDTNS edition marks occasional corrections. All ten title pages state [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The changes here are extraction of catalogue facts, normalization of identifiers and bibliography, page indexing and cross-catalogue comparison. Credit Sommerfeld, the underlying catalogues and the individual contributors when using the data. The [BDTNS credits and conditions](bdtns.md), CDLI [terms](https://cdli.earth/terms-of-use) and third-party rights still apply. The linked publications retain their own terms.

## Rebuild

Save the ten PDFs under their publisher filenames in a local directory outside the repository. Use Python 3.11 or later with Poppler's `pdfinfo` and `pdftotext` commands. Extraction was tested with Poppler 26.04.0. Run the following from the repository root with `CACHE` set to the directory containing the PDFs.

```sh
python3 -m enrichment.acquire.relations_ast --cache "$CACHE"
python3 -m unittest enrichment.tests.test_relations_ast
```

By default this reads the packaged CDLI snapshots, `oracc.jsonl.gz` and `bdtns.jsonl.gz`. Options `--inputs`, `--oracc`, `--bdtns` and `--output` select alternative input and output paths. After updating the confirmed BDTNS cross-references, the following command rebuilds that side alone.

```sh
python3 -m enrichment.acquire.relations_ast --cache "$CACHE" --only bdtns
```

The [extractor](relations_ast_index.py) checks each PDF's SHA-256 digest and checksums local intermediate indexes so an interrupted run can resume. `--refresh` regenerates these indexes. Nothing follows the old URLs embedded in the PDFs. The uncompressed text is streamed, and the sources remain separate. The tests use the distributed evidence and synthetic parser cases without the PDFs.

## What a link means

- `relations_ast_cdli` uses each printed P number. The parser verifies that the PDF annotation has the same number on that page. It reconciles 58,801 edition headers with annotations before filtering. The historical edition directly covers 12,181 of the target P numbers. The extra candidate at P274435 preserves the heading ITT 5, 10065 under P331063. Other designation overlaps, removal notices, an envelope reference and a fragment reference are separate links. Every relation has `identity_merge=false`.
- `relations_ast_bdtns` reconciles all 62,682 edition headers with annotations before filtering. It uses printed P references, CDLI BDTNS identifiers, ePSD2 cross-references and explicitly confirmed BDTNS records. A printed P number with a matching direct link can be confirmed. Ambiguous identifiers, competing edition headings and reviewed conflicts stay candidates. A single modern compound record can refer to distinct historical entries. The entry and its resources retain the component qualification. A new confirmed link adds an alternative without replacing a conflicting one.
- An edition locator gives printed pages, physical PDF pages and the edition's identifier. Page fragments such as `#page=10` use the physical PDF page, counting the cover. The printed page is one lower. In glossaries, each `pdf_pages` array lists every distinct physical page containing an annotation to that exact record. The URL opens the first of these pages. Repeated links on a page count once. Unlinked occurrences are outside the index. One malformed annotation on CDLI glossary volume 4, PDF p. 5337 lacks an identifier and is omitted.
- `transliteration` means the edition contains numbered lines. `seal_transliteration` identifies only labels marked `s.` and `unnumbered_transliteration` identifies labels marked `x` or a combination of the two. These markers do not measure text completeness. `edition_record` has no recognized reading labels, sometimes because the entry explicitly reports damage or loss. `reconstruction` identifies a reconstruction marked in the historical edition, with Q numbers preserved when present. None of these categories changes the base ATF count.
- A `reported_reference` is a bibliographic locator in the heading or the marked citation list. The AST key and its page are in `reported_by` and `reported_at`. [The work index](relations_ast_works.py) uses a reviewed volume, bounded article pages or a specific article number. A combination such as ITT 3 plus ITT 5 retains both its `compound_designation` and separate work keys for each `component`. The four COS 3 sections follow the [publisher's list of texts](https://scholarlyeditions.brill.com/cso/list-of-texts/). Unidentified citations can retain their literal locators. A citation alone establishes neither consultation of the cited work nor the format of its contents.
- An otherwise missing key can also come from the same confirmed BDTNS record with an unambiguous work and matching full citation. The comparison disregards case, spaces, commas, leading zeros and page and item markers. It keeps the token order and number boundaries. It excludes qualified work keys and compound or uncertain matches. These assignments carry `modern_bdtns` and `modern_designation`. Conflicting work keys generate an issue.

The initial 26 December 2026 run reached 14,215 P numbers through BDTNS. The two editions together reached 14,515, including 54 without ATF in the base snapshot. The latter include three CDLI reconstructions associated with Q500165, five BDTNS entries with numbered lines, 19 with seal labels alone, 24 with unnumbered labels and three notices. The overlapping CDLI candidate is a notice. Coverage can change when additional confirmed BDTNS identifiers enter the evidence. The build prints counts by status and resource kind.

## Interpreting differences

The [review table](reported_works.tsv) marks eight specific readings with a
`coordinate_conflict`. In two ASJ 9 references and one *Landless and Hungry*
reference the pages fall outside the article. Three references give CRRAI
48 in place of 41. Two *Building Projects* numbers differ from the later
publication. The AST wording remains asserted as a historical report.
Its use to find a tablet by that printed coordinate is a candidate.
For example, `Building Projects T22` records the historical label at
[002054](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen-2.pdf#page=8363)
on P110971. The later study's `B006230 no. 22` finds P110405.
Uncertainty over a work key alone leaves literal historical labels
searchable, as on P206106 and P206111 in UNL 2 and P315493 in BM IV.

The CDLI heading comparison retains both designations when they differ after token and zero-padding normalization. Label variants can reflect a changed catalogue convention. Regnal year flags compare only single named years in the supported reigns and skip compound, unrecognized and qualified date expressions. A flagged year is evidence of a difference in the two fields. Neither date takes precedence.

The AST bibliography for P106788 (015722) has `Letters 081134`. CDLI 19883 gives `081:134` and BDTNS B000765 gives p. 81 no. 134. The citation uses that explicit locator. The AST form remains in the designation and `source_reference` with the grounds in `locator_basis`.

Some article locators need extra care. At P108785 the combined RA 57 reference spans two articles, so pp. 89 and 95 receive different work keys. The same applies to MCS 6 pp. 79 and 106 at P116038. At P116085 the combined JSS 1 and MCS reference prints `860` without a separator, where CDLI distinguishes volume 8 from page 60. The latter component remains a candidate. The ASJ comparisons at P108388, P110115, P134231 and P143194 preserve both page numbers in each case. For Legrain's RA 10 article, CDLI 234 gives pp. 41–68, while BDTNS B000082 gives pp. 41–62 and six plates. The index records the disagreement and makes no assumption about plate pagination.

The [parser](relations_ast_index.py) checks 24 specific continuations of a final citation against both the preceding line and the identifier. For example, the `165` following `AuOr 31` in [001523](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen-2.pdf#page=16075) belongs to that citation. Unmarked numbers elsewhere can be part of a reading.

The 75 `Messaggeri, Diss.` references use BDTNS abbreviation 2102 for P. Notizia's unpublished *Testi di messaggeri di Ur III*, separately from the later volume Nisaba 22. Similarly, the fourteen `Building Projects` citations keep their original numbers. Only when the same confirmed BDTNS record now has the expected citation of Steinkeller 2015 does a possible later reference appear. T22 and T26 differ from the later numbers 34 and 43 respectively. The proposed correspondence remains a candidate.

[Entry 000930](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen-2.pdf#page=7874) labels fragments B and F of HLC 1 no. 54. Its repeated note assigns *other* fragments of that publication to [the HLC 2 no. 72 join at 000948](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen-2.pdf#page=7981), without specifying their letters. P109932 and P109950 therefore share a fragment publication. They remain distinct objects.

The AST CDLI records for NG 2 no. 152 and 152 [bis] are distinct. The P number on the unqualified entry differs from the present catalogue. Similarly, the two AST BDTNS entries for RTC 307 and ITT 2 892 share the equation TCTI 1 00734 = 00892. See the [separate published collation references](relations.md) for both passages. Caution is also needed with proposed SAT 1 envelope numbers, historical cast references and destruction notices. The index records their source and uncertainty without turning them into direct observations of the objects.

The [historical CDLI edition of HSM 6425](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen.pdf#page=1493) and [the entry headed SH Labor 309](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen.pdf#page=20272) have 34 of 35 identical numbered rows. Both divide into 17 obverse and 18 reverse lines. Only reverse 2 differs. The parser compares these two specified entries after collapsing whitespace and normalizing Unicode to NFC. This comparison checks the historical reading shared under P102671 and P333949 and makes no decision about object identity. The [BDTNS entry 038821](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen-2.pdf#page=1474) labels HSM 6425 as P102671.

Both volumes have 12 numbered lines for HLC 143, pl. 18 (P110019) and 22 for HLC 381, pl. 143 (P110250). The [first volume](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen.pdf#page=7888) gives the latter with continuous numbering and three primed labels after a break. The [second volume](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen-2.pdf#page=8119) associates it with NSGU 200 and divides its reading into 19 obverse and three reverse lines. These seven specific line counts are rechecked directly in the PDFs on each build.
