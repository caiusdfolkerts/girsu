"""Reproduce documentary scope of individually assessed grain clauses.

The caller verifies the exact prior version in each decision row. This pass
changes only a native scope or appends a native relation and its assessment.
No change to an amount, rate, population, membership or derivation is made.
"""
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("grain_panels", key="target")


def _lines(index, anchors):
    return {s["line"] for a in anchors for s in index[a]["spans"]}


def _verify(record, index, literals, step):
    key, label, mark = step["target"], step["label"], step["mark"]
    target = index[key]
    line = step["line"]
    amount = index[step["amount"]]
    require(step["reason"].strip() and label in {"sze-bi", "[sze]-bi#", "sze#-bi#"}
            and literals[mark] == label
            and index[mark]["spans"] == [dict(line=line, token_start=0, token_end=1)]
            and amount in target["measurements"] and amount["function"] == "amount"
            and line in _lines(index, amount["evidence"])
            and line in _lines(index, target["evidence"]), f"{key}: changed counterpart")
    members = [entry for entry, _, _ in step["scope"]]
    require(members and key not in members and len(members) == len(set(members)),
            f"{key}: missing, duplicate or recursive scope")
    previous = 0
    for member, position, anchor in step["scope"]:
        row = index[member]
        require(row in record["entries"] and row["part_id"] == target["part_id"]
                and previous <= position < line and anchor in row["evidence"]
                and position in _lines(index, [anchor])
                and any(position in _lines(index, m["evidence"])
                        for m in row.get("measurements") or []),
                f"{key}: changed panel row {member}")
        previous = position
    existing = [r for r in record["relations"] if r.get("subject_id") == key
                and r.get("native_label") == label]
    rid = step["relation"] or "grain_" + key
    if step["relation"]:
        require(len(existing) == 1 and existing[0]["id"] == rid
                and existing[0]["type"] == "unclassified"
                and existing[0]["value"] == dict(code="unclassified", native_term=label)
                and existing[0]["evidence"] == [mark] and "scope_refs" not in existing[0],
                f"{key}: changed native clause")
    else:
        require(not existing and rid not in index, f"{key}: duplicate native clause")
    require("q_grain_" + key not in index and "reason_grain_" + key not in index,
            f"{key}: duplicated scope assessment")
    for rel in record["relations"]:
        if rel.get("subject_id") == key:
            require(not set(rel.get("scope_refs") or []) & set(members),
                    f"{key}: already scoped on these entries")
    for q in record["qualifications"]:
        contested = list(q["targets"])
        for option in q.get("alternatives", {}).get("options", []):
            contested.extend(a["target"] for a in option["assignments"])
        for dest in contested:
            ref, field = dest["record_id"], dest["field"]
            require(not (ref == rid and field in {"/scope_refs", "/subject_id"})
                    and not (ref == key and field in {"/group_members", "/scope_refs"}),
                    f"{key}: existing scope assessment")
    return rid, members


def repair(record, plan, original):
    index = local_index(record)
    literals, _ = _witness(record["document"], original)
    require(plan and len({step["target"] for step in plan}) == len(plan),
            "missing or repeated grain panel decision")
    verified = [_verify(record, index, literals, step) for step in plan]
    require(len({rid for rid, _ in verified}) == len(plan), "repeated relation decision")
    edits = []
    for step, (rid, members) in zip(plan, verified, strict=True):
        key, mark, label = step["target"], step["mark"], step["label"]
        if step["relation"]:
            index[rid]["scope_refs"] = members
        else:
            record["relations"].append(dict(id=rid, type="unclassified", subject_id=key,
                                            scope_refs=members, native_label=label,
                                            value=dict(code="unclassified", native_term=label),
                                            evidence=[mark]))
        refs = [a for _, _, a in step["scope"]] + [mark]
        reason = dict(id="reason_grain_" + key, text=step["reason"],
                      evidence_refs=list(dict.fromkeys(refs)), premise_refs=[])
        q = dict(id="q_grain_" + key, reasoning_ref=reason["id"],
                 targets=[dict(record_id=rid, field="/scope_refs")],
                 support="well_supported", impact=["meaning", "evidence_dependence"])
        if label != "sze-bi":
            conditions = ("restored", "damaged") if label == "[sze]-bi#" else ("damaged",)
            q["reading_marks"] = [dict(evidence_ref=mark, condition=c)
                                  for c in conditions]
        record["reasoning"].append(reason)
        record["qualifications"].append(q)
        edits.append(dict(id=rid, prior=None, scope=members, line=step["line"],
                          reason=step["reason"]))
    return edits
