"""Replay reviewed oil gin2 holds on their exact prior versions.

The amendment dispatcher checks the record digest. These are individual
decisions about the physical interpretation, not a rule for other oil units.
"""
from functools import cache
from pathlib import Path

from .accounts import expression_components
from .storage import canonical, require
from .validator import _witness, line_tokens, local_index, native_term_id


@cache
def decisions():
    path = Path(__file__).with_name("evidence") / "oil_denominations.jsonl"
    result = {}
    with path.open("rb") as stream:
        for raw in stream:
            sid, version, plan = canonical(raw)
            steps = plan["steps"]
            require(sid not in result and steps, f"{sid}: conflicting or empty oil plan")
            require(len({step["key"] for step in steps}) == len(steps),
                    f"{sid}: duplicate oil amount")
            result[sid] = version, plan
    return result


def _check(index, step, lines, evidence):
    key = step["key"]
    amount = index[key]
    item = index[step["item"]]
    value = amount["adopted"]
    expression = amount["expression"]
    axis = step["prior"]
    unit = {"mass": "gin2", "capacity": "atf:gin2"}[axis]
    terms = expression["terms"]
    require(amount["subject_ref"] == item["id"] and item["type_id"] == step["type"]
            and item["type_id"] in {"oil", "unclassified"}
            and amount["function"] in {"amount", None} and not amount.get("derivation")
            and value == dict(dimension=axis, components={unit: step["number"]},
                              standard_ref=None)
            and expression["rule"] == "native_vector"
            and [t["id"] for t in terms] == step["terms"]
            and all(t["unit"] == unit and not t.get("deleted") for t in terms)
            and expression_components(expression) == value["components"],
            f"{key}: changed oil amount")
    refs = amount["evidence"] + item["designation"]
    refs += [ref for t in terms for ref in t["evidence"] + t.get("unit_evidence", [])]
    require(list(dict.fromkeys(refs)) == step["refs"], f"{key}: changed oil anchors")
    line, token, literal = step["token"]
    require(literal in {"gin2", "gin2#"} and line_tokens(lines[line - 1])[token] == literal
            and any(span["line"] == line and span["token_start"] <= token < span["token_end"]
                    for ref in amount["evidence"] for span in index[ref]["spans"]),
            f"{key}: changed unit token")
    if axis == "capacity":
        require(all(t["unit_evidence"] == terms[0]["unit_evidence"] for t in terms)
                and native_term_id(terms[0]["unit_evidence"], evidence) == unit
                and index[terms[0]["unit_evidence"][0]]["spans"] ==
                [dict(line=line, token_start=token, token_end=token + 1)],
                f"{key}: changed native unit")
    else:
        # A panel can contain more than one oil amount. The pinned unit must be
        # covered by this expression or immediately follow its last coefficient.
        spans = [span for term in terms for ref in term["evidence"]
                 for span in index[ref]["spans"] if span["line"] == line]
        tokens = line_tokens(lines[line - 1])
        require(any(s["token_start"] <= token < s["token_end"] or s["token_end"] == token
                    or (s["token_end"] == token - 1 and tokens[token - 1] == "<<sila3>>")
                    for s in spans), f"{key}: unrelated oil unit")
    require(all(f"oil_denom_{part}_{key}" not in index for part in ("ev", "q", "r")),
            f"{key}: duplicate oil decision")


def _unit(record, index, evidence, step):
    key = step["key"]
    measure = index[key]
    terms = measure["expression"]["terms"]
    if step["prior"] == "capacity":
        return terms[0]["unit_evidence"][0]
    line, token, literal = step["token"]
    span = dict(line=line, token_start=token, token_end=token + 1)
    ref = next((k for k in step["refs"] if index[k]["spans"] == [span]), None)
    if ref is None:
        ref = f"oil_denom_ev_{key}"
        record["document"]["evidence"].append(dict(id=ref, spans=[span]))
        evidence[ref] = literal
    unit = native_term_id([ref], evidence)
    for term in terms:
        term.update(unit=unit, unit_evidence=[ref])
    measure["adopted"]["components"] = {unit: step["number"]}
    return ref


