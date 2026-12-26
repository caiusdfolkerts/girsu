# Girsu chronology

[P361899](https://cdli.earth/artifacts/361899) refers to Šulgi 39 on line 11 and closes in Amar-Suen 1 on line 14. A search for the reference returns four accounting entries. A search for entries dated to an action in either year returns none. The roles come from Girsu's explicit links.

The index adds relative Ur III coordinates to the [default research reading](../docs/DATA_DICTIONARY.md). The corpus, its historical graphs and its policy for disputed readings remain unchanged. [Coverage and checks](REPORT.md) · [Year names](refs/YEAR_NAMES.md) · [Months](../docs/MONTHS.md) · [Catalogue sources and notation](SOURCES.md)

## Run from the repository root

Use Python 3.11 or later with SQLite. The build uses the standard library and the included reference files. No service, credentials or network connection is required.

```sh
python3 -m chronology build
python3 -m chronology verify
python3 -m chronology report
python3 -m unittest discover -s tests
```

The default file is `chronology/index.sqlite`. Each command also accepts `--db PATH` after the command name. With an already built matching database, start at `verify` or run a query directly.

```sh
python3 -m chronology query entries --source-id P361899 --role reference_date --ruler SH --year 39
python3 -m chronology query sources --role service_period --via start --calendar Girsu --month 2
python3 -m chronology inspect P361899 /document/dates/1
python3 -m chronology query dates --calendar Girsu --month 11 --intercalary --limit 3
python3 -m chronology query sources --start SH46 --end AS02 --role document_date --certainty definite
python3 -m chronology query dates --source-id P133462 --year-basis edition
python3 -m chronology query attributed --source-id P204239 --authority oracc
python3 -m chronology query attributed --source-id P205328 --authority cdli_2026 --scope referenced
python3 -m chronology query attributed --source-id P361899 --authority oracc_extra
python3 -m chronology query attributed --original-id P518044 --match-by publication
```

Each query prints one JSON value per line. See `python3 -m chronology query --help` for filters. The Python interface accepts the same names with underscores.

## Query and inspect

```python
from chronology import Chronology, compare, year_difference

with Chronology() as index:
    reference, = index.dates(source_id="P361899", role="reference_date")
    closing, = index.dates(source_id="P361899", role="document_date")
    assert compare(reference, closing) == -1
    assert year_difference("SH39", "AS01") == 10

    rows = list(index.entries(source_id="P361899", role="reference_date"))
    assert len(rows) == 4
    row = rows[0]
    entry = index.inspect(row["source_id"], row["pointer"], version_hash=row["version_hash"])
    witness = index.inspect("P361899", reference["pointer"], version_hash=reference["version_hash"])
    print(witness["anchors"], entry["value"])

    options, = index.dates(source_id="P128474")
    assert {(r["ruler"], r["year"], r["month"]) for r in options["readings"]} == {
        ("SH", 38, 10), ("SS", 5, 11)
    }
    assert not list(index.dates(source_id="P128474", ruler="SS", month=10))
```

| Method | Unit of one result |
| --- | --- |
| `dates(**filters)` | One temporal object, with its raw default, issues and matching readings |
| `sources(**filters)` | One source ID |
| `entries(**filters)` | One matching entry handle, including source, version and JSON pointer |
| `attachments(source_id, **filters)` | One link, including a held role or null target |
| `attributed(scope="origin", **filters)` | One source with its matching external assignments and catalogue rows |
| `catalogues(source_id)` | All original catalogue rows, including empty dates |
| `inspect(source_id, pointer, version_hash=…)` | Default value, canonical evidence, qualifications, branches, reasons and direct anchor texts |
| `orderings(source_id)` | One source-local comparison with premise IDs, qualification and any exact offset |
| `interval(source_id, date_id)` | Both endpoints where available and any supported gap |

Filters combine on **one reading of one object** and, where requested, one link. Values match exactly. In Python, an explicit `None` selects a null field. Omitting a filter imposes no condition.

* `ruler` uses UN, SH, AS, SS or IS. `year` is an integer. The inclusive `start` and `end` filters take labels such as `SH48` and `AS02`. Unplaced names have no position. `year_number` and `month_number` search the upstream numerical fields.
* Search the adopted wording with `year_formula` and `month_name`. The concordance provides `standard_formula`, `year_rule` and `standard_month`. Use `calendar`, `month`, `intercalary` and `day` together when appropriate. Girsu XI and XI inserted share number 11. Use `intercalary=False` for the ordinary slot. An unknown insertion status matches neither boolean.
* `year_basis="formula"` restricts the search to the adopted wording. `edition` uses a [reviewed passage](refs/year_editions.tsv) of a second edition, either for an unmatched formula or where the two editions differ (P110080). `relative` uses an explicit year displacement from a dated base. Both of the latter are possible. The `year_source` field identifies the supporting reference. Search for catalogue codes separately with `attributed`.
* `kind` distinguishes calendar, duration, interval and relative objects. `role` takes document_date, entry_date, reference_date, due_date, service_period or duration. `entry_id` and `date_id` are source-local. Inspect a duration's `measurement_pointer` for the native quantity. Inspect an attachment's pointer to see why it applies.
* Entry searches and role filters use **direct links** by default. In `dates`, `entries` and `sources`, use `via="start"` or `via="end"` to search an attached interval by a boundary, or `via="base"` for the base of an attached relative date. The role and optional `via_id` describe the attached object. The date filters and returned readings describe its endpoint or base. Match certainty includes every step. Follow the link in reverse with `start_ref`, `end_ref` or `base_ref`.
* `precision` lists aligned components, for example `year+month`, `day`, `ruler` or `none`. Use `year_status` and `month_status` for individual components. The statuses are established, possible, unresolved, unplaced (years only), or null for an absent component. `evidence_kind`, `evidence_formula` and `evidence_day` search the canonical values explicitly, including held fields.
* `certainty` is definite, possible or unresolved. Definite means unqualified at the stated precision under these rules. An interval can have definite boundaries without a known duration. An externally disputed reading can be definite in the text. A role or entry filter also tests the link. Each reading exposes both its own `certainty` and the strongest matching `match_certainty`. Inspect the unfiltered object to see all alternatives.
* `attributed` accepts `authority` (bdtns, cdli, cdli_2026, oracc, oracc_extra), `external_id`, `provenience`, `source_id`, ruler, year, range, month, intercalary and day. The default scope is origin. Other scopes are alternative, referenced, start, end, unsplit period and equivalence. In Python `scope=None` searches all. Use `raw` for the individual assignment string in that scope and `date` for the full origin field of the catalogue row.
* Use `scope="referenced"` or `scope="alternative"` with `authority="cdli_2026"`. This export has no origin column. For P205328 it lists SS03 V 11 under Dates Referenced. The older `cdli` snapshot gives SS02 V 11 in both the origin and reference fields. Each assignment retains its own flags.
* `match_by="direct"` selects only the same P-number. The origin search also includes [links through publications and identifiers](SOURCES.md) by default. Search `match_by="publication"` or `match_by="identifier"` to isolate them. Inspect `original_id` and `link_ref` for the earlier P-number field and the basis of the link. Historical equations of P-numbers require `scope="equivalence"`. No external assignment creates an entry link.

Count entries with one `entries` call. For several calls, union the keys `(source_id, version_hash, entry_id)`. A single entry can have both clear and qualified links. The result sets for those filters can overlap. An expanded join of readings, attachments and amounts can multiply a posting. See the [schema](schema.sql).

P130358 assigns 306 entries to a service period from II to X. Neither boundary has a direct posting link. These queries retrieve the same 306 handles without implying when the services occurred within that period.

```python
from chronology import Chronology

with Chronology() as index:
    period = dict(source_id="P130358", role="service_period")
    start = list(index.entries(**period, via="start", month=2))
    end = list(index.entries(**period, via="end", month=10))
    assert start == end and len(start) == 306
    assert not list(index.entries(**period, month=2))
```

For a catalogue-selected sample, use the matching source IDs to retrieve the explicit accounting links of interest. For example, P204239 is catalogued under IS01 in ePSD2. Its closing formula still returns AS01.

```python
from chronology import Chronology

with Chronology() as index:
    sample = index.attributed(source_id="P204239", authority="oracc", ruler="IS", year=1)
    for source in sample:
        sid = source["source_id"]
        closing, = index.dates(source_id=sid, role="document_date")
        assert closing["readings"][0]["ruler"] == "AS"
        assert list(index.entries(source_id=sid, role="document_date"))
```

## What arithmetic means

The ruler codes are UN (Ur-Namma), SH (Šulgi), AS (Amar-Suen), SS (Šū-Suen) and IS (Ibbi-Suen). Their respective first years occupy positions 1, 19, 67, 76 and 85. The one-based sequence follows [Sumerian Networks III](https://niekveldhuis.github.io/sumnet/PartIII-HarmonizingYearNameFormulaeandProcessingDates.html). `compare` returns −1, 0, 1 or `None` for insufficient evidence. It compares unique unqualified labels. Equality means the same coordinates and precision. Within a year, comparison below year precision requires a common calendar and known slots. `year_difference` subtracts positions.

An interval asserts start ≤ end. Strict before/after statements, same-unit differences from a common base and their proofs remain local to the source version. A gap is a signed coordinate difference with its basis and qualification. No result supplies an inclusive count, assumed month length, automatic rollover or modern date.

## Refresh and verify

Run `build` after replacing the upstream snapshot with a valid new release. It enumerates the selected records afresh, including corrections and withdrawals. Version-bound context rules lapse on a changed record. New IDs still receive textual matching even if absent from the external extracts. Restart long-running Python sessions after code or reference changes. The builder checks bindings, writes a temporary database alongside the target and replaces only a chronology database after success.

When reusing saved date or entry handles, pass their `version_hash` to `inspect` (CLI `--version-hash`). It rejects a pointer from an older version of the source. Omitting the version requests the pointer in the selected record.

Ordinary queries exclude archival records. Use `Chronology(include_archival=True)` explicitly. The report always counts the current population. `verify` checks the [release pin](release.json), file integrity, row digest, all source objects and associations, and historical deductions. For a changed release run `verify --current` and review the new report before repinning. The pinned upstream README has a documented checksum discrepancy. Only that exact README and manifest pair is recognized.

The optional `python3 -m chronology.extract DOWNLOADS OUTPUT` rebuilds the five direct extracts and `linked.csv.gz` from the exact downloads listed in [catalogues.py](catalogues.py). See [source acknowledgements, file preparation and use conditions](SOURCES.md). Use a separate output directory and compare the entire set before updating any reference data.
