# Validation

Release 1.2.0 contains 18,747 current records and three archival selections. The [validation report](../data/VALIDATION.json) gives the exact populations and results for this package. The checks establish reproducibility and evidence binding. They cannot establish that every interpretation is correct.

## Checking a downloaded release

Run these commands from the repository root with Python 3.11 or later.

```sh
python3 girsu.py verify
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests
python3 -m maintenance.release verify
```

The portable reader uses the standard library. Its `verify` command checks the files against `MANIFEST.json`. Compare the manifest's SHA-256 with the published digest when identifying a particular package. The tests and full maintenance verification also require the pinned schema dependency. With that dependency installed the checks run offline, without the original database or private workspace.

The [release verifier](../maintenance/release.py) recalculates the reports and compares their bytes with the shipped copies. It checks index positions and partition counts, source and witness bindings, review records, selection chains, graph data and materialized defaults. It also checks that the coverage, review and graph populations reconcile. Verification leaves the release files in place. The separate `rebuild` command writes to a new directory.

## Evidence and mechanical reports

The [source certificate](../data/SOURCE_CERTIFICATE.json) records the source counts and changes since the baseline. Each selected canonical version resolves to the exact original by source ID, hash and byte length. The same source can have more than one saved witness. [Provenance](PROVENANCE.md) explains how to retrieve the one used for an interpretation.

The [mechanical reports](../data/MECHANICAL_REPORTS.jsonl.gz) cover every selected and retained historical version. Each row binds the record and original hashes, their byte counts, predecessor availability, validator fingerprint and the result. The `mechanical` section of the validation report identifies the runtime files and dependency version. The verifier regenerates the entire report stream. Selected records and assessed versions must pass. Historical attempts can retain diagnostics, which remain attached to those versions.

The [graph certificate](../data/graph/certificate.json) reports graph populations and address checks. The verifier follows canonical pointers, incidence targets, shared links, alternative assignments and accounting proof locators. It also checks documentary citation targets against the cited original. A citation can lack a selected canonical target while retaining the exact original witness.

## Defaults and alternatives

The [default builder](DEFAULTS.md) independently materializes one working record per selection. The verifier checks the entire row, including its content hash, policy fingerprint, branch evidence, dependencies and diagnostics. Ordinary record, field, search and graph operations use that default.

An unsupported choice can leave a field null. The branch and evidence pointers explain the hold. A source qualification without an identified branch can remain a contextual warning. An option's position or a balancing total alone cannot establish preference. The `policy` section of the validation report counts decisions and annotations separately.

The upstream 1.1 export reported 13 encoding defects in eight qualification sets. The [original inventory](../maintenance/evidence/baseline/KNOWN_ENCODING_ISSUES.json) preserves those findings. The [current report](../data/KNOWN_ENCODING_ISSUES.json) locates the retained options by stable ID in their selected versions. The validator checks their corrected encoding. This check does not resolve the underlying readings.

## Reviews and limits

[Review evidence](REVIEW.md) documents the model assessments. The verifier checks their version and witness bindings, reviewer attribution, recorded findings and scope. It distinguishes a directly reviewed head from a later technical successor. An assessed draft can remain blocked by missing evidence. The [coverage inventory](COVERAGE.md) identifies these boundaries.

Tests exercise specific reader and maintenance rules, including held fields, repeated witnesses, source-local links and integrity failures. The counts in the validation report describe checks and records. They give no estimate of the scientific error rate. The release makes no claim of new human review, global identity resolution, normalized chronology or a cross-document economic total.
