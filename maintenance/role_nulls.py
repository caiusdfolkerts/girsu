"""Withhold only the contested participant role on exact, open alternatives.

Run before combining assessments of one shared clause. The containing entry,
party reference, native evidence and all candidate assignments stay intact.
"""
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("role_nulls", key="target")


def _check(record, index, evidence, step):
    key, host = step["target"], index[step["entry"]]
    role = dict(record_id=key, field="/role")
    obj, q = index[key], index[step["qualification"]]
    require(host in record["entries"] and obj in (host.get("participants") or [])
            and obj["role"] == step["prior"] and obj["ref"] == step["ref"]
            and obj["evidence"] == step["evidence"] and "native_label" not in obj
            and [evidence[k] for k in obj["evidence"]] == step["readings"],
            f"{key}: changed party or evidence")
    require([a for a in record["qualifications"] if role in a["targets"]] == [q]
            and q["support"] in {"ambiguous", "unresolved"}
            and q.get("null_reason") in (None, "unresolved")
            and q.get("alternatives", {}).get("exhaustive") is False,
            f"{key}: expected one open role assessment")
    options = q["alternatives"]["options"]
    require([o["id"] for o in options] == step["options"] and step["basis"].strip(),
            f"{key}: changed options or missing basis")
    values = []
    for option in options:
        matches = [a["value"] for a in option["assignments"] if a["target"] == role]
        require(len(matches) == 1, f"{key}: incomplete role option")
        values.extend(matches)
    require(values == step["values"], f"{key}: changed candidate roles")
    if obj["ref"] is None:
        # A queried name, its reference and its role stand or fall together.
        assignments = options[0]["assignments"]
        require(q["support"] == "unresolved" and q.get("null_reason") == "unresolved"
                and obj["role"] == "source" and values == ["source"]
                and [a["target"] for a in assignments] == q["targets"]
                and len(assignments) == 3 and assignments[1]["target"] == role
                and assignments[2]["target"] == dict(record_id=key, field="/ref")
                and assignments[0]["target"] == dict(record_id=assignments[2]["value"],
                                                      field="/search_form")
                and index[assignments[2]["value"]]["search_form"] is None,
                f"{key}: expected an open name and source candidate")
    elif obj["role"] == "document_party":
        # The nominal ki clause carries neither an archival nor a seal marker.
        require(q["support"] == "unresolved" and q["targets"] == [role]
                and step["readings"] == ["ki nin-sze3"] and values == ["source", "beneficiary"],
                f"{key}: expected disputed nominal party")
    else:
        require(q["support"] == "ambiguous"
                and (obj["role"], *values) in {
                    ("source", "source", "custodian"),
                    ("recipient", "recipient", "document_party"),
                }, f"{key}: prior role must compete with a distinct retained alternative")
    return obj, q


def repair(record, plan, original):
    evidence, _ = _witness(record["document"], original)
    index = local_index(record)
    require(plan and len({step["target"] for step in plan}) == len(plan),
            "missing or repeated role decision")
    checked = [_check(record, index, evidence, step) for step in plan]
    edits = []
    for step, (obj, q) in zip(plan, checked, strict=True):
        obj["role"] = None
        q["null_reason"] = "unresolved"
        edits.append(dict(id=obj["id"], field="/role", prior=step["prior"],
                          qualification=q["id"], values=step["values"], reason=step["basis"]))
    return edits
