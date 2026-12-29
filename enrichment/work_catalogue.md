# Bibliographic work catalogue

Each record describes a family of catalogue keys for the same work. To start
from a tablet, take the `work_key` of an entry in its [citations](citations.md).
To start from a publication, search its exact key, siglum, title, authority
identifier or author and year. A query can return several works. For instance,
`Lafont 1985` includes the Louvre volume DAS and a separate publication.

```python
from enrichment import Catalogue

with Catalogue(path) as catalogue:
    for hit in catalogue.find_work("Civil 2011"):
        record = catalogue.works.record(hit["key"])
        print(record["keys"], record.get("title"))
        print(catalogue.work(record["key"])["tablets"])
```

## Identity and scope

The [sortable index](reports/works.csv) lists every unit and its source keys.
`tablets` counts accepted item-level matches, including historical reports.
`with_locator` is the subset with a supplied reference. `context` counts
whole-collection and similar references. `review` counts contested work or
item assignments. A record can occur in more than one count. The `digital_links` column
lists digital repositories, scans and files at work level. `scoped_links`
specifies the volume, part, host or other qualification when needed.
Individual page links are available through the citations.

For unpublished material, a parsed `manuscript_date` records a date or span
explicitly associated with the manuscript in BDTNS. It never supplies a
publication year. The full citation retains other dates, including when
photographs were taken or received. A manuscript heading can be searched
by title even where a CDLI record provides only a short designation.

The `work_tablet` view and `Catalogue.work_tablets()` count the same
associations by default. Both omit the wider contexts. The JSONL export
uses the representative key and an optional `context_only` flag. The
source's publication URL and HTTP evidence remain in its observation
even if a direct check returned 404 and the active link was withheld.

- `key` is a deterministic lookup key. `keys` lists all source identifiers in
  the family. Among keys already used
  in the source catalogues, representatives prefer CDLI, BDTNS, eBL,
  then DOI, with ties broken lexically. Supplemental CDLI index matches
  leave the existing representative in place. This order has no bearing
  on scholarly priority.
- Only confirmed or asserted same-work links join keys. `links` includes the
  method, grounds and direction of each crosswalk, including disagreements.
  `part_of` and `has_part` keep volumes, chapters and individual items
  distinct. For instance, the Haverford collection has three separately
  identified parts. `catalogue.work(key, include_parts=True)` follows those
  links from the collection to its parts. A `reviews` link points from a
  review to the work reviewed. It does not carry tablet references across
  that link.
- `labels` and `identifiers` retain the originating keys, status and scope.
  An ISBN for a host volume or an ISSN for a journal can retrieve several
  contributions. Author-year labels use credited CDLI names, names and
  dates supplied together in an accepted BDTNS or Louvre citation, or a
  BDTNS lead credit matched to an independent work-level authority
  supplying that name and year. They never establish identity.
