# Searching names in Girsu

In P205120 the source and recipient have different written forms,
`lu2-{d}nin-gir2-su-ta` and `lu2-{d}nin-gir2-su`. Both have the ePSD2
headword LuNinŋirsukak[0]PN. Both occur in the same five entries.
Only the recipient has a parent in relation rel1. A search for either
spelling finds both occurrences and preserves the separate roles.

The index runs locally with Python 3.11+ and SQLite through the standard
library. Change to the repository root. The release puts the databases one
directory above it. Use the names source database with the matching index.

```sh
girsu_names() {
  python3 -m names --lexical ../girsu-name-sources.sqlite3 --db ../girsu-names.sqlite3 "$@"
}
girsu_names search --name 'LuNinŋirsukak' --source P205120
girsu_names search --source P205120 --name 'lu2-{d}nin-gir2-su-ta' --role recipient
girsu_names search --name Girsu --kind place --role location --limit 3
girsu_names search --source P100892 --category place --component Tiraš
girsu_names search --source P109985 --gazetteer cigs:SUS
girsu_names search --category institution --name 'House of Ur-DUN' --status all --count
girsu_names search --reference notizia --category institution --status all --count
girsu_names search --source P205975 --entry entry2 --via contains --name 'House of Ur-DUN'
girsu_names search --source P106900 --anchor m16 --via piece --role intermediary
girsu_names search --source P105740 --owner m1 --status all
girsu_names search --source P110537 --reference schrakamp --include-marked
girsu_names variants qpn:x000201340
```

Search emits one JSON object per occurrence. Use `girsu_names inspect ID`
with the integer ID from this build. For a permanent reference use source,
version, view and pointer, or source witness hash, physical line and
zero-based, end-exclusive token bounds. Cite the project, archive hash and
ORACC word or phrase reference as well. In a split mention use
`lexical.pieces` for the individual witness positions.

```python
from names.query import Index

with Index('../girsu-names.sqlite3', '../girsu-name-sources.sqlite3') as g:
    row, = g.search(source='P205120', name='LuNinŋirsukak', role='recipient')
    evidence = g.inspect(row['id'])
    assert evidence['context']['relations']['rel1']['object_id'] == 'm3'
    for path in row['accounting']:
        if path['kind'] == 'participant' and path['role'] == 'recipient':
            entry = evidence['context']['entries'][path['entry']]
            print(entry['id'], entry['measurements'])
    print(list(g.variants(row['readings'][0]['entry_id'])))
```

## How to read results

An occurrence belongs to a written passage. A shared spelling, citation
form or glossary entry never establishes a person's identity. Use
`--origin mention` for Girsu's own fields, `--origin text` for additional
spans such as longer field names and dates. The default includes both.
They can overlap. Count transactions by source and entry in a single view.

| Filter | What it selects |
|---|---|
| `--name` | Citation forms, published forms, reviewed labels and spellings of supported readings. A spelling can retrieve competing headwords. For a sequence, each word must match in order. |
| `--raw`, `--spelling`, `--search-form` | Exact local characters, the folded transliteration key, or Girsu's own search form, respectively. |
| `--normalized`, `--level` | The exact supported display string or its evidence level. `name` has a whole external name, `lexical` a whole common-noun analysis and `sequence` an ordered set of citation forms. |
| `--pos`, `--authority`, `--master` | Restrictions on the same whole analysis (part 0). A master link records a shared dictionary entry or the very same word. |
| `--component`, `--component-pos`, `--component-master` | Restrictions on one member. Positive parts count starting local pieces from one, or the external order for additional spans. |
| `--entry`, `--kind`, `--role` | Restrictions on one accounting path. Use `--via` to follow related evidence and `--anchor` to select its mention. See [accounting](NAME_CONTEXT.md). |
| `--word`, `--text-id`, `--bdtns` | A cited word, an edition's own identifier or a six-digit catalogue number. See [editions](NAME_EDITIONS.md). |
| `--reference`, `--alternate` | A citation family or exact code and a cited rendering. A publication can give a different label or refer only to a document. See [passage references](NAME_PASSAGES.md). |
| `--compare`, `--parallel-label`, `--listed` | Other entries for the writing, cited labels at matching passages on other tablets, or a separately loaded publication list. See [personal names](NAME_PEOPLE.md). |

The default view uses current records. `--layer canonical` returns the
evidence records with their alternatives. Girsu's reader retains archived
versions. Default searches return only `supported` correspondences. Request
`--status all` for candidates, conflicts and unresolved passages too.
A candidate has evidence that needs qualification. A conflict keeps a
disagreement between readings, classes, boundaries or publications. An
unresolved mention lacks an adequate whole analysis and can have readable
parts. Only supported rows have a value in `normalized`.

