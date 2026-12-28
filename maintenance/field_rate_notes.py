"""Reconcile explanations with their native land rates and local witnesses."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("field_rate_notes", key="reason")


def binding(record, index, step):
    claim = index[step["claim"]]
    keys = [step["reason"], *step["context"], *(t["record_id"] for t in claim["targets"])]
    return digest(encode([record["document"]["source_version"], claim, [index[k] for k in keys],
                          [index[ref] for ref, _, _ in step["anchors"]],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, index, literal, step):
    key = step["reason"]
    reason, claim = index[key], index[step["claim"]]
    refs = [ref for ref, _, _ in step["anchors"]]
    require(reason in record["reasoning"] and reason["text"] == step["prior"]
            and not reason["premise_refs"] and not reason.get("supporting_evidence_refs")
            and [q for q in record["qualifications"] if q["reasoning_ref"] == key] == [claim]
            and claim["support"] in {"well_supported", "unresolved"} and "alternatives" not in claim,
            f"{key}: changed or shared assessment")
    require(refs and len(refs) == len(set(refs)) and set(reason["evidence_refs"]) <= set(refs)
            and all(literal.get(ref) == word and {s["line"] for s in index[ref]["spans"]} == {n}
                    for ref, n, word in step["anchors"]), f"{key}: changed field evidence")
    require(step["text"].strip() and step["text"] != step["prior"]
            and step["pin"] == binding(record, index, step), f"{key}: changed rate or explanation")
    rates = [index[k] for k in step["context"] if index[k].get("function") == "rate"]
    require(rates and all(m["expression"]["rule"] == "native_vector"
                          and m["adopted"]["numerator"]["dimension"] == "area"
                          and m["adopted"]["denominator"] == dict(
                              dimension="count", components={"count": "1"}, standard_ref=None)
                          and m["adopted"]["population_ref"] in step["context"] for m in rates),
            f"{key}: expected a native area rate per member")
    return reason, refs


def repair(record, plan, original):
    literal, _ = _witness(record["document"], original)
    index = local_index(record)
    require(plan and len(plan) == len({step["reason"] for step in plan}), "empty or duplicate notes")
    checked = [_check(record, index, literal, step) for step in plan]
    edits = []
    for (reason, refs), step in zip(checked, plan, strict=True):
        edits.append(dict(id=reason["id"], claim=step["claim"],
                          added=[ref for ref in refs if ref not in reason["evidence_refs"]]))
        reason.update(text=step["text"], evidence_refs=refs)
    return edits