- For reviewed extents, `pages_basis` records the grounds and witnesses.
  The original spans remain in `sources`. The [Leiden scan](https://www.rmo.nl/wp-content/uploads/2026/06/NR_66_1986_31-76_-_Roemer_-_Keilinschrifttexte_im_Leidener_Staatlichen_Altertumsmuseum_II.reduced.pdf#page=37)
  of OMRO 66 includes plates on pp. 59–76 after the text on pp. 31–58.
  The envelope of P124380 appears on p. 64. Where the print numbers
  columns, `columns` reports their extent. For [OLZ 15/9](https://archive.org/download/orientalistische-literaturzeitung_1912-09_15_9/orientalistische-literaturzeitung_1912-09_15_9.pdf#page=4)
  the printed columns 392–393 coexist with [publisher](https://www.degruyterbrill.com/document/doi/10.1524/olzg.1912.15.16.196/html)
  pages 196–197. For Reid the [JANEH issue](https://www.degruyterbrill.com/document/doi/10.1515/janeh-2016-frontmatter2/pdf#page=3)
  dates volume 3/2 to 2016. Search labels retain 2017 as cited.
  The catalogue makes no automatic conversion of individual references.
- Gomi published two adjacent notes in [ASJ 6](https://cdli.earth/journals/13).
  P116762 cites p. 139 in the MVN 12 corrections, pp. 139–140.
  BDTNS B001019 credits that title with the adjacent note's pages.
  [Sallaberger's entry under OrSP 47/49](https://epub.ub.uni-muenchen.de/6382/1/6382.pdf#page=16)
  concerns the collations on pp. 140–141. It remains a `source_variant`
  with an explanation and cannot identify the MVN 12 work.
- `find_work` also returns searchable context. A bare series, journal
  volume or edited collection has scope `series`, `journal` or `host`.
  A reference such as `CUSAS 17` identifies the volume containing Civil's
  article. A plate number is a `locator`, a generic heading such as
  “Review” a `description`, and the title of the book being reviewed a
  `reviewed_work`. These matches cannot resolve to an article on their own.
  When only a contextual designation is available for display,
  `designation_scope` reports its scope.
- [CDLI 19761](https://cdli.earth/publications/19761) uses the first
  entry of Mercer's *Babylonian Contracts* as the article heading.
  The [printed inventory](https://archive.org/details/journal-of-the-society-of-oriental-research_april-july-1930_14_2-3)
  on p. 45 distinguishes grain (no. 54) from beverages (no. 57).
  CDLI assigns the former to P112391. Its link to P135253 specifies
  `47 57`, agreeing with [BDTNS 007046](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=007046).
  Search for `JSOR 14 p. 47 no. 57`. The verbatim heading
  `JSOR 14, 47 54` remains in `source_designation` with scope
  `locator` in the work source. Its use for P135253 is a candidate.
- For a numbered note such as `NABU 2011:50`, the year and article
  number together can identify the work. The label comes from a BDTNS
  citation naming a single note. The journal year alone remains context,
  and a compound reading such as B005654 “2000:010, 030” remains intact.
  In a BDTNS citation that explicitly uses the article number, the
  extracted locator identifies it as `article`.
- An ITT fascicle such as `ITT II/1` has scope `fascicle`. The combined
  work key alone does not establish a fascicle. Search for
  `ITT II/1 no. 854` or `ITT II/1 p. 32` to use the printed register.
  The HLC scan index is attached to the whole work. For a numbered part
  use `work HLC --at '3, pl. 143'` or `find 'HLC III pl. 143'`.
  A museum object page that lists several articles is an
  `object_bibliography` link. It cannot identify any one article by itself.
- `citation:` keys group exact bibliographic descriptions in sources without
  stable publication identifiers. ORACC and FactGrid occurrence IDs remain
  on the source citation. The registration of a tablet in a bibliography
  remains distinct from the article that register describes.

For example, B005858 credits P. Notizia for a contribution to a volume
edited by M. G. Biga and M. Liverani. The [institutional record](https://cris.unibo.it/handle/11585/796241)
and CDLI give pp. 269–291. The source citation in BDTNS has pp. 237–260,
and K10plus gives pp. 269–292. A reader can see these reported ranges
together. The individual tablet references (such as p. 278 for P204462)
retain their own coordinates.

The [CDLI comparison table](acquire/cdli_bibliography.tsv) records checked
pairs against the publication index. The additional index descriptions
can improve an author's name, imprint or work identifier without adding
an independent CDLI observation for any tablet. Review the
[work issues](reports/work_issues.jsonl.gz) alongside the descriptions.
For example, B007252 retains different attributions in CDLI and BDTNS.
The [Tübingen record](https://ub01.uni-tuebingen.de/xmlui/handle/10900/72587?show=full)
and the library record support Ulrich Lehmann.

## CDLN 2015:10

Richard Firth wrote two different notes in 2015. The heading and Table 1
of [CDLN 2015:10](https://cdli.earth/articles/cdln/2015-10) identify the
study of forged copies. [CDLI publication 1653404](https://cdli.earth/publications/1653404)
gives the corresponding issue and BibTeX key `Firth2015CDLN10`, but its
title belongs to [CDLN 2015:14](https://cdli.earth/articles/cdln/2015-14),
Firth's discussion of cooking supplies.

The nine Table 1 groups agree with the CDLI links on P121373, P121375,
P127598, P127601, P127604, P374120, P374121, P374133 and P374322.
The [concordance](acquire/work_links.py) checks this agreement for
`cdln:2015:10` and `cdli:1653404`. The two keys lead to one work with
the title supplied by the article. Its CDLI evidence keeps the catalogue
wording in `source_title` and records a `cdln_title_disagreement`.
Searching for the cooking note does not retrieve the nine groups.

Article URLs can also identify the issuing work. For example, the
[numbered page for CDLN 2010:4](https://cdli.earth/articles/cdln/2010-4)
and [Englund's article link](https://cdli.earth/articles/cdln/423) give the
same heading. The references to earlier editions in that article keep
their own work keys. Compare [CDLB 2002:3](https://cdli.earth/articles/cdlb/2002-3),
where the year, issue and CDLI article identifier agree.

In a query such as `NABU 2011:50 p. 52`, the first number after the
year identifies the note. The slash form `NABU 2011/50 p. 52` selects
the same page of the same note.

## Publication addresses

`works` recognizes complete K10plus, BnF and OpenAlex record addresses.
The result keeps the registry's scope. A host volume can supply a way
into several chapters. A serial, issue or host identifier alone cannot
select one as the unique work. For a De Gruyter Brill article page, a
JSTOR stable DOI or an inlibra volume, the reader first checks the
supplied page. It can also follow the DOI in the address when that DOI
is already indexed. Extra page fragments do not identify the whole work.

For the *Journal of the Royal Asiatic Society*, the traditional designation
uses the year. Both `JRAS 1905` and `JRAS 37` locate the journal references.
[Cambridge's article record](https://doi.org/10.1017/S0035869X00033797)
gives volume 37, issue 4, pp. 815–829. BDTNS B000036 cites 143 (1905).
The display follows Cambridge for the volume and the [printed contents](https://doi.org/10.1017/S0035869X00033694)
for the title *Some Case-Tablets from Tel-Loh*. The article metadata
reads “Case-Tables”. Both readings remain available. The contents DOI
has issue scope. The same volume comparison applies to [1911](https://doi.org/10.1017/S0035869X00042349),
[1932](https://doi.org/10.1017/S0035869X00112067) and
[1939](https://doi.org/10.1017/S0035869X00078928).

## Reading the metadata

The display fields use the first available accepted work-level value from
CDLI, BDTNS, AfO, digitised literature, library and publication authorities,
then tablet citations. The fields can come from several records. Compare
`sources` for conflicting dates, attributions, editions and pagination.
Source entries give their catalogue key and dataset, with a reference to
the nested authority or the evidence IDs for descriptions recovered from
tablet citations. Generic name lists can include editors and translators.

When a work lacks structured credits, the opening byline of a BDTNS or
Louvre citation can supply them. The source retains its exact citation.
Its `parsed` fields are asserted readings of that citation. When two named work-level registries agree on the full name,
surname and initials of an abbreviated author, the display can expand the
byline. Conflicting full forms prevent expansion. The abbreviated credit
stays accessible in the citation. An editorial credit in the byline or a work-level responsibility
statement can identify `editors`. Separate component authors and named
collaborators can appear as `contributors`. A review credits the reviewer.
Names in the title being reviewed and the names of host-volume editors
do not establish authorship. Where the catalogues disagree on a name, as
with Bauer's initial in B006702, consult the source descriptions.

The same citations can supply missing quoted titles. Dates come from an
explicit issue date or imprint following the title, never from a year
inside it. A manuscript date cannot supply a missing publication year.
The display normally uses the structured year. A reviewed imprint can
take precedence over a repository's later deposit year. Both years remain
in the sources. The library projection separates the place of publication
from the publisher. A thesis can give the degree and awarding institution
without identifying a commercial publisher.

For known numbered series, eBL's siglum and number also supply a combined
label such as `CBT 3`. Monograph sigla such as `TUT` stand alone. For a
review or a checked transcription error, a title quoted in BDTNS can supply
the heading. For example, the indexed title beginning “277Tablet Fragments”
in B007711 is kept as a `source_variant`, and the BDTNS quotation beginning
“Tablet Fragments” supplies the searchable work title. The original catalogue
and authority descriptions remain in `sources`.

`publication_status` marks manuscripts explicitly identified as unpublished.
The 2018 TCTI III manuscript can be cited even though CDLI gives the projected
publication date as TBD. Unknown dates and titles remain absent from the
display fields. An article about previously unpublished tablets can itself
be a published article.

For abbreviated references, the concordance checks reviewed volumes,
same-tablet full locators or numbered articles, and page spans in the
specified volume. Independent references in a compound citation retain
their parent position and original offsets. A candidate assignment or a
reference with no safe work key remains visible on the tablet.