def _hold(record, index, step, unit_ref):
    key = step["key"]
    target = dict(record_id=key, field="/adopted/dimension")
    refs = step["refs"] + [unit_ref] + step.get("comparison", [])
    if "gloss" in step:
        line, first, stop = step["gloss"]
        ref = f"oil_denom_gloss_{key}"
        record["document"]["evidence"].append(dict(
            id=ref, spans=[dict(line=line, token_start=first, token_end=stop)]))
        refs.append(ref)
    text = step.get("assessment", (
        "The coefficient and gin2 give a native amount. The provision gives no separate "
        "weighing, oil capacity comparison or standard that decides its physical "
        "interpretation. Keep the written quantity with weight and capacity readings "
        "open and without a conversion."))
    if "claim" in step:
        q = index[step["claim"]]
        reason = index[q["reasoning_ref"]]
        refs = reason["evidence_refs"] + refs
    else:
        reason = dict(id=f"oil_denom_r_{key}", premise_refs=[])
        q = dict(id=f"oil_denom_q_{key}", reasoning_ref=reason["id"])
        record["qualifications"].append(q)
        record["reasoning"].append(reason)
    index[key]["adopted"]["dimension"] = None
    grouped = "claim" in step and q["support"] == "ambiguous"
    targets = q["targets"] + [target] if grouped else [target]
    options = [dict(id=f"oil_denom_{axis}_{q['id']}",
                    assignments=[dict(target=t.copy(), value=axis) for t in targets])
               for axis in ("mass", "capacity")]
    q.update(targets=targets, support="ambiguous", null_reason="unresolved",
             impact=["meaning", "evidence_dependence", "permitted_use"],
             alternatives=dict(exhaustive=False, options=options))
    reason.update(text=text, evidence_refs=list(dict.fromkeys(refs)))
    return dict(id=key, prior=step["prior"], assessment=q["id"], action="hold_dimension")


def repair(record, plan, original):
    """Keep written quantities and independent assessments, withholding only the axis."""
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    steps = plan["steps"]
    claims = {s["claim"] for s in steps if "claim" in s}
    for step in steps:
        key = step["key"]
        _check(index, step, lines, evidence)
        if "claim" in step:
            q = index[step["claim"]]
            note = index[q["reasoning_ref"]]
            require(q["support"] == "well_supported" and "alternatives" not in q
                    and "reading_marks" not in q and not note["premise_refs"]
                    and not note.get("supporting_evidence_refs")
                    and q["targets"] == [dict(record_id=s["key"], field="/adopted/dimension")
                                         for s in steps if s.get("claim") == q["id"]]
                    and all(z["id"] in claims for z in record["qualifications"]
                            if z["reasoning_ref"] == note["id"]),
                    f"{key}: changed dedicated oil assessment")
        for q in record["qualifications"]:
            if any(t["record_id"] == key and t["field"] == "/adopted/dimension"
                   for t in q["targets"]):
                require(q["id"] in claims, f"{key}: unexpected dimension assessment")
        require(all(ref in evidence for ref in step.get("comparison", [])),
                f"{key}: missing comparison")
        if "gloss" in step:
            line, first, stop = step["gloss"]
            require(f"oil_denom_gloss_{key}" not in index
                    and line == step["token"][0] + 1 and lines[line - 1].startswith("#tr.en:")
                    and line_tokens(lines[line - 1])[first:stop] in
                    (["2", "shekels", "oil,"], ["2", "shekels", "tallow,"]),
                    f"{key}: changed editorial gloss")
    for ref, _ in plan.get("notes", []):
        require("text" in index[ref], f"{ref}: missing prior oil assessment")
    for ref, text in plan.get("notes", []):
        index[ref]["text"] = text
    return [_hold(record, index, step, _unit(record, index, evidence, step))
            for step in steps]