`--include-marked` adds candidates with an otherwise usable direct reading
under `reported`. Their editorial marks and candidate status remain visible.
Use `--reported` with `--status candidate` to select one such label. A
shortened local field requires an explicit word-base match. An alternate
sign value requires corroboration of *both complete spellings*. Neither
rule allows arbitrary suffix stripping or sound-based guessing.

## Coverage

All 18,409 current sources at `f22104f` are included. The source index binds
18,102 Ur III, nine Lagash II and one Old Akkadian ePSD2 editions. Fifteen
have no exported words. The other 297 sources lack a bound edition.
The following denominators include every default-view Girsu mention,
including damaged or withheld forms.

| Mention | Total | Supported | Share | Candidate | Conflict | Unresolved |
|---|---:|---:|---:|---:|---:|---:|
| Person | 107,934 | 81,339 | 75.4% | 11,620 | 6,957 | 8,018 |
| Place | 16,137 | 10,955 | 67.9% | 1,889 | 1,773 | 1,520 |
| Institution | 5,818 | 4,119 | 70.8% | 1,026 | 411 | 262 |
| Deity | 3,678 | 2,437 | 66.3% | 592 | 518 | 131 |

The first three columns below partition supported mentions. The last two
columns are separate. A common noun or sequence can make a field or
household searchable without conferring a proper-name class on it.

| Category | Whole name | Lexical | Sequence | Marked candidates with `reported` | Supported additional spans |
|---|---:|---:|---:|---:|---:|
| [Person](NAME_PEOPLE.md) | 81,339 | 0 | 0 | 8,491 | 4,140 |
| [Place](NAME_PLACES.md) | 8,163 | 651 | 2,141 | 1,146 | 8,267 |
| [Institution](NAME_INSTITUTIONS.md) | 390 | 938 | 2,791 | 495 | 655 |
| Deity | 2,437 | 0 | 0 | 237 | 3,088 |

Of the personal mentions, 20,681 supported labels contain a period,
often a sign-by-sign reading. Of the places, 3,361 supported mentions
have reviewed gazetteer links. The 65,275 supported personal mentions
with participant links retain their recorded roles.

[Validation](../names/validation/README.md) covers both views, all
115,004 supported rows across them, 10,376 separately reported readings,
accounting paths, searches and 350 masked model re-readings. It measures
agreement with sources. It cannot certify ancient identity or location.

## Regeneration

Use the release archives offline. To obtain them afresh use
`python3 -m lexical fetch --resources ../resources` for the six
[vocabulary inputs](../lexical/SOURCES.md), then save
[ETCSRI](https://oracc.museum.upenn.edu/json/etcsri.zip) and
[ePSD2 royal](https://oracc.museum.upenn.edu/json/epsd2-royal.zip)
under their URL filenames. Builds check the pinned digests. Review changes
in upstream releases before replacing those pins.

```sh
python3 girsu.py verify
python3 -m lexical --db ../girsu-lexical.sqlite3 update --resources ../resources
python3 -m names.sources --lexical ../girsu-lexical.sqlite3 \
  --output ../girsu-name-sources.sqlite3 --resources ../resources
girsu_names build --resources ../resources
girsu_names verify
girsu_names report
girsu_names report --layer canonical
girsu_names search --status all | gzip -n -6 > ../girsu-names.jsonl.gz
```

For new or corrected records, repeat the update, source preparation and
build. Each stage checks its inputs. The source builder copies the ordinary
vocabulary index before aligning reviewed changes of P number. Neither the
canonical corpus nor the vocabulary implementation is edited. New names
can use the same rules. A curated reference needs its recorded evidence to
survive. Changed evidence can cause a reference to be withheld.

An existing verified vocabulary index from revision `36b3ef1` can be reused.
To use the ordinary vocabulary alone, set `--lexical` to that file for
**both** build and query. This omits the 328 additional editions. Building
without `--resources` also omits direct master instances and royal comparisons.
Each index is bound to the exact vocabulary used. Full verification checks
both databases. Querying stale combinations fails.

The [ORACC JSON](https://oracc.museum.upenn.edu/doc/opendata/json/)
exports supply CC0 annotations and glossaries. See the [Ur III hub](https://oracc.museum.upenn.edu/epsd2/admin/ur3/hub.html),
[QPN](https://oracc.museum.upenn.edu/doc/help/languages/propernouns/),
[project provenance](PROVENANCE.md) and source-specific terms. This layer
reuses Girsu's reader and vocabulary transliteration, alignment and lexical
data. Occupational terminology stays in vocabulary.
