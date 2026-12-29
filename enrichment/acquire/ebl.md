# Electronic Babylonian Library

Sources used 26–28 December 2026

- [Public fragment inventory](https://www.ebl.lmu.de/api/fragments/all), 328,960 keys, SHA-256 `a3de963c753cf1f564b371fed3bcd0bf4824682bbcf1aa21e8ba404cdd080016`. A key indicates presence in this inventory. It does not assert that a specific image, edition or reference exists.
- [Fragment endpoint example](https://www.ebl.lmu.de/api/fragments/BM.14861) and [Library record](https://www.ebl.lmu.de/library/BM.14861). Dates of direct record access appear in `details`. The API returns object metadata, joins, references and indicators for available images and editions. The direct harvest is partial and prioritizes Girsu entries lacking CDLI inscriptions.
- Yunus Cobanoglu, *Transliterated Fragments of the Electronic Babylonian Literature Project (eBL)*, 18 October 2023, [Zenodo 10018951](https://doi.org/10.5281/zenodo.10018951), CC BY 4.0. The archive yielded 12 Girsu links among 23,289 entries. The script verifies the SHA-256 of `fragments.json` before selecting keys and CDLI identifiers. The archive is a historical snapshot. A direct fragment response takes precedence.
- [About eBL](https://www.ebl.lmu.de/about) describes the Library, catalogue and folio sources. [eBL Library terms](https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/6498b2a8df7c8465b3ca79ea9148db1258f4ecaa/src/about/ui/fragmentarium.tsx) assign CC BY-NC-SA 4.0 to editions. [Museum credits](https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/6498b2a8df7c8465b3ca79ea9148db1258f4ecaa/src/fragmentarium/domain/museums/museumsRToZ.ts) and [photo view](https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/6498b2a8df7c8465b3ca79ea9148db1258f4ecaa/src/fragmentarium/ui/images/Photo.tsx) provide the notices for legacy photographs. The artist, where supplied, is read from the photograph by the viewer. No EXIF or binary images were acquired. Gallery, folio and CDLI links carry their own terms. See individual records for credits and rights. [Dimensions](https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/6498b2a8df7c8465b3ca79ea9148db1258f4ecaa/src/fragmentarium/ui/info/DetailsFields.tsx) are in centimetres.

- [VAM acquisition registers](https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/6498b2a8df7c8465b3ca79ea9148db1258f4ecaa/src/about/ui/foliosContemporary.tsx), Vorderasiatisches Museum, Staatliche Museen zu Berlin. Louisa Grill and Anita Stenke indexed the registers for eBL. eBL reports a Creative Commons license for the Heidelberg digitisation. The specific license is unverified here. The register page identifier in an eBL folio is preserved as supplied. A reference with `htr_notes` indicates that the omitted notes include a warning about automated handwritten text recognition. An acquisition year of 0 is treated as unknown.

## Matching

15,447 CDLI resource-254 identifiers cover 15,436 of 30,256 P records. The public listing includes 14,876 of those identifiers. The remaining links are retained with an absence flag. An inventory-only candidate requires a unique museum prefix and number within the input plus a public inventory match, and no existing CDLI link for that key. The comparison strips numeric zero padding and preserves letter suffixes. The original source numbers are retained. Compound numbers and ambiguous matches are excluded from this fallback.

An optional `priority.tsv` file in the cache can include additional source leads, one P number and eBL key per line, separated by a tab. The harvest used 28 leads from FactGrid supplied by the parallel catalogue research. These are lookup hints. Only an eBL response with the matching museum number and an in-corpus P number can add a new link outside the CDLI and inventory matches. A reciprocal P number in the individual fragment confirms a link. A disagreeing P number or returned museum key downgrades the link to candidate. Differences in inventory forms are flagged for inspection. Separate fragment metadata for multi-key records appears under `details`. The eBL collection label is distinct from excavation site. Unchecked joins are candidates. A join target without a mapped P keeps the eBL identifier. Join groups include their own member metadata, while relationship edges omit self-links.

Only factual metadata and locators are exported. Controlled terms are extracted from object descriptions for material, type and condition. Explicit inscription line counts preserve order without face assignments. Bracketed or ambiguous counts are omitted. No edition text, image, sign sequences or full descriptions are bundled. Face names refer to ATF markers and do not establish which surfaces are visible in photographs. An absent resource in an unqueried fragment is unknown.

A short case reference preserves the number as printed, including a
rejection. A case number cannot on its own establish a join. For instance,
[BM.12544.A](https://www.ebl.lmu.de/library/BM.12544.A) expressly rejects
the pairing suggested by the combined BDTNS mark on P315592. The link to
that part remains a candidate. An independently identified case retains
its own record even when the expected pairing fails, as at P205838.

The object type follows specific descriptions such as an envelope, a
case fragment or a tablet in a case. In [LB.270](https://www.ebl.lmu.de/library/LB.270)
the tablet mentioned is LB 0414. The older search summaries retained
the word “tablet” wherever it occurred. When the full record describes
a more specific type for the same key, the object display gives that
reading. Both observations survive in the evidence.

For [MLC.1025](https://www.ebl.lmu.de/library/MLC.1025), the tablet
basket explains the function of a bulla. At [LB.467](https://www.ebl.lmu.de/library/LB.467),
the label or tag itself has tablet form. The inventory warning remains
separate. A fragment without a named carrier retains only its fragment
status. An attached piece of envelope is recorded as a feature of the
described object. A reference to a separate envelope does not by itself
change the tablet's type.

Short condition clauses retain the affected part and any doubt. For
example, [BM.98450](https://www.ebl.lmu.de/library/BM.98450) is friable,
with repair or cracking given as alternatives. A write-off is an object
note. Repair in a year formula gives no evidence about conservation.
On the same accepted eBL key, the object display omits any isolated
condition term listed under `superseded_search_conditions` in the direct
record. Older search receipts retain their original terms. A search-only
observation may lack qualifications available in the full description.

[Reviewed preservation readings](ebl_preservation.tsv) summarize longer
Leiden and Chicago descriptions. Each row applies only to its eBL key
and the SHA-256 of the exact UTF-8 description. Separate observations
use a vertical bar. Changed wording requires a fresh reading. These
phrases describe the source's observations, including localized losses
and partial reassembly. They do not certify present condition.

## Dates in search results and full fragment descriptions

eBL's [date reader](https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/6498b2a8df7c8465b3ca79ea9148db1258f4ecaa/src/chronology/domain/Date.ts)
passes `king.orderGlobal` to an [exact lookup](https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/6498b2a8df7c8465b3ca79ea9148db1258f4ecaa/src/chronology/ui/Kings/Kings.tsx)
in [Kings.json](https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/6498b2a8df7c8465b3ca79ea9148db1258f4ecaa/src/chronology/domain/Kings.json).
See the [List of Kings](https://www.ebl.lmu.de/tools/list-of-kings) for
the chronology and credits. The catalogue retains the raw field and
displays the names from the small checked subset in [ebl_dates.py](ebl_dates.py).
Verify it with `python3 -m enrichment.acquire.ebl_dates /path/to/Kings.json`.
Unrecognized keys and zero yield no name. No absolute dates are assigned.

The distinction between 11.16 (Ur-Bau) and 11.17 (Gudea) matters for
[LB.261](https://www.ebl.lmu.de/library/LB.261), whose description gives
Gudea and whose structured date has 11.16. Both are qualified. Eleven
British Museum search records with a Ur III script label have key 23,
Bur-Sin of Isin, and one has 51, Hammurapi. Retain the source names as
candidates. A ruler assignment and a script period are different claims.

[Reviewed labels](ebl_dates.tsv) are tied to the P number, museum key and
SHA-256 of the entire fragment. A changed response drops the reading until
reviewed. The labels preserve explicit rulers, with standardized capitalization
and year numerals. The date note records the description separately from
the structured fields. At [LB.238](https://www.ebl.lmu.de/library/LB.238),
for example, both month numbers retain the intercalary designation.

At [LB.369](https://www.ebl.lmu.de/library/LB.369) the description gives
Amar-Suen 7 while the structured year is 8. Both readings remain visible
as candidates. Alternatives likewise qualify a single structured choice.
At [LB.528](https://www.ebl.lmu.de/library/LB.528) the end of an account
appears among referenced dates. [LB.2451](https://www.ebl.lmu.de/library/LB.2451)
distinguishes the writing date from an earlier debt. Matching search records
inherit a qualification only for the same key and identical date fields.

Cross-checks use a single CDLI label and a confirmed direct record, or
a search result with the British Museum inventory and full registration
independently checked when no direct date is present. A year comparison
requires the same ruler. Month numbers are compared only within a common
regnal year. A day comparison requires matching month numbers. The
comparison equates the name forms Šu-Sin and Šū-Suen, Ibbi-Sin and
Ibbi-Suen. It neither converts calendars nor selects a preferred date.

## Bulk search and targeted records

The [Ur III query receipts](../evidence/ebl_search.json) cover 58,864 of
58,879 search positions. Repeated server errors persisted for 15 individual
offsets after reducing the query to a single result. These are positions in
the whole Ur III search, so the number of Girsu records affected is unknown.
Search summaries include supplied CSL references, registration, material
and image availability. Retrieval of a full fragment can add dimensions,
joins, external identifiers and editorial history.

Individual checks prioritised records missing CDLI inscriptions, keys
outside the period search, multiple identifiers, explicit cross-links
and disagreements. A further pass checked the 183 remaining British
Museum component and lettered fragment records with matching registrations.
The final pass checked 13 additional join partners named by eBL. All
13 returned individual records. Each receipt records the response for
that partner. A reciprocal group and an exact inventory match are required
before adding an external CDLI endpoint to an eBL join. For P234808,
eBL explicitly marks the envelope's counterpart as outside the
Fragmentarium. It remains an identified partner without a retrieved record.
See the [relationship guide](../relationships.md).
The [media receipts](../evidence/ebl_media.json) cover inventories identified
by the search and by individual responses. The [gallery viewer](https://github.com/ElectronicBabylonianLiterature/ebl-frontend/blob/6498b2a8df7c8465b3ca79ea9148db1258f4ecaa/src/fragmentarium/ui/images/MediaViewer.tsx)
prints both the image attribution and the museum notice. The full credit
is retained. Fourteen files also give explicit image terms or a named
copyright holder. Five Jena files state a licence. Six Yale notices
name the collection alone. On three British Museum images the attribution
states CC BY NC 4.0 and the museum notice CC BY-NC-SA 4.0. Both statements
survive as `rights` and `museum_rights` with a review flag. Other gallery
records can have museum terms alone. A funding acknowledgement alone
supplies no rights statement. Check the original notices before reuse.

[AfO](../evidence/afo.json) and
[traditional-reference receipts](../evidence/ebl_references.json) are separate.
The [AfO notes](afo.md) distinguish an index mention from a passage checked
in the publication itself.

An unlisted number and a failed request have distinct issue types. A listed
form ending in `.A` does not automatically replace an unsuffixed number.
The supplement tests the explicit component mark and its full registration.
A contrary P number is recorded without assigning the other tablet's facts.
When several fragment keys occur on one P, read their individual statuses.

## Rebuild

Run from the repository root with Python 3 and `requests`. Optional `orjson` accelerates parsing.

```sh
python3 enrichment/acquire/ebl.py --cdli /path/to/cdli.jsonl.gz --cache /path/to/ebl-cache --fetch --output enrichment/evidence/ebl.jsonl.gz
python3 -m unittest enrichment.tests.test_ebl
```

The cache holds the inventory in `all`, individual responses in
`records/*.json.gz` or the older `fragments.jsonl.gz` stream, and the
selected Zenodo subset in `selected`. The importer checks
[robots.txt](https://www.ebl.lmu.de/robots.txt), waits at least ten seconds
between requests and skips cached keys. A complete fragment run can exceed
two days. Use `--until` with an ISO timestamp or `--limit N` for a bounded
run. A file named `stop` in the cache stops the queue after a record.
Move it aside to resume.

To recheck specifically the outstanding cross-links and components after
the main import, run the following in a working copy. Leave the host idle
for at least its crawl delay between separate commands.

```sh
python3 -m enrichment.acquire.ebl_supplement --cache "$CACHE/ebl" --cdli "$CURRENT" --components --partners --fetch
python3 -m enrichment.acquire.pipeline --cache "$CACHE" --replay ebl --db new.sqlite3 --data new-data
```

The first command populates the cache. The second projects all responses
from the cache and recomputes concordances, with no network calls. See
[the main instructions](../ACQUISITION.md) for all three catalogues.

The partner check follows one step from a Girsu record. Repeat after any
new direct matches to cover their partners. Each checked join records
the other member's own number and whether its group points back. A
partner outside Girsu stays outside. A failed look-up and a positive
response that omits a return link remain different results.
