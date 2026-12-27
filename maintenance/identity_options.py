"""Expose specific readings already identified in isolated V1 assessments."""

from functools import cache
from pathlib import Path

from .storage import canonical, require
from .validator.common import local_index


@cache
def decisions():
    result = {}
    with Path(__file__).with_name("evidence").joinpath("identity_options.jsonl").open("rb") as f:
        for raw in f:
            sid, version, rows = canonical(raw)
            require(sid not in result and rows, f"{sid}: missing or duplicate identity decisions")
            result[sid] = version, rows
    return result


def _tokens(index, refs):
    return {(s["line"], pos) for ref in refs for s in index[ref]["spans"]
            for pos in range(s["token_start"], s["token_end"])}


def _pair(relations, index, key, field, first, second):
    obj = index[key]
    if field == "/kind":
        return (obj.get("search_form") and obj["kind"] is None and first == "person"
                and second in {"institution", "deity", "collective", "unnamed_role_holder"}
                and not any(key in (r.get("subject_id"), r.get("object_id")) for r in relations))
    if field != "/subject_id" or first == second:
        return False
    a, b = index[first], index[second]
    return (obj.get("type") == "title" and obj["subject_id"] is None
            and not obj.get("scope_refs")
            and not any(key in (r.get("scope_refs") or []) for r in relations)
            and a.get("kind") == b.get("kind") == "person" and a["part_id"] == b["part_id"]
            and any(r["type"] in {"child_of", "sibling_of", "spouse_of"}
                    and r["subject_id"] == first and r["object_id"] == second for r in relations))


def repair(record, plan, original=None):
    """Keep the original reason, null target and other assignments unchanged."""
    index = local_index(record)
    changes = []
    for qid, key, field, first, second in plan:
        q = index[qid]
        target = dict(record_id=key, field=field)
        require(q["targets"] == [target] and "alternatives" not in q
                and q["support"] in {"ambiguous", "unresolved"}
                and q.get("null_reason") == "unresolved"
                and sum(target in other["targets"] for other in record["qualifications"]) == 1,
                f"{qid}: expected a single unresolved choice")
        reason = index[q["reasoning_ref"]]
        require(_tokens(index, reason["evidence_refs"]) & _tokens(index, index[key]["evidence"]),
                f"{qid}: missing local evidence")
        require(_pair(record["relations"], index, key, field, first, second),
                f"{qid}: changed or dependent identity choices")
        options = []
        for value in (first, second):
            name = f"{qid}_as_{value}"
            require(name not in index, f"{qid}: duplicate option {name}")
            index[name] = dict(id=name, assignments=[dict(target=target.copy(), value=value)])
            options.append(index[name])
        changes.append(dict(id=qid, prior=q["support"], target=target, values=[first, second]))
        q.update(support="ambiguous", alternatives=dict(exhaustive=False, options=options))
    return changes
