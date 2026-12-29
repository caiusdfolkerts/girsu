# Validation

Release 1.2.0 contains 18,747 current records and three archival selections. The [validation report](../data/VALIDATION.json) gives the exact populations and results for this package. The checks establish reproducibility and evidence binding. They cannot establish that every interpretation is correct.

## Checking a downloaded release

Run these commands from the repository root with Python 3.11 or later.

```sh
python3 girsu.py verify
python3 -m venv ../girsu-env
. ../girsu-env/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests
python3 -m maintenance.release verify --jobs 3
```

The standard-library reader checks the files against `MANIFEST.json`. Compare its SHA-256 with the independently supplied digest to identify a specific package. Maintenance needs the pinned schema dependency. With that installed, verification and rebuilding both run offline. Use a single worker on memory-constrained machines by omitting `--jobs 3`.

The [release verifier](../maintenance/release.py) recalculates the reports and compares their bytes with the shipped copies. It checks index positions and partition counts, source and witness bindings, review records, selection chains, graph data and materialized defaults. It also checks that the coverage, review and graph populations reconcile. Verification leaves the release files in place.

## Rebuilding and maintaining a copy

Build into a new directory outside the checkout. The command carries forward the evidence, historical versions and decisions, recomputes the derived tables, runs the checks and creates a new manifest. An unchanged build with the same compression behavior should reproduce the original manifest byte for byte. The candidate was built with CPython 3.12.6 and zlib 1.2.12. Different DEFLATE implementations can encode the same uncompressed data differently.

```sh
python3 -m maintenance.release rebuild --output ../girsu-rebuilt --jobs 3
cmp MANIFEST.json ../girsu-rebuilt/MANIFEST.json
```

For a reviewed correction, add `--changes /path/to/changes` to the rebuild command. Supply these three inputs in that directory.

| Path | Content |
| --- | --- |
| `versions/<sha256>.json` | Exact canonical bytes of each new proposal, including returned attempts. The file stem is their SHA-256. A successor identifies the selected predecessor and its bound witness. |
| `decisions.jsonl` | One explicit [review](REVIEW.md) per line with `reviewer`, `source_id`, `version_hash`, `verdict`, `checks`, `assessment` and `findings`. See [the decision checks](../maintenance/review.py). |
| `selections.jsonl` | One approved choice per line with `source_id`, `version_hash`, `author` and `reason`, in application order. An empty file leaves all proposals in history. |

The [selection rules](../maintenance/selection.py) require a separate assessment and validate the predecessor. A returned or blocked draft cannot replace a current record by numerical version order. The original source population, exclusions and evidence minima are pinned. A future change to that population requires an explicit revision to the inventories and tests. Inspect both evidence and default, rerun the tests on the new tree and review its changes before adoption.

A new reviewer can return an earlier research version for correction. Keep its original approvals and the later finding in the review table. Replay requires the original selection and its approving decisions in the fixed intake, followed by a separately assessed research replacement on the same chain. An encoding change alone leaves the finding open. Each new selection still requires agreement among its independent reviewers.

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

The [additional inspection evidence](../maintenance/evidence/closeout/README.md#reproduction) has a separate replay against an earlier checkout in the same Git history. It recovers the draws, cited fields, prior defaults and correction decisions for the versions actually read. The release verifier itself needs only the supplied files.

Tests exercise specific reader and maintenance rules, including held fields, repeated witnesses, source-local links and integrity failures. The counts in the validation report describe checks and records. They give no estimate of the scientific error rate. The release makes no claim of new human review, global identity resolution, normalized chronology or a cross-document economic total.
