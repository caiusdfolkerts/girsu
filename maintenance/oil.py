"""Reproduce the reviewed oil-axis decisions on pinned source versions.

The caller supplies the version check and revision metadata. A native oil
quantity can be retained even when its physical dimension is disputed.
"""

from functools import cache
from pathlib import Path

from .accounts import expression_components
from .storage import canonical, require
from .validator.common import local_index


@cache
def decisions():
    path = Path(__file__).with_name("evidence") / "oil.jsonl"
    result = {}
    with path.open("rb") as stream:
        for raw in stream:
            sid, version, plan = canonical(raw)
            require(sid not in result and plan, f"{sid}: conflicting or empty oil plan")
            require(len({step[0] for step in plan}) == len(plan),
                    f"{sid}: repeated oil measurement")
            result[sid] = version, plan
    return result


def _check(index, step):
    key, item, axis, refs = step[:4]
    amount = index[key]
    value = amount["adopted"]
    expression = amount["expression"]
    require(amount["subject_ref"] == item and index[item]["type_id"] == "oil"
            and amount["function"] == "amount" and value["dimension"] == axis
            and axis in {"capacity", "count"} and expression["rule"] == "native_vector",
            f"{key}: changed oil quantity")
    unit = step[4] if len(step) == 6 else "atf:id-gur2"
    terms = expression["terms"]
    require(terms and all(t["unit"] == unit for t in terms)
            and value["components"].keys() == {unit}
            and value["components"] == expression_components(expression),
            f"{key}: changed native quantity")
    required = [ref for term in terms for ref in term["evidence"] + term["unit_evidence"]]
    required += (index[item]["designation"] or []) + amount["evidence"]
    require(all(ref in refs for ref in required)
            and all("spans" in index[ref] for ref in refs), f"{key}: changed oil evidence")


def _extend(sid, index, step):
    key, item, _, refs, claim = step
    q = index[claim]
    reason = index[q["reasoning_ref"]]
    require(q["support"] == "well_supported" and "alternatives" not in q,
            f"{sid}: changed comparative assessment")
    additions = [dict(record_id=key, field="/adopted/dimension")]
    if (sid, key, claim) == ("P122996", "measure32", "q10"):
        require(q["targets"] == [dict(record_id="measure27", field="/adopted")]
                and reason["supporting_evidence_refs"], f"{sid}: missing comparison")
        text = (" The final beer and flour provision at L40 likewise precedes one "
                "id-gur2 of oil at L41. Its repeated oil clause supports the same "
                "capacity reading independently of the size of the food portions.")
    else:
        require((sid, key, claim) == ("P128530", "measure8", "q9")
                and q["targets"] == [dict(record_id="measure6", field="/adopted")],
                f"{sid}: changed local comparison")
        additions.append(dict(record_id=item, field="/type_id"))
        text = (" The opening L5 names the oil. At L15 and L19 four id-gur2 of oil "
                "occur with u4 two-kam. At L27 the same four-unit clause and period "
                "wording recur without the oil noun. The matching local expressions "
                "support the contextual oil identification and the same capacity "
                "reading for this posting without a daily rate.")
    q["targets"].extend(additions)
    reason["evidence_refs"] = list(dict.fromkeys(reason["evidence_refs"] + refs))
    reason["text"] += text
    return dict(id=key, assessment=claim, action="extend")


def _hold(record, index, step):
    key, _, axis, refs = step[:4]
    target = dict(record_id=key, field="/adopted/dimension")
    option = f"oil_option_{key}"
    if len(step) == 5:
        q = index[step[4]]
        reason = index[q["reasoning_ref"]]
        refs = list(dict.fromkeys(reason["evidence_refs"] + refs))
    else:
        reason = dict(id=f"oil_r_{key}", premise_refs=[])
        q = dict(id=f"oil_q_{key}", reasoning_ref=reason["id"])
        record["qualifications"].append(q)
        record["reasoning"].append(reason)
    index[key]["adopted"]["dimension"] = None
    q.update(targets=[target], support="ambiguous", null_reason="unresolved",
             impact=["meaning", "evidence_dependence", "permitted_use"],
             alternatives=dict(exhaustive=False, options=[
                 dict(id=option, assignments=[dict(target=target, value=axis)])]))
    proposed = "capacity" if axis == "capacity" else "a count of filled portions"
    text = (f"The coefficient and id-gur2 identify the native oil portion. The prior "
            f"reading as {proposed} remains possible. The provision gives no separate "
            "volume comparison or explicit count of vessels to distinguish these "
            "interpretations. Keep the written amount on its native unit without "
            "a physical dimension or conversion.")
    reason.update(evidence_refs=refs, text=text)
    return dict(id=key, assessment=q["id"], prior=axis, action="hold_dimension")


def repair(record, plan, original=None):
    """Preserve native components and prior evidence. Extend two supported readings."""
    sid = record["document"]["source_id"]
    index = local_index(record)
    targets = {t["record_id"] for q in record["qualifications"] for t in q["targets"]}
    extensions = {"P122996", "P128530"}
    for step in plan:
        _check(index, step)
        key, item = step[:2]
        if len(step) == 6:
            require(key in targets or item in targets, f"{key}: expected prior assessment")
            require(all("text" in index[reason] for reason, _ in step[5]),
                    f"{key}: missing original assessment")
        elif len(step) == 4 or sid in extensions:
            require(not {key, item}.intersection(targets), f"{key}: already qualified")
        else:
            q = index[step[4]]
            reason = index[q["reasoning_ref"]]
            require(q["support"] == "well_supported" and "alternatives" not in q
                    and "reading_marks" not in q and not reason["premise_refs"]
                    and not reason.get("supporting_evidence_refs")
                    and q["targets"] in ([dict(record_id=key, field="/adopted")],
                                         [dict(record_id=key, field="/adopted/dimension")]),
                    f"{key}: expected one dedicated oil assessment")
        require(all(f"oil_{kind}_{key}" not in index for kind in ("q", "r", "option")),
                f"{key}: duplicate oil assessment")
    for step in plan:
        if len(step) == 6:
            for reason, text in step[5]:
                index[reason]["text"] = text
    return [_extend(sid, index, step) if sid in extensions else _hold(record, index, step)
            for step in plan]
