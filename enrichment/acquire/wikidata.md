# Wikidata concordance and Commons views

On 26 December 2026 the [QLever Wikidata index](https://qlever.dev/wikidata)
returned 1,423 distinct item and [CDLI ID](https://www.wikidata.org/wiki/Property:P2474)
pairs. Its reported total matched the result length, with no warning. The
intersection with the 30,256 corpus IDs contains **18 pairs**, all reciprocal
in CDLI and the corresponding [Wikidata EntityData](https://www.wikidata.org/wiki/Wikidata:Data_access)
records. The Met supplied a nineteenth confirmed link. Two records without
ATF, P235950 and P235969, each gain six individually credited renderings.

## Rebuild

From the repository root, after building the CDLI inputs, `american_met`
and `museums_commons` evidence, run with Python 3, `lxml` and `requests`.

```sh
python3 -m enrichment.acquire.wikidata --cache /path/to/cache --download
python3 -m unittest enrichment.tests.test_wikidata
```

Omit `--download` for offline replay. To reuse an earlier EntityData download
supply `--startup-cache /path/to/earlier-cache` with `wiki*.gz` response bytes
and matching `.txt` files holding the exact URL and HTTP Date on separate
lines. Use an empty cache to refresh. The reader stops on unexpected responses
and resumes at missing entries. Check the current access rules before refreshing
and respect any Retry-After interval. Requests are serial with at least three
seconds between responses and the next request. The only network inputs are
one QLever result, Wikidata JSON and Commons description and category HTML.

The [QLever endpoint](https://qlever.dev/api/wikidata) received this query.

```sparql
SELECT DISTINCT ?item ?cdli WHERE {
  ?item <http://www.wikidata.org/prop/direct/P2474> ?cdli .
} ORDER BY ?item ?cdli
```

The SHA-256 of sorted UTF-8 `QID<TAB>value<LF>` lines, including malformed
values, was `3680e22a799c7b2012b23203b8eda9aaed2d2c560c27cf57a659986e871c2685`.
Five values each occurred on two items and one lacked the P prefix. None of
these values matched a corpus ID. The direct-property index covers best-ranked
values. EntityData checks ignore deprecated and unknown values. Each row gives
the retrieval date, EntityData SHA-256, revision and P2474 statement IDs where
present. Add `?revision=<revision>` to the EntityData URL for the cited version.
Online responses can change, including HTML generated for an unchanged file.

## Matching and limits

- Four Louvre objects match P217 in the specified department after removing AO
  numeric padding. All four P9394 values agree with the corresponding Louvre
  ARKs. The source digits, including leading zeroes, are preserved. P1212 is
  the historical Atlas ID.
- Fourteen Hilprecht links have an exact HS number in the English label and
  P361 membership in the collection. These items lack P217. The label is
  checked only after an identifier match. P356 points to a HEIDICON record
  and P8168 to a FactGrid item. The 14 DOI titles agree with the HS labels.
  The older HAO numbers for P235950 and P235969 remain disputed in the
  separate HeiCuBeDa evidence. The Wikidata result confirms the current
  catalogue links only. HS 1068a and 1068b receive no inferred Wikidata ID.
- [P108696 at the Met](https://www.metmuseum.org/art/collection/search/323827)
  links to [Q116282439](https://www.wikidata.org/wiki/Q116282439).
  P3634 points back to the same Met object, and P195 and P217 agree with CDLI
  collection 506 and MMA 41.160.236. The Wikidata item lacks P2474.
- P189 records discovery. P1071 records creation and stays separate. Eight
  items give Nippur as the place of creation. Seven have current Girsu
  provenience in CDLI. For P134572 CDLI now gives Nippur. None of these
  comparisons changes the corpus boundary or settles where a tablet was made.
- The 19 records contain no explicit BDTNS identifier to compare. CDLI BDTNS
  links are not attributed to Wikidata. Supplementary collection searches
  found no further secure pairs. QLever rate-limited optional label, Met-ID
  and BDTNS formatter queries. No inference depends on them. Silence here
  does not exclude other Wikidata items or Commons images.

## Media and attribution

The 89 P18 file pages yielded 84 Hilprecht renderings and five photo links.
Three of the latter already occur in `museums_commons` for P127965, P226934
and P315434. Their P18 links and licences remain in
`details.images_in_commons_evidence`. Four P373 categories yielded one more
file, the white variant of Rama's IMG 0582 for P128487. The black and white
variants share a capture time and should count as one photographic view.
The 87 emitted resource URLs are distinct from the separate Commons evidence.

The HS inventory must agree in the English caption and embedded PNG metadata.
View names follow the caption. Front and back retain those labels. P854 gives
an additional source locator for each rendering. Each media link is an
assertion about the file. The acquisition retrieved no media and made no visual
identification. `file_page_sha256` hashes the HTML. `reported_file_sha1` is
Commons P4092 with the SHA-1 method qualifier, when supplied.

[Wikidata structured data](https://www.wikidata.org/wiki/Wikidata:Copyright)
and [Commons structured file data](https://commons.wikimedia.org/wiki/Commons:Structured_data)
are released under CC0. Individual files have their own
[licences and credit requirements](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia).
For all 84 HS renderings the file template shows CC BY 4.0 and structured
P275 also lists CC BY-SA 4.0. Both statements are retained. Check the linked
file page and source terms before reusing a rendering. No licence choice is
made here.
