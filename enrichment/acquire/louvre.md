# Louvre collections

The [Musée du Louvre](https://collections.louvre.fr/en/page/apropos) publishes
[entry JSON](https://collections.louvre.fr/en/page/documentationJSON) by appending
`.json` to an ARK. The list `louvre_arks.txt` records object URLs identified by
inventory searches and contiguous accession groups, checked against the live
entry JSON. No ARK is assigned by interpolation alone. The catalogue search
returned a bot challenge. The acquisition uses individual object JSON and
publicly indexed catalogue pages. It skips search exports and photo files.

From the repo root, with the project CDLI snapshot and an empty cache directory

```sh
python3 enrichment/acquire/louvre.py --cdli /path/to/cdli.jsonl.gz \
  --cache /path/to/louvre-cache --download --output enrichment/evidence/louvre.jsonl.gz
```

The cache holds an ARK-named JSON file per object. Omit `--download` for offline
rebuilds. Missing files are fetched sequentially with a minimum three-second gap.
For each run with missing entries, the shared robots parser checks the museum
policy, including wildcard paths and rate limits. The client accepts direct
entry JSON URLs only and stops on redirects.
An HTTP failure stops the run. The same command resumes from cached successes.
The museum can revise the entries. Compare each `details.sha256` and
`details.updated` against the evidence before attributing changes to the join.

The denominator is 870 Girsu CDLI records assigned to collection 647. The join
requires an inventory number on both sides within the Louvre Near Eastern
Antiquities department. Simple inventory numbers permit whitespace, left
padding and case variants on suffixes. The original source strings survive.
The principal inventory is used by default. An explicit alternate inventory
can establish an identity if the principal number has no CDLI match. Distinct
museum components of a single CDLI entry get separate rows with
`details.scope = "component"`. Lettered components require a matching DAS
locator in addition to the base inventory. Partial matches to joined CDLI
inventories remain candidates unless a separate edition check establishes
the part. A second DAS locator check flags inconsistent
numbers. A location differing from Girsu/Tello triggers review. AOTc codes
are copied from the typed museum field. Photo position is the museum display
order. A face requires an explicit label. Dates, dimensions, materials and
bibliographical references are retained in the museum's wording and units.

Each row credits Musée du Louvre, links the original entry and records the
entry revision date. The [terms of use](https://collections.louvre.fr/en/page/cgu)
§4.1.2 apply the Etalab Open Licence to entry text. Preserve attribution, source
and revision date. Open direct links in a new window without embedding (§5).
Photo links lead to separately controlled resources. The terms in §4.1.1.2
limit reuse of the photographs and require the specific credit and entry
permalink. No images are included in this dataset.

## Snapshot

The 26 December 2026 acquisition links 759 distinct Louvre entries to 751
CDLI records in 761 rows. Of those records, 746 have confirmed links and
five have only candidate links. The 119 records without a match include 11
unspecified AO inventories. An apparent alternate inventory for AO 7937
belongs to a different department and findspot and was excluded.

The evidence includes 1,098 credited photo links, 65 explicitly labelled
faces, 1,067 bibliography entries, 470 rows with measurements and 66 with
explicit condition statements. P109033 is independently corroborated by
AO 27506 and DAS 311. The [Louvre entry](https://collections.louvre.fr/ark:/53355/cl010151815)
supplies AOTc 311 and one credited photograph without a face label.

Four combined records have additional checks in `review_components`.
P108810 and P109077 have matching inventories, DAS references and AOTc
numbers. See [the Paris checks](paris.md) for the different roles.
For P226980, [AO 27907](https://collections.louvre.fr/ark:/53355/cl010152187)
and [AO 27910](https://collections.louvre.fr/ark:/53355/cl010152190)
are a foundation figurine and a foundation tablet. Both cite E3/2.1.2.11.
The NBW citations distinguish them as Šulgi 15 B and A, respectively.
For P226530, the [AO 36 entry](https://collections.louvre.fr/ark:/53355/cl010119588)
cites E3/2.1.2.55 and Parrot p. 222 n. 354. It covers the upper fragment
alone. See `paris_excavations` for the joined object and the material
disagreement. These checks require the exact inventories and references
for the named components.

Three tablets have independently corroborated identities and a disputed
findspot. CDLI gives Girsu and the museum gives Drehem. The Louvre findspot
remains a candidate in the object fields. For [AO 3636](https://collections.louvre.fr/ark:/53355/cl010160991)
the CDLI museum link, RA 8 p. 87 and the Šulgi attribution agree.
[AO 5497](https://collections.louvre.fr/ark:/53355/cl010166146) and
[AO 5511](https://collections.louvre.fr/ark:/53355/cl010123959) have
matching TCL 2 catalogue numbers, plates 10 and 22 respectively, and
matching ruler attributions. BDTNS repeats the three publication numbers.

Sixteen confirmed entries carry `louvre_attribution_difference` for a
different named ruler or period, including six physical seals. The check
preserves alternatives and compares the explicit labels only.
For [AO 16650](https://collections.louvre.fr/ark:/53355/cl010141549) the
museum and CDLI agree on TG 1459. CDLI and ARMEP P226962 give Šulgi.
The museum reports Gudea and Ningirsu. See `yale_parrot_history` for
the different dedication on Parrot p. 223. The museum's two thickness
values survive as printed, without supplying a width.

Three special inventory groups retain candidate status. AO 2436 and the
uncertain CDLI AO 02436bis ? share DAS 287. The issue concerns the
inventory suffix on a whole tablet. See [the Paris checks](paris.md)
for the competing use of the number. AO 13003 and its two CDLI
subentries share the FT 2 plate 45 citation. The two AO 3298 entries share
RIME E3/2.1.4.13 with the CDLI records, which have overlapping component
numbers. These records retain the original inventory claims. The candidate
relationships do not assign a specific photograph to an individual text.
