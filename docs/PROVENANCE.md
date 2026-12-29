# Provenance

Release 1.2.0 contains 18,747 current canonical records and three archival selections. Each selected version has a bound ATF witness and a separately hashed research default. The release runs offline. Historical paths and identifiers describe the evidence trail.

The catalogue contains 30,256 IDs from the Girsu site group. The 19,208 registered textual sources have ATF. The other 11,048 are catalogue-only. The [coverage inventory](COVERAGE.md) explains the 338 additions since baseline `f22104f` and the 461 registered sources still without a current pointer. The three archival selections belong to the latter group.

## Version and selection

“Current” means that both source ID and version hash match the current pointer. The reader uses that version by default. Use `Graph.record(source_id, current_only=False)` or CLI `--archival` to include archival selections. A later revision number or a saved proposal alone confers no selection.

The UTF-8 bytes of `record_json` hash to `version_hash`. Use `Graph.evidence_record_bytes` for these bytes and `Graph.record_bytes` for the working default. The default has its own `default_record_sha256` and policy fingerprint. [Default reconstruction](DEFAULTS.md) explains its relationship to the original evidence.

A changed source ledger records ordered steps, the predecessor hash, attribution and reasons under `maintenance`. The prior fields preserve the baseline workflow state. A successor receives the state `release_selected` without inheriting the predecessor's decision, delivery, audit or scientific admission. The [selection checker](../maintenance/selection.py) verifies the exact chain, historical recovery, fresh assessment or reproducible encoding transformation as applicable.

The `data/history` table retains superseded records, recovered versions and submitted attempts, including drafts without a current pointer. It is a partial historical archive. `Graph.predecessor_link` distinguishes a retained predecessor from one outside the export. For exact historical lookup, use `Graph.resolve_record_pointer(version_hash, pointer, source_id, include_history=True)`. The ordinary resolver limits its search to selected versions. Neither method substitutes another head.

## Baseline evidence

At `f22104f`, the selected export contained 18,412 records, including 18,409 current and three archival. The current population comprised 15,934 canonical non-graph selections and 2,475 scientific admissions. The 2,553 historical admission rows cover 2,552 distinct versions. Of the 78 rows inactive at baseline, two cite the same version of P203432 under different bindings. The [provenance checker](../maintenance/provenance.py) reconstructs the baseline selections and ledger fields and compares their logical digests with the [saved baseline evidence](../maintenance/evidence/baseline/).

The original export omitted specified leases, tokens and capture locations. Some historical artifacts still identify their original filesystem locations. Those paths are provenance labels. Use the record hash and the packaged witness for local lookup. [The projection log](../data/PROJECTION_CHANGES.jsonl.gz) records paths and hashes. The original ledger digest refers to the bytes before projection. Duplicate transport payloads are represented by their hashes and byte counts where omitted. The maintenance check also verifies saved finalization data and the omission of duplicated local receipt bytes containing a workflow token.

## Original-text witnesses

The baseline supplied 38,046 rows, comprising 19,208 registered witnesses, 18,835 canonical witnesses and three historical archival acceptance witnesses. Among the canonical and registered pairs, 17,969 were byte-identical. The other 866 shared the same whitespace-token sequence. Their physical line coordinates can differ.

To retrieve the witness used by a record, read `record['document']['source_version']['sha256']`, enumerate `Graph.rows('originals', source_id)`, and choose the row with that SHA. Then call `Graph.original(source_id, kind)` for its kind. The `original` command defaults to the registered witness for convenience; that is not necessarily the witness cited by the canonical record.

## Review and retained dispositions

The [review history](REVIEW.md) distinguishes earlier decisions, fresh model assessments, unresolved evidence gaps and later technical changes. Match the exact assessed version to the selected version. A technical successor can follow a reviewed version without itself receiving a fresh interpretation review. The [disposition checker](../maintenance/assessments.py) records this distinction and checks the scope of any remaining evidence block. No new human review is claimed.

The following counts describe the upstream snapshot. It recorded 16,610 current accepted decisions and the same number of deliveries, of which 11,512 were handed off, 5,021 ready and 77 revoked. The separate authorization for 623 author self-checks applied only to that cohort. The audit inventory recorded 2,532 paused-unverified, 47 cleared and six unverified sources. These categories overlap. Their historical counts do not measure present review coverage.

Thirteen recovery-hold entries retain their histories. Ten have explicit resolution records bound to the current accepted version and decision. The other three—`P112859`, `P112877`, and `P116040`—retain older held hashes that differ from their accepted scientific heads at baseline, without a separate recovery-hold-resolution entry in those ledger fields. They should not be described either as automatically excluded or as explicitly cleared.

The 91 reconstruction-origin records retain missing-history and recovery lineage. Their current canonical payloads and exact saved originals are present. They are not 91 missing records, and their history must not be recast as an independently reviewed original extraction. Broader recovery-link entries likewise record provenance rather than additional documents.

The single explicit documentary alias, `P142584→P500235`, is marked documentary-only with `identity_merge=0`. It neither adds a duplicate scientific record nor establishes a historical identity union.

## Evidence graph

The upstream graph export corrected 91,835 schema-kind labels using the exact version, pointer and previous label. Release 1.2.0 builds the graph layers from selected canonical evidence. The [graph certificate](../data/graph/certificate.json) reports current populations and pointer checks. The ordinary reader uses the materialized default. Candidate nodes, derived accounting results and convention links remain distinguishable from adopted source-local statements.

`Graph.citation_links` distinguishes an exact selected target from a citation with no selected payload or a different original version. `Graph.original_witness_links` checks the cited witness independently. The unresolved table indexes the affected citations rather than adding new ones. `Graph.ledger_handle` supplies a portable reference to the source ledger.

## Upstream bindings

The source database was inspected read-only. Source and graph export certificates bind the partitions to the same immutable database. The original release commit identifies the source release; it does not assert that this repository contains that Git commit.

The binding identifiers are:

```text
Source database SHA-256:
b02f70a3c3c01bfe96428e04ce674f19e21dbb620a463dd699034915c644205c

Source database bytes:
2,281,283,584

Original source release commit:
00e8cbe58e49885ad363581459eb1ce03844426e

Original source release tree:
c01ada22c99bbaf29dbb0e8c8cebb821e809adec

Original source release manifest SHA-256:
bf9a2f78da0d6fa073d6e83f33b62ad3bc42e5b830e78b145e76c6d37c53f158
```

The [source certificate](../data/SOURCE_CERTIFICATE.json) gives release counts, coverage and selection changes. The [validation report](../data/VALIDATION.json) includes review dispositions, mechanical checks and graph reconciliation. [Validation](VALIDATION.md) describes reproduction. The [schema](schema/) supplies the structural and semantic contracts. Source-local occurrences and coreference do not establish global identity.
