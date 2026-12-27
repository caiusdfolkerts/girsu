"""Preserve an id-gur2 coefficient independently of the physical interpretation.

These are reviewed postings with a composite designation, a separate container
and material, an allocation-group subject, or an unclassified oil item. Neither
the entity-count rule nor an inherited capacity label decides the physical axis.
"""
from functools import cache
from pathlib import Path

from .accounts import expression_components
from .storage import canonical, require
from .validator import _witness, local_index


@cache
def decisions():
    path = Path(__file__).with_name("evidence") / "oil_portions.jsonl"
    result = {}
    with path.open("rb") as stream:
        for raw in stream:
            sid, version, plan = canonical(raw)
            keys = [step[0] for step in plan["steps"]]
            require(sid not in result and keys and len(keys) == len(set(keys)),
                    f"{sid}: repeated or empty portion plan")
            result[sid] = version, plan
    return result


def _check(index, evidence, lines, step):
    key, subject, operand, number, axis, line, position, anchor, claim = step
    measure = index[key]
    expression = measure["expression"]
    term, = expression["terms"]
    expected = {"count": number} if axis == "count" else {"atf:id-gur2": number}
    rule = "entity_count" if axis == "count" else "native_vector"
    require(measure["subject_ref"] == subject and measure["function"] == "amount"
            and measure["adopted"] == dict(components=expected, dimension=axis, standard_ref=None)
            and expression["rule"] == rule and term["id"] == operand
            and term["number"] == number and term["op"] == "add"
            and expression_components(expression) == expected, f"{key}: changed portion")
    tokens = lines[line - 1].split()[1:]
    require(tokens[position] == "id-gur2" and any(
        span["line"] == line for ref in term["evidence"] for span in index[ref]["spans"]),
        f"{key}: missing local denomination")
    if anchor not in index:
        require(anchor == "portion_unit_" + key, f"{key}: missing source anchor")
    else:
        require(evidence[anchor] == "id-gur2" and index[anchor]["spans"] == [
            dict(line=line, token_start=position, token_end=position + 1)],
            f"{key}: changed denomination evidence")
    if claim:
        q = index[claim]
        require(q["support"] == "well_supported" and "alternatives" not in q
                and any(t["record_id"] in {key, subject} for t in q["targets"]),
                f"{key}: changed prior assessment")


def _hold(record, index, step):
    key, subject, operand, number, axis, line, position, anchor, claim = step
    measure = index[key]
    expression = measure["expression"]
    term = index[operand]
    if anchor not in index:
        record["document"]["evidence"].append(dict(id=anchor, spans=[
            dict(line=line, token_start=position, token_end=position + 1)]))
    expression["rule"] = "native_vector"
    term.update(unit="atf:id-gur2", unit_evidence=[anchor])
    measure["adopted"].update(components={"atf:id-gur2": number}, dimension=None)
    if claim:
        q = index[claim]
        for target in q["targets"]:
            if target == dict(record_id=key, field="/adopted"):
                target["field"] = "/expression"
        reason = index[q["reasoning_ref"]]
        if anchor not in reason["evidence_refs"]:
            reason["evidence_refs"].append(anchor)
    target = dict(record_id=key, field="/adopted/dimension")
    qid, rid = "portion_q_" + key, "portion_r_" + key
    record["qualifications"].append(dict(
        id=qid, targets=[target], support="ambiguous", null_reason="unresolved",
        impact=["meaning", "evidence_dependence", "permitted_use"], reasoning_ref=rid,
        alternatives=dict(exhaustive=False, options=[dict(id="portion_option_" + key,
            assignments=[dict(target=target, value=axis)])])))
    reading = "a count of filled portions" if axis == "count" else "capacity"
    if record["document"]["source_id"] == "P202109":
        reading = "a count of containers"
        context = ("This posting has no oil noun. The other oil provisions in sila3 "
                   "do not identify the material or physical basis here.")
    else:
        context = ("The oil designation identifies the material. The provision gives "
                   "no independent volume comparison or explicit vessel count.")
    text = (f"The numeral and id-gur2 at L{line} give a native amount. {context} "
            f"The prior reading as {reading} remains possible. Preserve the written "
            "quantity without choosing a physical dimension or a conversion.")
    refs = term["evidence"] + [anchor] + measure["evidence"] + (index[subject].get("designation") or [])
    for entry in record["entries"]:
        if measure in (entry.get("measurements") or []):
            for item in entry.get("items") or []:
                if item["type_id"] == "oil":
                    refs.extend(item.get("designation") or [])
    if record["document"]["source_id"] == "P202109":
        refs.extend(("ev103", "ev118"))
    refs = list(dict.fromkeys(refs))
    record["reasoning"].append(dict(id=rid, evidence_refs=refs, premise_refs=[], text=text))
    return dict(id=key, assessment=qid, prior=axis, unit=anchor, action="hold_portion_dimension")


def repair(record, plan, original):
    """Retain the native vector, associated items and any same-unit arithmetic."""
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    for step in plan["steps"]:
        _check(index, evidence, lines, step)
    for key, before, after in plan["reasons"]:
        require(index[key]["text"] == before and after.strip(), f"{key}: changed prior grounds")
        index[key]["text"] = after
    return [_hold(record, index, step) for step in plan["steps"]]
