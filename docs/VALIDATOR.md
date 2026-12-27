# Validating a V1 evidence record

Use the canonical evidence and its exact original witness. A projected default can contain deliberate nulls and suppressed links. Applying the authoring rules to that projection would give misleading results.

Install the maintenance dependency with `python3 -m pip install -r requirements.txt`. The reader itself uses the standard library. Run the following in the repository root.

```python
from girsu import Graph
from maintenance.storage import canonical
from maintenance.validator import validate
from maintenance.validator import publication

graph = Graph()
record = canonical(graph.evidence_record_bytes("P100877"))
original = graph._source_original(record)
witnesses = {
    (s["source_id"], s["source_version"]["sha256"]):
        graph._source_original({"document": s})
    for s in record.get("supporting_sources", [])
}
errors = validate(record, original, witnesses=witnesses)
if not errors:
    errors.extend(publication.errors(record, original))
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

* A selected item cannot absorb its entire amount as its designation. The [lexical checks](../maintenance/validator/item_words.py) distinguish a numeral inside a noun phrase, grade or vessel size from the measured amount itself.
* Within one entry a bare, unreferenced copy with the same class, native term and designation anchors is a [duplicate](../maintenance/attachments.py). Keep separate occurrences on separate anchors, as at P317042 line 96. Two measurements may use the same word. A single GAN2-gu4 caption does not supply two land items or a separate ox count.
* P203680 and P316507 retain more than one decomposition of a written recap. A membership can sit on a separate holder entry and target the recap measurement. The validator checks the actual target rather than assuming physical nesting always expresses ownership.
* P316631 uses an amount with dimension `time` as a rate basis. A calendar duration's own `measurement_ref` must resolve to a measurement whose function is `duration`.
* The [calendar checks](../maintenance/validator/temporal.py) reject a month or year designation consisting solely of an introductory marker or loss signs, including in an option. A readable fragment can remain. An intact single day ordinal can be checked arithmetically. Intervals and elapsed-day clauses need their own reading.
* A numeral already adopted as an occasion cannot also supply an entity count. The check compares the actual token positions. The suffix `-kam` alone does not determine the reading. P127966 gives repetitions, while the three ordinals of P110098 distinguish occasions.
* For historical replay, `validate` resolves old rate populations that point to mentions or measurements. The [publication checks](../maintenance/validator/publication.py) require a local item or semantic group for every non-null active `population_ref`. The same requirement applies to proposed populations in candidate validation.
* Direct lexical attributes must regenerate from the selected descriptor. A qualified elliptical material reading can instead cite an exact supporting attestation. P205978 and P205985 cite `gi-zi` in bound external parallels. P318580 cites local `siki` for two items without written designations. A well-supported claim must target the precise material value and its linked comparison must actually contain the native token. The check cannot adjudicate the analogy.
* Editorial loss indicators include whole ATF directives such as `$ (legend broken)` and inline `($ traces $)`. The word “broken” in prose and a blank space do not by themselves establish unreadability.
* A stated reference needs evidence beyond lines made entirely of loss signs. The [fragment corrections](../maintenance/evidence/fragments.tsv) identify each inspected input by source, version hash and number of affected predicates. The last column names an entry whose other evidence supplies a surviving caption, or `-` if none does. The original positions, relationships, dates and local assessments survive even when a predicate is omitted.
* Numeral checks preserve the difference between a numerical multiplier and a written native unit. A written `1(szargal){gal}` supplies coefficient one when the unit itself is `atf:szargal`. As a numeral sign it contributes 216000. A bare terminal `-gal2` requires a qualified reading where its function is unclear. Compare P105290 and P114483.

Run `python3 -m unittest discover -s tests -p 'test_validator*.py'` with the maintenance dependency installed. The tests mutate small records to check rejection paths without changing stored evidence.

No structural or arithmetic pass establishes that the author read every clause, selected the right semantic role, or supplied every needed inference. An exact label can still be attached to the wrong entity. Assess those questions against the original and the full record, and retain the independent review history.

## Checking rate populations

The [V1 endpoint repairs](../maintenance/populations.py) apply only to [listed predecessors](../maintenance/evidence/populations.tsv). Each row records a source ID, SHA-256 of the entire canonical record before encoding, repair mode and expected number of affected rates. The `count` mode uses the subject of the personnel count in the same entry. The `mention` mode creates one semantic group per referenced occurrence with that occurrence's evidence and physical part. Rates on the same occurrence share the group. Equal spellings alone never merge occurrences.

The encoding step records each rate ID, field pointer, previous reference and new reference under `edits.populations`. A changed predecessor requires fresh assessment. To check a proposed selection, run `validate` with its exact witnesses and predecessor, then require `list(maintenance.validator.publication.errors(record, original))` to be empty.

## Checking inherited captions

The [quality instructions](../prompts/QUALITY_OUTPUT.md) distinguish source-language phrases from explanatory labels. The release checks each native caption and unclassified attribute term against the assertion’s own evidence. The same check applies after related assignments in each option. It permits editorial reading marks and ordered discontinuous signs. It rejects a fragment inside an unrelated sign. The runtime attribute label `metrological_standard` remains available. The attribute code `gur_lugal` requires the royal designation, including its attested `-ta` form.

The first migration of inherited captions proceeds in three steps.

1. `validator.labels.repair_labels` can recover a separately attested attribute term or a literal native prefix followed entirely by recognizable English descriptors.
2. [Reviewed citations](../maintenance/evidence/captions.tsv) supply missing evidence where a caption governs a later entry or name. Each row gives source ID, local ID, a SHA-256 pin, one-based physical line, first token and exclusive stop (zero-based). The pin covers the source version, assertion and ordered evidence spans as a single JSON array in the release row encoding. A changed assertion or span disables that decision.
3. `validator.native.restore` uses the attested native term or the complete original evidence selection when a gloss cannot be separated safely. It leaves disputed option fields and unsupported royal designations for review. An unattested local attribute code reverts to the V1 unclassified code.

The version ledger retains the earlier wording, exact pointer, replacement and reason alongside the full predecessor. Consult that wording for editorial distinctions and usage cautions. A new interpretation must pass the caption checks before incorporation. Check its meaning and scope independently. The migration cannot determine who or what a phrase governs.

## Checking inherited mention keys

The [identity conventions](schema/IDENTITY_CONVENTIONS_V1.md) distinguish the source literal from the normalized search key. `maintenance.validator.search.search_warnings(record)` returns the paths of search keys with editorial marks, unsupported deletion notation or noncanonical spacing. An alert requests inspection of the reading. It never authorizes a spelling change.

For a proposed successor, `maintenance.validator.search.repair_search(record, original)` checks the evidence against the exact original and normalizes only the previously selected spelling. Every assessment of that key must be well supported and no candidate may assign the key. Its normalized form must agree with the entire selected literal, allowing a final `-ta`, `-sze3` or `-me` only if already separated by the author. An unsegmented occurrence keeps its ending. Deletion or overstrike requires individual review. Preserve the returned changes in version history and validate the successor. The helper leaves source evidence, literal, uncertainty and entity classification untouched.

### Ambiguous spellings

The [qualification conventions](schema/QUALIFICATION_REVIEW_CONVENTIONS_V1.md) distinguish an active spelling from a proposed reading. Some inherited records put a complete spelling in the active field even though their only assessment of that precise field is ambiguous. For a successor, `maintenance.validator.search.repair_ambiguous_search(record, original)` moves a screened spelling to one nonexhaustive candidate on the same qualification. Its active key becomes null with reason `unresolved`. The earlier reasoning, literal, kind, reading marks and all role links remain unchanged. The change log gives the affected pointer and qualification. Recheck that the generated default holds that candidate.

[The screening table](../maintenance/evidence/search.tsv) lists only inspected lexical proposals. Each row has five tab-separated fields in order.

1. Source ID
2. Mention ID
3. Qualification ID
4. Existing spelling
5. SHA-256 of the canonical JSON array containing the source version binding, mention, qualification, reasoning record and the array of evidence anchors cited by the mention or reasoning, sorted by distinct evidence ID.

The helper rechecks the exact binding, original, spelling and target structure. No prose pattern can authorize a change. Lexical screening alone establishes neither identity nor whole-source acceptance. A qualification may concern a fragment, a grammatical ending or identity alone. Existing options and qualifications shared with other fields can carry dependencies. Those cases require separate assessment. Absence from the table implies no decision.
