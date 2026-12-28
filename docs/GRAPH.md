# Evidence graph maintenance

The canonical record supplies every source-local assertion. The registry supplies the current pointer and authority metadata. Rebuilding the graph never changes either input, selects a candidate, or adds historical identity. The working default remains a separate projection.

Install the repository maintenance dependencies, then run from the repository root.

```sh
python -m maintenance.graph
python -m unittest discover -s tests -p test_graph.py
```

The first command streams the released records and checks each stored graph row against a fresh reconstruction. It checks row order, count, content and logical accounting digests. The reader verifies recorded partition hashes and indexed source/version bindings. The storage verifier checks the complete physical index. The second command exercises representative source-local connectivity, candidate contexts, chronology, exact count bounds, proof locators and stable vocabulary identifiers.

## Rebuild interface

```python
from girsu import Graph
from maintenance.graph import rebuild

baseline = Graph(previous_release)
build = rebuild(
    new_record_rows,
    new_source_rows,
    hubs=baseline.rows("shared_hubs"),
    hub_max=prior_hub_high_water_mark,
)
for dataset in build:
    write_dataset(dataset, build[dataset])
```

Supply one selected record envelope per source, including explicit archival selections, and the corresponding source registry rows. The build retains the canonical JSON strings for stable ordering. Large graph rows are generated one record at a time. Keep existing record numbers, allocate new numbers above the previous maximum and retain the high-water mark returned by `build.hub_max`. Shared hub IDs are opaque and allocated once per distinct admitted feature key. Reusing the prior catalogue preserves existing IDs. Only keys occurring in more than one selected record survive. Earlier single-record occurrences can therefore gain or lose incidences after an unrelated correction.

`connected(record_row, source_row)` builds one local evidence graph. `index_binding(dataset, row)` supplies the exact source and version columns for the physical index. A change to a source version also requires regeneration of cross-record links, vocabulary incidences, conditional deductions and all affected proof metadata.

## Local and documentary evidence

The connected graph traverses object keys in sorted order and arrays in numeric order. ID-bearing objects precede anonymous objects. Containment follows child node order. References follow the order of the field pointers. Every endpoint resolves through a source-local ID, with typed edges for evidence, document structure, qualifications, reasoning, scope and encoded endpoints. Object kinds follow schema paths and discriminants, including relation values, rates and candidate assignments.

A joint option carries its own layer. A proposed scope link uses `reference:scope:value` in the candidate layer. Candidate vocabulary incidences carry the precise assignment and field target. This includes native attribute values proposed on an item. A key shared by two records may come entirely from proposed readings. Record and incidence counts include proposals. Check the assignment metadata before counting adopted occurrences. A nested membership creates a convention edge with its applicable qualifications. Supporting-source citations join only an exact selected witness. A documentary bridge requires the same source version and ordered spans. Missing or differently bound heads remain explicit unresolved citations. No bridge establishes event equivalence.

The temporal network retains exact links and reports unresolved bases or boundaries. It records transitive order and differences between same-unit offsets from a shared date. It assumes no calendar identity, conversion or absolute epoch. Alternative sets preserve every listed option. Linked sets share an exact field target. Unequal simultaneous values at that field exclude the corresponding pair. Enumeration is withheld for nonexhaustive sets and capped at 100,000 listed worlds. The resulting constraints never promote a branch into the canonical record.

## Accounting and proof bindings

Account entries include qualifications targeting the entry, its measurements and the actions, items and links shown in the row. Read their exact targets. One qualification may concern several fields or appear in several rows. Follow a link separately to inspect qualifications on the referenced mention, date or purpose.

Account edges preserve memberships, explicit recipes and repeated representations. Complete membership allows a component equation. Partial membership retains a subtotal or signed residual without asserting a missing allocation. Derivations use native units and exact rational arithmetic. A formal signed vector does not establish a physical amount. Conditional conclusions retain the source version, target, scope, premises and qualifications. No metrological conversion or cross-document addition is assumed.

The linear systems reduce linked equations over rational coefficients and retain each row's linear combination of original assertions. Count bounds use explicit nonnegative domains and a sign-aware proof chain. Recorded contradictions remain diagnostics. Every proof points to one inference in the account or linear-system stream, with a one-based JSONL line and an exact pointer. The partition index uses zero-based `original_line`.

For regenerated accounting datasets, `build.artifacts` supplies the names, hashes and byte counts after the account stream is consumed. The logical artifacts are `accounting/accounts.jsonl` and `accounting/linear_systems.jsonl`. Each digest covers the concatenated UTF-8 compact, sorted-key JSON rows with an LF after every row, before partition compression. Rebuilds can preserve historical `.jsonl.gz` locators by supplying `artifacts` only for unchanged streams. Those historical digests describe the upstream compressed artifacts, so the prior manifest and exact row comparison establish their provenance.

The original graph builder was unavailable. The reconstruction was calibrated against the released records and evidence rows. Shared identifiers and historical artifact names are imported as release metadata. Graph consistency is a mechanical check on the encoded interpretation. It does not adjudicate source readings or confer review credit.
