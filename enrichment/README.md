# Girsu catalogue enrichment

One catalogue entry for each of the **30,256 P numbers** in [Girsu at f22104f](https://github.com/caiusdfolkerts/girsu/tree/f22104f3deb148b2a05964afe0cff5b50e683e0d). Each entry connects the object, text, editions, bibliography, digital resources and related records. The population includes 11,048 entries without registered ATF, along with composites, fragments, seals and retired numbers. A P number need not represent a single physical tablet.

[Read AO 27506](examples/P109033.md) · [Follow its evidence](P109033.md) · [Browse the bibliography](reports/works.csv) · [Coverage and limits](COVERAGE.md) · [Attribution and reuse](SOURCES.md)

## Get started

Run the following command once from the repository root. Python 3.11 or later with SQLite JSON support is sufficient. Building the index works offline and needs about 1.5 GB of free space.

```sh
python3 -m enrichment build
```

The reader opens `girsu-enrichment.sqlite3` in the current directory. Put `--db PATH` before a command to use another file. To read the catalogue without SQLite, use the [compressed entries](data/catalogue.jsonl.gz) and [works](data/works.jsonl.gz) as described [below](#read-the-data-directly).

## Look up a tablet

The inventory AO 27506, the excavation number AOTc 311, BDTNS 028614 and the publication number DAS 311 all lead to P109033. A second attribution of DAS 311 remains visible as a candidate. [The annotated example](P109033.md) explains why.

```sh
python3 -m enrichment entry 'AO 27506'
python3 -m enrichment find 'Louvre AO 27506'
python3 -m enrichment entry 'BDTNS 028614' --json
python3 -m enrichment find 'DAS 311'
python3 -m enrichment find 'Firth, ATR 54 p. 58, Table 1, DAS 311'
python3 -m enrichment find 'Nisaba 22 §8.1 no. 76'
python3 -m enrichment find 'Nisaba 22 §8.2 no. 76'
python3 -m enrichment find 'TP 668'
python3 -m enrichment find 'https://epub.ub.uni-muenchen.de/6413/1/6413.pdf#page=6'
python3 -m enrichment find 'BPOA 1 30' --accepted-only
python3 -m enrichment resources P109033 --kind photo
python3 -m enrichment related S004314
python3 -m enrichment review P128464
```

`entry` produces Markdown or structured JSON. A unique accepted match is required. `find` returns *all* readings with source, spelling, scope and confidence. It tolerates spacing, numeric padding and documented variants. A single unresolved match cannot select an entry. Use `get P109033 --works` for the underlying observations and exact citation records.

An exact PDF page or Internet Archive leaf returns the recorded citation occurrences at that address. The example above locates nine entries in a review on printed p. 137. A page may discuss several works. Use the individual references to distinguish the review, the work being reviewed and the sources it quotes.

In *Nisaba* 22 the catalogue in §8.1 gives **76** twice, for BM 23446 and HSM 1345. The concordance in §8.2 lists HSM 1345 under that number. The two searches above show how the section affects the result. See [the printed references](citations.md#compound-and-indirect-references).

## Follow a corrected inventory number

A search for `BPOA 1, 30` illustrates why catalogue-only records matter.
BDTNS reports that the printed inventory points to [BM 16040, P317343](examples/P317343.md),
which has eight numbered lines in Girsu. BDTNS records a correction to
[BM 16042, P317345](examples/P317345.md) in both
[039280](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=039280)
and [039281](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=039281).
The latter record has no registered ATF in Girsu. Its entry links to the
BDTNS transliteration and photographs. Unrestricted lookup retains both
readings. `--accepted-only` returns P317345. The two objects, their images
and the original text records remain separate.

## Start from a publication

```sh
python3 -m enrichment works 'Lafont 1985'
python3 -m enrichment work B000633 --tablets-only
python3 -m enrichment work DAS --at 311
python3 -m enrichment work 'Firth 2012' --at 'p. 58, Table 1, DAS 311' --tablets-only
python3 -m enrichment work 'Civil 2011' --at 'p. 280' --tablets-only
python3 -m enrichment work 'AfO Register 29/30' --at 'p. 438' --tablets-only
python3 -m enrichment work 'CBT II' --at 'p. 188' --tablets-only
python3 -m enrichment work 'Berens' --at 'p. 152' --tablets-only
python3 -m enrichment work UDT --at 'p. 194' --tablets-only
python3 -m enrichment work 'AST Ur III (CDLI)' --at 'pp. 232–233' --tablets-only
python3 -m enrichment entry 'Witzig 2023 II, p. 79'
```

`works` searches labels, titles, author–year forms and identifiers such as a DOI or ISBN. A year can identify several books. Inspect the hits and select a namespaced key such as `cdli:16269`. `work` follows accepted equivalences and returns metadata, exact citation occurrences and distinct P numbers. The default includes historical references to particular items. Different editions of a text, group membership and claims about a whole series remain distinct.

* `--at` compares a supplied reference within the work. It tolerates a number marker, padding on a simple item and punctuation variants in a volume and page. A named page or plate also retrieves entries on that page or plate with an explicit item or subreference. Pages, plates and text numbers stay distinct. Ranges stay intact.
* `--include-context` adds references to groups, lots, collections, inventory ranges, comparisons with other objects and superseded numbering.
* `--include-parts` descends from a volume to its constituent works. A chapter's pages remain its own.
* `--include-candidates` includes uncertain claims and assignments. It does not merge disputed work identities.

A short label can have two meanings. `find 'Berens 14'` finds P105725, the printed item, and P105746, which has that inventory number. Use `entry 'Berens no. 14'` for the printed item or `work 'Berens' --at 'no. 14'` to see its references. Likewise, `SAT 2/3` names a publication and `SAT 2, 3` identifies an item. See the [lookup conventions](identifiers.md) for other cases.

## Read the data directly

[Catalogue JSON Lines](data/catalogue.jsonl.gz) contains one entry per P number, sorted by ID. [Works JSON Lines](data/works.jsonl.gz) contains one entry per bibliographic unit. Both are UTF-8 gzip streams. The [manifest](data/manifest.json) records their hashes and the input fingerprint. To use the catalogue without SQLite, load the smaller file keyed by `key`, stream the catalogue and follow each citation's `work_key`.

A claim's `evidence` list refers to its entry's source register. Each register item identifies `evidence/<dataset>.jsonl.gz` and the one-based line number, plus the URL, matching basis and retrieval information where available. Rows supporting incoming relationships can belong to another P number. Original assertions remain unchanged. The internal numeric IDs are local to this build. Cite the stable P number and the source's own identifier.

```python
import girsu
from enrichment import Catalogue

with Catalogue("girsu-enrichment.sqlite3") as catalogue:
    pid = catalogue.resolve("AO 27506")
    pair = catalogue.with_source(girsu.Graph(), pid, structured=True)
    print(pair["enrichment"]["object"]["museum_no"])
    key = catalogue.resolve_work("DAS")
    print(catalogue.work_tablets(key, reference="311"))
```

Only `with_source` needs the canonical Girsu reader. It calls `Graph.source()` for either partition. It leaves the canonical record and the repository unchanged. For standalone access use `catalogue.entry(pid)` or iterate over `catalogue.entries`.

## Interpret a match

**Confirmed** identifies a checked correspondence under the source-specific test. **Asserted** records an explicit claim. **Candidate** marks a possible or contested association. **Unresolved** retains information without a secure assignment. The first two count as accepted. Even a confirmed identity can carry conflicting dates, dimensions or publication assignments.

Scope identifies the object, component, composition, historical state or wider context to which the claim applies. A publication's `status` concerns the citation and `key_status` its work assignment. A reported reference can have two locators, one in the work cited and one in the work reporting it. A common mark, seal owner or sequence of lines never establishes documentary identity by itself.

See the field notes for [objects and dates](objects.md), [identifiers](identifiers.md), [citations](citations.md), [works](work_catalogue.md), [media and text](resources.md) and [relationships](relationships.md). The [availability matrix](reports/availability.csv) has one line per record. Its [definitions](AVAILABILITY.md) distinguish missing information from failed retrievals and explicit negatives.

## Query with SQLite

`tablet` is the anchor. `holding`, `collection`, `object`, `identifier`, `alias`, `publication`, `resource`, `relationship` and `review` retain separate observations. `work_family` maps source keys to the common bibliography. `work_tablet` gives accepted item-level pairs. `evidence` contains the source JSON, and `input_file` records file hashes.

```sql
SELECT source_id, source, type, reference, status, key_status, scope
FROM publication
WHERE canonical_key = 'cdli:16269' AND reference = '311'
ORDER BY source_id, id;

SELECT e.source_id, e.source, r.face, r.url, r.credit, r.rights
FROM resource r JOIN evidence e ON e.id = r.evidence_id
JOIN tablet t ON t.source_id = e.source_id
WHERE t.atf_state = 'no_atf' AND r.kind = 'photo'
  AND r.access IN ('file','image_service')
  AND r.status IN ('confirmed','asserted') AND r.scope = 'record'
ORDER BY e.source_id, e.source, r.url;
```

## Verify and regenerate

```sh
python3 -m enrichment verify --data enrichment/data
python3 -m enrichment --db rebuilt.sqlite3 build
python3 -m enrichment --db rebuilt.sqlite3 verify --data enrichment/data
```

Add `--repository .` to `verify` in this branch to check the original Girsu files. See [acquisition and tests](ACQUISITION.md) for a complete regeneration. The supplied evidence contains attributed catalogue data and links. Source-specific terms apply, including non-commercial restrictions. Check [reuse conditions](SOURCES.md) before redistribution.
