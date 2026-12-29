# FactGrid Cuneiform Project

Cite the [FactGrid Cuneiform Project](https://database.factgrid.de/wiki/FactGrid:Cuneiform_Project), individual item URL, revision and access date (26 December 2026 UTC). [FactGrid's terms](https://database.factgrid.de/wiki/FactGrid:Terms_of_Service) release its data under CC0. Linked resources retain their own terms. This export contains metadata and pointers only. P131 credits include [the project](https://database.factgrid.de/wiki/Item:Q389597), [CDLI](https://database.factgrid.de/wiki/Item:Q393513), [TokenWorks](https://database.factgrid.de/wiki/Item:Q1894741) and the [Heidelberg Cuneiform Benchmark Dataset](https://database.factgrid.de/wiki/Item:Q893818). Much of this material derives from CDLI.

## Rebuild

From the repository root with Python 3 and requests, use the bundled CDLI base and delta. The cache holds serial [SPARQL](https://database.factgrid.de/sparql) and [Wikibase](https://database.factgrid.de/w/api.php) responses and request specifications. Reuse it to resume, omit `--fetch` for offline replay and use a new directory for a fresh snapshot. Live results can change.

```sh
python3 -m enrichment.acquire.factgrid --cache "$CACHE/factgrid" --fetch --accessed "$FACTGRID_DATE"
python3 -m unittest enrichment.tests.test_factgrid
```

Set `FACTGRID_DATE` to the acquisition date in UTC (`2026-12-26` for this cache). Omit `--accessed` for undated or mixed caches. The source register cites the item and links its archived revision separately from the modification and access dates.

The importer verifies result counts for both direct identifier predicates before intersecting them with the 30,256 inputs. It requests direct values, English labels and aliases, holding qualifiers, Wikidata sitelinks and revisions in batches. It reads full statements for quantities, media, catalogue links and duplicated statements. For those items `reference_properties` groups properties by the cited P146 URL. The direct claims collapse repeated values, with counts preserved in `duplicate_statements`.

| Source CSV in response order | Pairs | SHA-256 before compression |
| --- | ---: | --- |
| [P692 CDLI ID](https://database.factgrid.de/wiki/Property:P692) | 172,511 | `7e183658d0fc3a0b177703364a3c454cd7781ca4c86cbe3f1714a3cd645746c3` |
| [P959 BDTNS ID](https://database.factgrid.de/wiki/Property:P959) | 69,247 | `aef6c85641892f034deb8b852fe609eab36c459f5c9fc46d7b78ea4738307bbe` |

## Reading the evidence

The captured entity map has 17,841 items. Every one of the 17,405 populated
P695 values names Girsu (Q389832). The corpus was selected by place.
An identical place label therefore carries no presumption of independent
corroboration. The catalogue retains both the FactGrid assertion and any
qualification on the current CDLI record. For example, P105706 has a Girsu
attribution qualified by CDLI and a Nippur attribution in BDTNS. On P134572
the current CDLI attribution is Nippur, itself uncertain.

- The 17,837 direct P692 matches include 2,707 of 11,048 records without ATF. Cross-checking BDTNS or an exact inventory or accession string confirms 16,203 associations. The remaining 1,634 are source assertions. Confirmation concerns identifier agreement only. The 17,845 evidence rows also include five reverse-only candidates and three component candidates. These cover 17,839 distinct corpus records in total.
- For P959, 15,793 direct links agree with CDLI, 301 add a key and 53 disagree. Only decimal keys are padded for comparison. Original strings and possible-duplicate annotations survive in `details.cdli_bdtns`. A reverse match to a different P692 is a separate candidate without transferred object or publication claims. For example, P295828 and P295838 exchange BDTNS IDs across the two sources. Neither record replaces the other.
- P329 qualifiers P10 (inventory), P804 (accession) and P8 (part of) remain grouped by holder. The common inventory field excludes placeholders, 68 designations reported as inventory numbers and one conflicting suffix. Fifteen shelfmarks fill archival CDLI placeholders, twelve at Leiden and three in Warsaw. Date literals, aliases and the 446 P1053 citations remain source strings. Only P1053 supplies publication rows. P69 identifies links to online transcripts. No transcript or media contents were requested.
- Forty-three items supply height, width and thickness in cm. Fourteen Hilprecht items also give area in cm² and volume in cm³. P188 uses the statement's own P1029 side and P15 [3D rendering](https://database.factgrid.de/wiki/Item:Q893157) qualifier. The 84 directly matched IIIF renderings are computer-generated views. P1034 supplies 14 direct PLY pointers. No asset licence or successful asset download is inferred from the metadata.
- P134380 lists HS 1068a and HS 1068b. Three Jena accessions HS 1068B_1 to _3 lack P692 and P959 and remain candidates, including their 18 views. The [first item's](https://database.factgrid.de/wiki/Item:Q897040) P1034 filename says HS_1198b and remains unresolved. The other two model links are candidates. Later CDLI places P134572 at Nippur while FactGrid retains Girsu. P538764 and P542374 have period discrepancies. P377959 has a conflicting eBL number.
