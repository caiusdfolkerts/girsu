# Author a source-local record

`maintenance.author.RecordBuilder` adapts the Girsu V1 authoring helpers for local use. It binds exact ATF bytes, interns evidence, allocates IDs and checks the result with the maintenance validator. The author chooses the claims, their scope and their degree of support. A mechanical pass leaves the scientific review pending.

Run the examples from the repository root with Python 3.11 or later and the maintenance dependency `jsonschema-rs`. See [the researcher instructions](../prompts/FRESH_RESEARCHER.md), [the output standard](../prompts/QUALITY_OUTPUT.md) and [the field definitions](schema/SPECIFICATION_INDEX_V1.md).

## One short example

This synthetic example illustrates a receipt. For an assigned source, read the supplied original as bytes and verify its catalogue ID and digest against the assignment. Examine all parts and closing clauses before choosing the entries.

```python
import hashlib
import json

from maintenance.author import RecordBuilder

raw = (b"&P999999 = Example\n#atf: lang sux\n@tablet\n@obverse\n"
       b"1. 1(u) la2 1(disz) udu\n2. ki lu2-iri-mu-ta\n"
       b"3. nu-ur2-i3-li2 szu ba-ti\n")
b = RecordBuilder("P999999", raw, edition="Example", document_type="receipt")
for row in b.original_view()["lines"]:
    print(row["line"], row["tokens"])

part = b.add("parts", {
    "kind": "tablet", "parent_id": None,
    "line_ranges": [{"start": 3, "end": len(b.lines) + 1}],
})
goods = b.anchor(5, 0, 4)
origin = b.anchor(6, 0, 2)
receipt = b.anchor(7, 0, 3)
sender = b.mention("person", [b.anchor(6, 1, 2, 0, 10)], part, "lu2-iri-mu")
receiver = b.mention("person", [b.anchor(7, 0, 1)], part, "nu-ur2-i3-li2")
b.quantity_panel(part, "detail", [goods, origin, receipt], [{
    "type_id": "sheep", "designation": [b.anchor(5, 3, 4)],
    "terms": [b.term([b.anchor(5, 0, 1)], "count"),
              b.term([b.anchor(5, 1, 3)], "count", op="subtract")],
    "evidence": [goods], "rule": "entity_count", "dimension": "count", "adopt": True,
}], action=b.action("receipt", "source_asserts_completed", [b.anchor(7, 1, 3)]),
    participants=[b.link(sender, "source", [origin]),
                  b.link(receiver, "recipient", [receipt])])

b.coverage("complete")
record = b.build()
payload = (json.dumps(record, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
print(hashlib.sha256(payload).hexdigest())
```

The written operands yield nine sheep. The source link retains the entire `ki … -ta` phrase. The mention selects the name before the case suffix. Physical lines start at one, tokens and character offsets at zero. Ends are exclusive. `b.anchors(spans)` handles ordered disjoint selections, and `b.literal([ev])` checks the resulting text. `b.original_view("szu ba-ti")` finds exact token matches.

## Uncertainty and scope

Use `b.add(section, object, prefix)` for dates, purposes, relations and entries. It returns an ID. The object can carry an explicit existing ID when continuing a referent in a successor. Supply explicit links for each supported scope. For instance, a closing calendar formula may document an earlier obligation without dating its performance. Preserve distinct written occurrences and justify any local coreference.

Use `b.item` and `b.quantity` when a panel needs a custom arrangement. Specify the expression rule, dimension, function and adoption. For rates, the population reference points to the subject item or group. Check the [quantity conventions](schema/ACCOUNT_VALUE_CONVENTIONS_V1.md). `b.native_unit_handle([ev])` supplies the exact unit and its anchors to `b.term`. `b.native_standard([ev])` preserves an attested label. A known standard for a held amount needs an exact owning entry. Supply `standard_scope` to `b.quantity` when ownership is unclear. The panel helper supplies its own scope.

If a coefficient is unreadable, use `adopt=False` and retain the surviving components. After adding the measurement, qualify its actual adopted field. For example, with `amount` the measurement ID and `lost` the evidence ID of the unreadable sign:

```python
b.qualify([{"record_id": amount, "field": "/adopted"}], "unresolved",
          ["meaning", "permitted_use"], "The coefficient is unreadable.", [lost],
          null_reason="unreadable",
          reading_marks=[{"evidence_ref": lost, "condition": "unreadable"}])
```

A single qualification may govern several fields when they share the same assessment. Use `b.quantity_preflight()` to flag embedded subtraction. Check that the signed operands survive separately even when their net value agrees. For comparison with another supplied source, use `original_view(source_id, other_bytes, query)` and pass the chosen spans to `b.supporting_anchor(source_id, source_version, spans, original=other_bytes)`. Cite those IDs through `supporting_evidence_refs` on the reasoning.

## Validation and handoff

Inspect the complete record against the whole original. Check links, quantities, alternative assignments and the fields actually governed by qualifications. Mark unprocessed spans as gaps in partial coverage. For a successor, set the exact predecessor binding and increment the revision. Supply the actual canonical predecessor bytes to both `b.validate(predecessor=...)` and `b.build(predecessor=...)`.

`b.validate()` returns a report. A pass requires `valid is True` and `errors == []`. `b.build()` raises on failure and returns an independent copy on success. Preserve the exact original, the canonical payload, their hashes, the validation report and any predecessor for independent review. This local helper has no publication or queue operations.
