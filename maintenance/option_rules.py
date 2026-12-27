"""Bind a complete conditional quantity to its own V1 evaluation rule."""

from functools import cache
from pathlib import Path

from .accounts import expression_components
from .alternatives import _project
from .storage import canonical, digest, encode, require
from .validator.common import local_index


@cache
def decisions():
    path = Path(__file__).with_name("evidence") / "option_rules.jsonl"
    result = {}
    with path.open("rb") as stream:
        for raw in stream:
            sid, version, plan = canonical(raw)
            require(sid not in result and plan, f"{sid}: conflicting or empty option rules")
            result[sid] = version, plan
    return result


def _check(record, index, claim, option_id, key, rule):
    """Verify the original bundle, including all its projected operands."""
    q, measure = index[claim], index[key]
    label = f"{claim}/{option_id}/{key}"
    expression = measure["expression"]
    require(q["support"] in {"ambiguous", "unresolved"}
            and measure["adopted"] is None and "derivation" not in measure
            and expression["rule"] == "unresolved", f"{label}: expected a held quantity")
    option, = (o for o in q["alternatives"]["options"] if o["id"] == option_id)
    target = dict(record_id=expression["id"], field="/rule")
    require(not any(target in other["targets"] for other in record["qualifications"]),
            f"{label}: rule already assessed")
    clone, targets = _project(record, q, option)
    require((key, "/adopted") in targets, f"{label}: missing whole candidate")
    projected = local_index(clone)[key]
    value = projected["adopted"]
    quantity = value.get("numerator", value)
    terms = projected["expression"]["terms"]
    count = quantity["components"].keys() == {"count"}
    require(rule == ("entity_count" if count else "native_vector")
            and (not count or all(t["unit"] == "count" for t in terms if not t.get("deleted"))),
            f"{label}: changed unit or rule")
    require(expression_components(dict(projected["expression"], rule=rule))
            == quantity["components"], f"{label}: incomplete or inconsistent candidate")
    binding = digest(encode([record["document"]["source_version"], q, index[q["reasoning_ref"]],
                             measure, projected, rule]))
    return target, binding


def repair(record, plan, original=None):
    """Add only the conditional rule, retaining every original field and hold."""
    index = local_index(record)
    changes = []
    seen = set()
    for claim, option_id, key, rule, expected in plan:
        step = claim, option_id, key
        require(step not in seen, f"{step}: repeated option rule")
        seen.add(step)
        target, actual = _check(record, index, claim, option_id, key, rule)
        require(actual == expected, f"{step}: changed qualification or expression")
        changes.append(dict(qualification=claim, option=option_id, measurement=key,
                            expression=target["record_id"], rule=rule))
    for change in changes:
        q = index[change["qualification"]]
        target = dict(record_id=change["expression"], field="/rule")
        if target not in q["targets"]:
            q["targets"].append(target)
        index[change["option"]]["assignments"].append(dict(target=target, value=change["rule"]))
    return changes
