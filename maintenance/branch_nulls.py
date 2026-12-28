"""Hold canonical endpoint IDs already withheld in the effective record.

The caller verifies the exact prior version. Keep every branch assignment,
including correlated group and action choices, and preserve the independent
frame structures. No interpretation is chosen by this replay.
"""
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("branch_nulls", key="target")


def _frames(record, index, step, rel):
    frames = step["frames"]
    require(len(frames) == len(step["values"]) == 2, "expected two distinct frames")
    for frame, value in zip(frames, step["values"], strict=True):
        entry, scope = index[value], index[frame]
        require(entry in record["entries"] and entry["kind"] == "group"
                and entry["evidence"] == rel["evidence"]
                and not any(entry.get(k) for k in ("participants", "group_members", "measurements"))
                and scope in record["relations"] and scope["subject_id"] == value
                and scope["evidence"] == rel["evidence"]
                and scope["native_label"] == rel["native_label"],
                f"{rel['id']}: changed auxiliary frame")


def _verify(record, index, step):
    key, field = step["target"], step["field"]
    target = dict(record_id=key, field=field)
    obj, q = index[key], index[step["qualification"]]
    require(field in {"/subject_id", "/object_id", "/ref"} and obj[field[1:]] == step["prior"]
            and step["prior"] is not None and obj["evidence"] == step["evidence"],
            f"{key}: changed endpoint")
    lines = sorted({s["line"] for a in obj["evidence"] for s in index[a]["spans"]})
    require(",".join(map(str, lines)) == step["line"], f"{key}: changed evidence")
    require(q in record["qualifications"] and q["support"] == "ambiguous"
            and target in q["targets"] and q.get("null_reason") in (None, "unresolved"),
            f"{key}: changed assessment")
    options = q["alternatives"]["options"]
    require([option["id"] for option in options] == step["options"],
            f"{key}: changed options")
    values = []
    for option in options:
        matches = [a["value"] for a in option["assignments"] if a["target"] == target]
        require(len(matches) == 1, f"{key}: incomplete alternative")
        values.extend(matches)
    require(values == step["values"] and len(set(values)) >= 2 and step["prior"] in values
            and all(value is None or value in index for value in values),
            f"{key}: changed or invariant alternatives")
    if field == "/ref":
        require(obj["role"] is None and None in values and
                any(obj in (e.get("participants") or []) for e in record["entries"]),
                f"{key}: participant still carries a role")
    else:
        require(obj in record["relations"] and None not in values,
                f"{key}: expected a disputed relation")
        if "frames" in step:
            _frames(record, index, step, obj)
        else:
            require(all(index[v] in record["mentions"] for v in values),
                    f"{key}: expected named or local person occurrences")
    for other in record["qualifications"]:
        if other is q or target not in other["targets"]:
            continue
        require(other["support"] == "ambiguous" and not other.get("alternatives")
                and other.get("null_reason") in (None, "unresolved"),
                f"{key}: competing endpoint assessment")
    return obj, q


def repair(record, plan, original):
    index = local_index(record)
    _witness(record["document"], original)
    require(plan and len({step["target"] for step in plan}) == len(plan),
            "missing or repeated endpoint decision")
    checked = [_verify(record, index, step) for step in plan]
    changes = []
    for step, (obj, q) in zip(plan, checked, strict=True):
        obj[step["field"][1:]] = None
        q["null_reason"] = "unresolved"
        changes.append(dict(id=step["target"], field=step["field"], prior=step["prior"],
                            qualification=q["id"], values=step["values"],
                            reason="Keep both supported local readings in their existing alternatives."))
    return changes
