"""Express a single attested decision once across its dependent targets."""

from collections import Counter

from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("shared_choices", key="first")


def _pattern(index, q, refs):
    """Compare the full assessment, allowing only the local target IDs to vary."""
    key = q["id"]
    choice = q["alternatives"]
    require(q["support"] in {"ambiguous", "unresolved"} and choice["exhaustive"] is False
            and choice["options"], f"{key}: expected an open choice")
    fields = []
    anchors = []
    for target in q["targets"]:
        obj = index[target["record_id"]]
        fields.append((target["field"], obj.get("ref"), obj["evidence"]))
        anchors.extend(obj["evidence"])
    require(refs and refs == list(dict.fromkeys(anchors)), f"{key}: different clause")
    readings = []
    for option in choice["options"]:
        assignments = option["assignments"]
        require(set(option) == {"id", "assignments"}
                and [a["target"] for a in assignments] == q["targets"],
                f"{key}: individual reasoning or incomplete option")
        readings.append([a["value"] for a in assignments])
    assessment = {k: v for k, v in q.items() if k not in {"id", "reasoning_ref", "targets", "alternatives"}}
    reason = {k: v for k, v in index[q["reasoning_ref"]].items() if k != "id"}
    return fields, readings, assessment, reason


def repair(record, plan, original):
    """Keep each existing column of readings together. Never infer a new option."""
    _witness(record["document"], original)
    index = local_index(record)
    claims = record["qualifications"]
    uses = Counter(q["reasoning_ref"] for q in claims)
    edits = []
    for step in plan:
        key, peers = step["first"], step["peers"]
        keys = [key, *peers]
        require(peers and len(set(keys)) == len(keys) and step["basis"].strip(),
                f"{key}: missing or repeated claim")
        first, *others = [index[k] for k in keys]
        pattern = _pattern(index, first, step["refs"])
        targets = set()
        for q in [first, *others]:
            require(q in claims and uses[q["reasoning_ref"]] == 1
                    and _pattern(index, q, step["refs"]) == pattern,
                    f"{key}: incompatible or shared assessment")
            for t in q["targets"]:
                slot = t["record_id"], t["field"]
                require(slot not in targets, f"{key}: duplicate target")
                targets.add(slot)
        for q in others:
            first["targets"].extend(q["targets"])
            for left, right in zip(first["alternatives"]["options"], q["alternatives"]["options"], strict=True):
                left["assignments"].extend(right["assignments"])
            claims.remove(q)
            record["reasoning"].remove(index[q["reasoning_ref"]])
        edits.append(dict(id=key, peers=peers, evidence=step["refs"], basis=step["basis"]))
    return edits
