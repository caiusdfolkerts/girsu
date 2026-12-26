# Rebuilding the research default

The historical build is described in [the policy at 5c9b564](https://github.com/caiusdfolkerts/girsu/blob/5c9b564/docs/DEFAULT_POLICY.md) and [the validation report](VALIDATION.md). Its private materializer is absent from the published repository. [The maintenance implementation](../maintenance/defaults.py) reconstructs the observed decision rules and row format from the public canonical evidence, original witnesses and released outcomes.

Run these commands from the repository root with Python 3.11 or later.

```sh
python3 -m maintenance.defaults
python3 -m unittest discover -s tests -p test_defaults.py
```

The first command streams the canonical records, resolves each original by its bound digest, builds each default independently and compares a canonical JSON digest of the **entire row** with the corresponding stored row. This includes every field, branch, diagnostic, dependency, count and hash. It checks the policy fingerprint, default index positions, partition hashes, duplicate and missing records, and current and archival populations. The output count includes all archived versions. The second command exercises individual cases and changed inputs.

## One changed record

```python
import json
from girsu import Graph
from maintenance.defaults import materialize

graph = Graph()
envelope = graph.record_envelope("P102673", current_only=False)
witness = graph._source_original(json.loads(envelope["record_json"]))
row = materialize(envelope, witness)
```

For a successor, supply the validated `records` envelope with the exact new `record_json`, its UTF-8 SHA-256 as `version_hash`, `source_id`, `current` and `original_hash`. Pass the bound original bytes. The function checks the raw version, source identity, original hash and length before evaluating any choice. It returns a detached default envelope. The caller handles partitioning, source indexing, publication and review.

## Decisions and evidence

Targets resolve through local IDs and relative field pointers. A structured option set gets a branch annotation. A separate ambiguous qualification with no recognized branch gets a scoped annotation. The bounded prose retention rule for the administrator title also creates a branch, with its narrower target. `coverage.selected` counts typed selections only. The coverage field records no claim of semantic completeness.

The reconstruction recognizes specific affirmative assertion forms for retained titles, a corrected numeral, literal name restorations and a bounded place-name instruction. It tests numeric assignments against the exact term-owned token and its original offsets, and checks a linked count vector against that operand. For the joint schedule in P102673 it rechecks the premise choices, complete membership, distinct leaves, signed count expressions and exact sum. The written comparator supplies no restoration. Unrecognized or conflicting sets are held. One option alone never establishes a preference.

The default replaces structured alternatives with pointers to the exact canonical version, then applies complete supported assignments and nulls held targets. The original qualification and reasoning remain available. Changes to expression inputs and dependent recipe results carry explicit diagnostics. P110248 illustrates an unresolved recipe. P102673 retains the independently supported 177 schedule, the written 217 and the discrepancy of 20.

The materializer captures recipe operands and their supporting references before applying branch decisions. This retains the canonical operand IDs for diagnostics even when a membership list becomes null. It processes expression changes first and follows the recipe dependencies independently of entry order. Changes to membership, a linked rate population or time basis, or a repeated-representation relation can invalidate the affected calculation and its downstream results. When the bounded proof cannot establish a changed result, the default holds the derived cache. A joint count selection also requires its premise choices and membership to remain supported.

## Historical identifiers and scope

The historical implementation did not publish the preimage format for `choice_sha256`. The 27 original identifiers are retained as opaque compatibility bindings. The lookup key is the canonical SHA-256 digest of a JSON object with `canonical_record_sha256` and `decision`, the complete independently reconstructed selected annotation with `choice_sha256` set to null. The lookup occurs **after selection** and cannot supply a choice, an assignment or evidence. If that exact key is absent, the new choice identifier is the key itself. The public policy fingerprint identifies the historical rules. The separately versioned maintenance code documents this reconstruction.

Agreement on the released population establishes row-level reproducibility for those inputs. The limited grammar reflects the observed positive forms. It cannot establish how the unavailable implementation would classify every unseen wording, quantity or dependency. Inspect new selections and changed holds alongside the original evidence and any successor review.
