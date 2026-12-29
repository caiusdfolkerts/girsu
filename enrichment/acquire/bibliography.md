# Bibliographic identifiers for BDTNS works

The join key is a BDTNS bibliography number, for example `bdtns:B001093`.
The original citation and its BDTNS link stay intact. One evidence row can
describe several editions, a repository copy and the journal or book that
contains the work. Neither a publication match nor a working link verifies
an individual tablet, a reading, or the contents of the cited pages.

The 28 December 2026 review covers 906 BDTNS works. Of the 880 with
external records, 859 have work-level matches, 15 have only serial
records, five have only containing volumes and one has a component
record. Of the other 26, 25 are explicitly unpublished. The reference
to Pomponio in *Aura Antica* 1 (2007), pp. 22–23, B006708, remains
without an independent bibliographic authority. The tablet-level
references in [BDTNS 067196](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=067196)
and [ePSD2](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P375143)
both point to p. 23 for P375143 (BM 95027). Searching the B number
recovers this tablet. A similar title from another serial cannot
establish a second bibliographic identification.

For B006906 the [Arabic bibliography on p. 530](https://eduj.uowasit.edu.iq/index.php/eduj/en/article/download/1237/992/2082#page=18)
gives the author, thesis title, institution and year. BDTNS supplies
the assignment of no. 05 to P521757. The thesis itself was not inspected.
For B007493, [Reid, CDLB 2024:4, §2.3](https://cdli.earth/articles/cdlb/2024-4.pdf#page=4)
specifies both Ashmolean AN 2010-50 and P550474. The published provenance
has a question mark and the English translation is partial.

The [link observations](../inputs/bibliography_links.json) record 225 checks
or decisions to defer access. A redirect or a response to a HEAD request
cannot establish the content of a page. CDLI checks use the separate
rate-limited CDLI client. See also [tablet-level reference checks](afo.md).

## Reading the evidence

| Scope | What the identifier or link describes |
|---|---|
| `work` | The cited article, chapter, volume, review, thesis or entire work |
| `host` | A book containing a chapter, an issue containing a note or an enclosing contribution |
| `set` | A larger multi-volume work containing the cited volume |
| `part` | One component of a work cited as a whole |
| `journal` | A serial title alone |

The first confirmed scope in that order supplies the row's `scope` and
`url`. A journal-only match leaves the individual article unresolved.
Each `identifiers` entry carries its own scope, status and `via` references
to `details.records`. A confirmed identifier locates a reviewed source
record. An asserted identifier or link is reported by such a record. ISBN
and ISSN assertions pass checksum tests. Source qualifiers distinguish
volume and set ISBNs. The top-level `doi` is present only for a single
confirmed work DOI. A missing row means that no external record has been
accepted. The BDTNS work remains in `evidence/bdtns_works.jsonl.gz`.

A work can be identified in a bibliography even when no copy of the
publication was available. For example B005704 uses the citation in
Angela Greco's [note 57](https://cdli.earth/articles/cdlj/2021-2#f57).
The cited article remains uninspected. Some links open the full source
list, with the individual entry identified in the record. A text fragment
in a URL highlights the entry in browsers that support this feature.

Some citations require several records. B005654 covers Grawehr's
two NABU notes. The [publisher's index](https://sepoa.fr/wp/wp-content/uploads/2023/05/NABU-2022-4.pdf#page=60)
identifies 2000/30 as the second version of 2000/10. Each note retains
its own locator and issue PDF. In B001142, the repository DOI identifies
Sallaberger's review of Ozaki. The printed DOI covers the reviews section
of ZA 96/2. Neither identifies the book under review.
For B006030, [Çığ, note 20](https://belleten.gov.tr/eng/full-text/1700/tur)
cites the Turkish and English page ranges together. A separate citation
to the English pages has scope `part`.

`inputs/bibliography_doi.json` holds exceptions checked with the
[DOI Handle API](https://doi.org/api/handles/). Each entry records the
query URL, date, HTTP status, response code and SHA-256. A DOI that
resolves to an independently matched repository handle can be confirmed.
Aliases point to their confirmed identifier, and unresolved handles keep
the source assertion and the dated HTTP result in `handle_check`.

Read `issues` and each source's `basis` for conflicting attributions, dates,
page ranges and withheld identifiers. For example B005858 preserves the
BDTNS range 237–260, the K10plus range 269–292 and the printed range
269–291. For B001214, BDTNS and CDLI disagree on authorship. The RICAS
title and locator can be used, but its misaligned Name column is excluded.
For B007485 the disputed BnF and LMU catalogue numbers remain in a warning.
The imprint confirms the K10plus ISBN for volume 2. Its title page credits
Laurent Colonna d’Istria as author and Walther Sallaberger as translator.
For B000857 the publisher PDF duplicates p. 219 and stops on p. 223.
The stated range of the original article is pp. 215–228.

The [JSTOR contents](https://www.jstor.org/stable/i40218869) for *Rivista
degli studi orientali* 89 date B006627 to 2016. The [Sapienza record](https://iris.uniroma1.it/handle/11573/954244)
uses 2017, as does BDTNS. Both give pp. 59–73. For B006702 the
[OLZ issue contents](https://www.aecid.es/documents/20120/7a367a5c-d5d1-be21-4c3a-1263f3fa88ee#page=1)
credit J. Bauer for the review of Sigrist and Ozaki. BDTNS names T. Bauer.
For B007190 K10plus gives pp. 45–52 and BDTNS pp. 45–51. For B007711 the
[chapter citation](https://www.degruyterbrill.com/document/doi/10.1515/9781501520358-015/html)
and Crossref give pp. 275–312. The [volume contents](https://www.degruyterbrill.com/document/doi/10.1515/9781501520358-toc/pdf#page=2)
give the opening page as 277, as in BDTNS.

The [Journal of Ancient Civilizations contents](https://ihac.nenu.edu.cn/ENGLISH/JAC/Content_Lists.htm)
and the author's copy identify Liu’s review B006475 in volume 28 (2013),
pp. 136–139. The tablet-level citation to volume 26 remains provisional.
For B006172 the catalogues identify Altavilla as the appendix author of
Nisaba 18. Their records describe the containing book.

`inputs/bibliography_links.json` reports the first HTTP response for each
distinct secondary link, including skipped and failed checks. Each check
uses HTTPS, drops fragments and records the checked URL when it differs.
Redirect destinations are limited to the host. Where a shared PDF inspection
already verified a link, its GET response and file digest are reused. Some
K10plus links to Heidelberg's `volltexte` paths returned 404. The corresponding
DataCite records supply alternative repository links under `id/eprint`.
A 200 response may be a landing page or login screen. Consult the provider
for access and reuse.

## Rebuild and update

From the repository root, the Python standard library suffices to rebuild
from `inputs/bibliography.jsonl.gz`, the imprint and link projections, the
DOI checks and the BDTNS works.

```sh
python3 -m enrichment.acquire.bibliography --output enrichment/evidence/bibliography.jsonl.gz
python3 -m unittest enrichment.tests.test_bibliography enrichment.tests.test_robots
```

The imprint projection matches 531 K10plus and 93 BnF records by exact
catalogue identifier and by agreement with the previously exported imprint.
It separates the place, publisher and date using the source MARC subfields.
A library record for a series or host retains that scope. To extend this
input after matching new bibliographic records, run

```sh
python3 -m enrichment.acquire.imprints --cache ../cache/imprints --fetch
python3 -m enrichment.acquire.bibliography --output enrichment/evidence/bibliography.jsonl.gz
```

Omit `--fetch` to use only cached responses. Use `--output` with a fresh
filename to regenerate every imprint from the cache. The [page
classification](work_pages.tsv) distinguishes direct access to a work or
part, a containing volume and a record about it. Historical links that
returned HTTP 404 remain in the evidence with their check dates.

The portable input preserves selected factual fields, the source URL and
retrieval date. Direct lookups also require a SHA-256 digest of the response
and a provider URL consistent with the lookup. The offline check verifies the
digest format. Checking it against the original bytes requires those bytes.
`bibliography_review.py` binds each match to its B number, unaltered citation,
scope and normalized source records. Any change to those facts requires a
fresh review.

1. After refreshing `bdtns_works.jsonl.gz`, run
   `python3 -m enrichment.acquire.bibliography --unmatched keys.txt`.
   The file lists B numbers with no accepted external record. It includes
   unpublished material. Review this list before querying external catalogues.
   To revisit partial matches, also check evidence rows outside `work` scope.
   Preview queries with
   `python3 -m enrichment.acquire.bibliography_collect --cache ../cache/bibliography --keys keys.txt --source k10plus`.
   Use `--hosts` for containing volumes. Candidate gathering and network
   checks require `requests`. Check the provider's rules and active queues
   before adding `--fetch --limit 5`.
2. Compare the work, contributors, year, volume, series, pages and edition.
   Review articles and their subjects separately. Query the selected IDs
   with `fetch_direct(cache, registry, ids)`. Preserve a source URL, date,
   `credit` and `inspection` method for manually read publication pages.
   Add the scoped references and a concise basis to `REVIEW`. Compute
   `fingerprint(key, citation, scope, rows)` on the normalized, directly
   retrieved records in identifier order after checking those facts.
3. To restore or extend the input, use
   `python3 -m enrichment.acquire.bibliography --cache ../cache/bibliography --cdli-cache ../cache/cdli --fetch all --export`.
   Restrict `--fetch` to one registry when appropriate. Cached responses
   are reused. CDLI article headers come from the separate CDLI client,
   and manually inspected publication pages carry over from the portable
   input. Run the offline rebuild again.
4. For new secondary URLs run
   `python3 -m enrichment.acquire.bibliography_links --cache ../cache/bibliography/linkchecks.json --fetch --output enrichment/inputs/bibliography_links.json`.
   The checker evaluates the full URL against robots rules including
   wildcards, skips separately queued hosts and respects rate limits.
   New probes also skip explicit exclusions for AI assistants and crawlers.
   The checker neither follows redirects nor reads publication bodies.

## Sources and attribution

The publication citations come from [BDTNS](https://bdtns.cesga.es/).
Selected bibliographic entries also use the [Musée du Louvre, Collections](https://collections.louvre.fr/),
Département des Antiquités orientales. These observations identify the
museum record and its revision date. The [Louvre terms](https://collections.louvre.fr/en/page/cgu)
apply. No museum images are included in this bibliography.
For the first two volumes of Adam Falkenstein’s *Die neusumerischen
Gerichtsurkunden*, the Bayerische Akademie der Wissenschaften marks
[volume I](https://publikationen.badw.de/de/009605840) and
[volume II](https://publikationen.badw.de/de/009605841)
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The [National Diet Library](https://ndlsearch.ndl.go.jp/books/R100000002-I000002940163)
and [CiNii Books](https://ci.nii.ac.jp/ncid/BA78236643) identify the
editors and anniversary volume cited in B000779. The journal index for
`Sumer` 23 and 24 is credited to [Salam Taha, Iraq in History](https://iraqinhistory.com/%D9%85%D8%AC%D9%84%D8%A9-%D8%B3%D9%88%D9%85%D8%B1/1954-2007).

Library records use [K10plus](https://opac.k10plus.de/DB=2.299/) via SRU
and the [Bibliothèque nationale de France](https://catalogue.bnf.fr/)
via SRU. BnF data are credited to the BnF under the
[Licence Ouverte](https://www.bnf.fr/fr/conditions-de-reutilisations-des-donnees-de-la-bnf)
with the date in `fetched`. DOI records use [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-metadata-license-information/),
[DataCite](https://support.datacite.org/docs/harvesting-datacite-doi-metadata)
and [mEDRA](https://data.medra.org/). Additional records use
[OpenAlex](https://openalex.org/transparency), the [SEPOA NABU index](https://sepoa.fr/nabu/nabu-index/),
[CDLI](https://cdli.earth/articles/) journal citation tags and the University
of Tokyo [RICAS article index](https://ricas.ioc.u-tokyo.ac.jp/eng/asj/collect/category/w_asia1_1.html).
For RICAS, `ricas_locator` combines the table name with the original row
number. The `index_locator` values point to entries in four bibliographies.

* `pratt1918` gives the printed page, author, year and opening page of
  the cited work in Ida A. Pratt, [Assyria and Babylonia](https://archive.org/details/assyriababylonia00newy)
  (New York Public Library, 1918). For Thureau-Dangin's series of notes the
  year is the start of the series. The entry records the cited volume and
  its particular page range. Spelling and punctuation from the public OCR
  are normalized. The scan leaf comes from the Internet Archive page index.
* `agv2015` gives the printed page and author-year in Agnès Garcia-Ventura,
  [Ur III Studies. Bibliography 1997–2014](https://journal.fi/store/article/viewFile/48556/16181),
  *Studia Orientalia Electronica* 3 (2015), pp. 22–47, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
  Selected citation fields from the [author copy](https://www.academia.edu/14459053/Ur_III_studies_bibliography_1997_2014)
  are separated and normalized here.
* `stepien2006` gives the PDF page, author-year and first page of the cited
  work in the [bibliography](https://www.wuw.pl/data/include/cms/bibliografia/ensi.pdf)
  of Marek Stępień, *Ensi w czasach III dynastii z Ur* (Warsaw University
  Press, 2006). Any prospective DOI needs its own direct check.
* `pomponio2023` identifies the printed page, author-year and opening page
  of a cited work in Francesco Pomponio (ed.), *Il regno della Terza
  Dinastia di Ur* (Sapienza Università di Roma, 2023). The
  [Sapienza offprint](https://iris.uniroma1.it/retrieve/69fe04f8-698e-488b-b2c4-17cd1601c45b/Verderame_Storia-degli-studi_2023.pdf)
  includes the bibliography. The publication carries a
  [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/)
  licence. Only bibliographic facts are used here.

The [ORACC collection of ARRIM](https://oracc.museum.upenn.edu/arrim/)
provides the journal contents and PDFs for volumes 4 and 7 under
[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
Only bibliographic facts and file digests are recorded.

The `author_locator` values use the section and numbered entry in
[Hartmut Waetzoldt's bibliography](https://www.ori.uni-heidelberg.de/assyriologie/mitarbeiter/waetzoldt.html)
at Heidelberg University. Section I lists monographs, II lists articles and
IV lists reviews.
The `library_locator` values combine the shelf mark and year from the
[ELTE departmental catalogue](https://hebraisztika.hu/site/searchresult?callnumber=29.).
Each `reference_locator` gives a citing DOI and a unique key in that
publication's Crossref reference list. The DOI identifies the citing
publication only. For example the unrelated DOI deposited alongside the
reference to B000342 was excluded after consulting its own registry record.
All these locators are local to this index.

Selected publication records include author bibliographies from Heidelberg,
Bern and Veysel Donbaz, the University of Vienna’s contents for *Archiv für
Orientforschung* 53, and the [e-Marefa record BIM-840722](https://search.emarefa.net/en/detail/BIM-840722-%D9%86%D8%B5%D9%88%D8%B5-%D9%82%D8%B1%D8%A7%D8%A8%D9%8A%D9%86-%D9%88-%D8%AA%D9%82%D8%AF%D9%85%D8%A7%D8%AA-%D9%85%D9%86-%D8%B3%D9%84%D8%A7%D9%84%D8%A9-%D8%A3%D9%88%D8%B1-%D8%A7%D9%84%D8%AB%D8%A7%D9%84%D8%AB%D8%A9-%D9%81%D9%8A-%D8%A7%D9%84%D9%85%D8%AA%D8%AD%D9%81-%D8%A7%D9%84%D8%B9%D8%B1%D8%A7%D9%82%D9%8A)
for the Arabic article B006912. Bracketed review titles identify the
reviewed work or works. The reviewer is recorded as the contributor.

Other publisher and institutional observations name the source in each
record. The extract omits abstracts, publication texts and images. Rights
to linked works remain with their respective holders.
