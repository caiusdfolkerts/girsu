# Validating a V1 evidence record

Use the canonical evidence and its exact original witness. A projected default can contain deliberate nulls and suppressed links. Applying the authoring rules to that projection would give misleading results.

Install the maintenance dependency with `python3 -m pip install -r requirements.txt`. The reader itself uses the standard library. Run the following in the repository root.

```python
from girsu import Graph
from maintenance.storage import canonical
from maintenance.validator import validate

graph = Graph()
record = canonical(graph.evidence_record_bytes("P100877"))
original = graph._source_original(record)
witnesses = {
    (s["source_id"], s["source_version"]["sha256"]):
        graph._source_original({"document": s})
    for s in record.get("supporting_sources", [])
}
errors = validate(record, original, witnesses=witnesses)
if errors:
    raise ValueError(errors)
```

`validate` returns a sorted list of distinct diagnostics. An empty list means the mechanical checks passed. Invalid prerequisites such as malformed structure, ambiguous IDs and missing witnesses stop checks that would depend on them. After a repair, validate the entire successor again.

For a proposed revision supply `predecessor=raw`, where `raw` is the predecessor's complete canonical byte sequence including its final LF. The validator checks the byte count, SHA-256, canonical encoding, source ID and revision. If those bytes are unavailable for a historical record, only source and revision continuity can be checked here. Availability must be recorded separately. A version number alone grants no authority.

## What the checks cover

The [V1 conventions](schema/SPECIFICATION_INDEX_V1.md), [structural schema](schema/SOURCE_RECORD_SCHEMA_V1.proposed.json), [semantic rules](schema/SOURCE_RECORD_SCHEMA_SEMANTIC_RULES_V1.md) and [operating refinements](schema/SOURCE_RECORD_RUNTIME_REFINEMENTS_V1.md) control the representation. The implementation adapts the recovered October V1 `pipeline/records.py` (SHA-256 `d2639180ba4a65ed72d01abb8514eb8f4d66f5c3787fb63502be36384b35d1d7`). It uses the shipped schema, including the later documentary correspondence extension. It needs no production paths, queue or service.

| Check | Evidence or invariant |
| --- | --- |
| Source | Strict UTF-8, source header, witness byte count and hash, physical line and token bounds, ordered spans, strict Unicode substrings, physical part ranges and containment |
| Identity and references | Global local-ID uniqueness, typed endpoints, symmetric ordering, direct attachment uniqueness, entry scope of on-behalf-of relations, cycles in parts, groups and temporal dependencies |
| Qualifications | Existing object-field targets, immutable transcription fields, material nulls, examined losses, notation at reading marks, evidence and reasoning references, regenerated uncertainty list |
| Lexical fields | Literal mentions, conservative searchable form or targeted qualification, exact percent-encoded item and attribute designations, explicit support for inferred items |
| Quantities | [Accounting checks](../maintenance/accounts.py) for exact arithmetic, standard identities, expressions, recipes, memberships, dependencies and repeated representations |
| Options | [Candidate checks](../maintenance/alternatives.py) on a detached record for each complete assignment bundle |

Canonical serialization is checked before interpreting bytes. Original and supporting evidence occupy separate reference domains. A supporting witness must resolve by both source ID and SHA-256 even if there is another version under the same ID.

## Distinctions preserved during validation

* P203680 and P316507 retain more than one decomposition of a written recap. A membership can sit on a separate holder entry and target the recap measurement. The validator checks the actual target rather than assuming physical nesting always expresses ownership.
* P316631 uses an amount with dimension `time` as a rate basis. A calendar duration's own `measurement_ref` must resolve to a measurement whose function is `duration`.
* Direct lexical attributes must regenerate from the selected descriptor. A qualified elliptical material reading can instead cite an exact supporting attestation. P205978 and P205985 cite `gi-zi` in bound external parallels. P318580 cites local `siki` for two items without written designations. A well-supported claim must target the precise material value and its linked comparison must actually contain the native token. The check cannot adjudicate the analogy.
* Editorial loss indicators include whole ATF directives such as `$ (legend broken)` and inline `($ traces $)`. The word “broken” in prose and a blank space do not by themselves establish unreadability.
* Numeral checks preserve the difference between a numerical multiplier and a written native unit. A written `1(szargal){gal}` supplies coefficient one when the unit itself is `atf:szargal`. As a numeral sign it contributes 216000. A bare terminal `-gal2` requires a qualified reading where its function is unclear. Compare P105290 and P114483.

Run `python3 -m unittest discover -s tests -p 'test_validator*.py'` with the maintenance dependency installed. The tests mutate small records to check rejection paths without changing stored evidence.

No structural or arithmetic pass establishes that the author read every clause, selected the right semantic role, or supplied every needed inference. An exact label can still be attached to the wrong entity. Assess those questions against the original and the full record, and retain the independent review history.
