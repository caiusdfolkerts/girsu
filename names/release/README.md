# Girsu names v1.0.0

This release links personal names, places, divine names and institutional expressions in 18,409 Girsu sources to textual evidence, accounting entries and published analyses. A shared spelling or glossary entry never establishes historical identity.

## Read the data

The [compressed JSON Lines export](girsu-names.jsonl.gz) has 158,009 default-view occurrences, including 115,000 supported readings. It preserves candidates, conflicts and unresolved cases. Additional text spans can overlap the original mentions. To count transactions, group by source and entry within a single view.

Run from the repository root with Python 3.11 or later.

```python
import gzip
import json

with gzip.open("names/release/girsu-names.jsonl.gz") as stream:
    for row in map(json.loads, stream):
        if row["source"] == "P205120" and row["normalized"] == "LuNinŋirsukak":
            print(row["owner"], row["raw"], row["accounting"])
```

The two occurrences have different roles in the same five entries. Only the recipient has a parent in relation rel1.

## Search both views

Run from the root of this checkout. The [download script](download.py) fetches
the two search databases from the [GitHub release](https://github.com/caiusdfolkerts/girsu/releases/tag/names-v1.0.0).
It verifies every part and the assembled archives in the directory above the
checkout. Rerun it to resume. After verification you can discard the numbered
parts. The script also works offline with all the downloaded parts in place.

```sh
python3 names/release/download.py
gzip -dk ../girsu-names.sqlite3.gz ../girsu-name-sources.sqlite3.gz
python3 -m names --lexical ../girsu-name-sources.sqlite3 --db ../girsu-names.sqlite3 search --source P205120 --name LuNinŋirsukak
python3 -m names --lexical ../girsu-name-sources.sqlite3 --db ../girsu-names.sqlite3 search --name 'House of Ur-DUN' --status all --count
```

Use the [search and rebuild guide](../../docs/NAMES.md) for spelling variants, roles, reference filters and inspection. The optional [publication concordance](girsu-publications.tsv.gz) is a separate comparison file derived from Niek Veldhuis’s Ur III Name Authority, CC BY-SA 4.0. Keep the [attribution and changes](../validation/CONCORDANCE.md) with the file. Pass `--lists names/release/girsu-publications.tsv.gz` before the search command.

## Coverage of Girsu mentions

| Category | All | Supported | Whole proper names | Lexical descriptions | Ordered words |
|---|---:|---:|---:|---:|---:|
| Personal | 107,934 | 81,339 | 81,339 | 0 | 0 |
| Geographical | 16,137 | 10,955 | 8,163 | 651 | 2,141 |
| Institutional | 5,818 | 4,119 | 390 | 938 | 2,791 |
| Divine | 3,678 | 2,437 | 2,437 | 0 | 0 |

See [coverage by method](coverage.tsv), [validation results](validation.json) and [checks and limitations](../validation/README.md). Of the personal labels, 20,681 retain periods. Only a whole name supplies a proper-name class for the complete expression. For the House of Ur-DUN, 16 of 20 appendix expressions have supported sequences and four remain open. See [institutional evidence](../../docs/NAME_INSTITUTIONS.md).

## Reproduce the build

The data were generated at `2305810` with vocabulary revision `36b3ef1` on corpus `f22104f`. The release commit adds this packaging, guide and repository manifest. The ordinary vocabulary database is optional for rebuilding. The matching names source database adds 328 reviewed edition links.

The release includes `resources.zip` with eight pinned input archives. Extract it in the parent directory and leave the inner ZIPs intact. After the search setup above, run these commands to obtain and verify all optional files. Allow space for the parts, assembled files and unpacked databases.

```sh
python3 names/release/download.py --all
(cd .. && shasum -a 256 -c "$OLDPWD/names/release/SHA256SUMS")
gzip -dk ../girsu-lexical.sqlite3.gz
unzip ../resources.zip -d ..
(cd .. && shasum -a 256 -c "$OLDPWD/names/release/unpacked.sha256")
python3 girsu.py verify
```

The optional names-only patch applies to `36b3ef1` and contains the implementation, tests and guides. The release branch already contains them.

Retain the [corpus provenance](../../docs/PROVENANCE.md), [ORACC, ePSD2 and MTAAC credits](../../lexical/SOURCES.md), [edition notes](../../docs/NAME_EDITIONS.md) and [publication credits](../../docs/NAME_PASSAGES.md). Source-specific terms apply. Some independent reference checks require additional publications described in the guides.
