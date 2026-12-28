"""Extend assessed positive scopes and expose use restrictions from uncertain groups."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import local_index, resolve_target


def decisions():
    return decisions_for("repeat_use", key="q")


def repair(record, plan, original):
    if "relation" not in plan[0]:
        return extend_assessed(record, plan, original)
    doc = record["document"]
    require(digest(original) == doc["source_version"]["sha256"], "changed original")
    index = local_index(record)
    measures = {m["id"] for e in record["entries"] for m in e.get("measurements") or ()}
    require(len({step["q"] for step in plan}) == len(plan), "duplicate assessment")
    pending = []
    for step in plan:
        key, qid = step["relation"], step["q"]
        rel, q = index[key], index[qid]
        reason = index[q["reasoning_ref"]]
        require(digest(encode([doc["source_id"], rel, q, reason])) == step["assessment"],
                f"{key}: changed basis")
        pair = [row[0] for row in step["values"]]
        slot = dict(record_id=key, field="/members")
        require(rel["type"] == "repeated_representation" and q["targets"] == [slot]
                and q["support"] in ("ambiguous", "unresolved")
                and "permitted_use" in q["impact"]
                and len(set(pair)) == len(pair) >= 2, f"{key}: invalid scope")
        if rel["members"] is None:
            require(not q["alternatives"]["exhaustive"]
                    and [o["assignments"] for o in q["alternatives"]["options"]]
                    == [[dict(target=slot, value=pair)]], f"{key}: changed candidate")
        else:
            require(rel["members"] == pair and "alternatives" not in q,
                    f"{key}: changed group")
        refs = list(dict.fromkeys(reason["evidence_refs"] + step["extra"]))
        for mid, subject, amount, evidence in step["values"]:
            m = index[mid]
            require(mid in measures and amount and m["adopted"] == amount
                    and m["subject_ref"] == subject and m["evidence"] == evidence
                    and set(evidence) <= set(refs), f"{key}: changed operand {mid}")
        targets = [dict(record_id=m, field="/adopted") for m in pair]
        require(not any(all(t in prior["targets"] for t in targets)
                        and "permitted_use" in prior["impact"]
                        for prior in record["qualifications"]), f"{key}: existing guard")
        pending.append((key, targets, step["text"], refs))
    editor = RecordBuilder._for_edit(record, original, namespace="repeat_use")
    edits = []
    for key, targets, text, refs in pending:
        new = editor.qualify(targets, "well_supported", ["permitted_use"], text, refs)
        edits.append(dict(id=key, assessment=new, targets=targets))
    return edits


def extend_assessed(record, plan, original):
    doc = record["document"]
    require(digest(original) == doc["source_version"]["sha256"], "changed original")
    index = local_index(record)
    require(plan and len({step["q"] for step in plan}) == len(plan),
            "empty or duplicate qualification")
    pending = []
    for step in plan:
        key = step["q"]
        q = index.get(key)
        require(q in record["qualifications"] and q["support"] == "well_supported",
                f"{key}: changed support")
        reason = index[q["reasoning_ref"]]
        require(digest(encode([doc["source_id"], q, reason])) == step["assessment"],
                f"{key}: changed assessment")
        require(q["impact"] == step["prior_impact"] and q["targets"] == step["prior_targets"],
                f"{key}: changed fields")
        extra = step["add_targets"]
        require(len({t["record_id"] for t in extra}) == len(extra)
                and all(t["field"] == "/adopted" and t not in q["targets"] for t in extra),
                f"{key}: changed extension")
        require(step["add_use"] == ("permitted_use" not in q["impact"])
                and (extra or step["add_use"]), f"{key}: invalid impact")
        values = []
        for target in q["targets"] + extra:
            if target["field"] != "/adopted":
                continue
            mid = target["record_id"]
            m = index[mid]
            require(m["function"] == "amount" and resolve_target(index, target),
                    f"{key}: unsupported amount {mid}")
            values.append([mid, m["subject_ref"], m["adopted"], m["evidence"]])
        require(values and values == step["values"], f"{key}: changed quantity or scope")
        pending.append((q, step))
    for q, step in pending:
        if step["add_use"]:
            q["impact"].append("permitted_use")
        q["targets"].extend(step["add_targets"])
    return [dict(id=q["id"], targets=step["add_targets"], add_use=step["add_use"])
            for q, step in pending]
