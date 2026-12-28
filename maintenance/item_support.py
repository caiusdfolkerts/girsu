"""Separate adopted item classes from doubts about neighbouring claims.

Only the inventoried fields of exact versions qualify. No value, reading,
option, or membership can be changed by this step.
"""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("item_support", key="claim")


def _check(record, index, evidence, subjects, step):
    key = step["claim"]
    q = index[key]
    part = [a for a in q["targets"] if a["field"] == "/type_id"]
    fields = [a for a in q["targets"] if a not in part]
    items = [a["record_id"] for a in part]
    existing = step.get("existing")
    refs = step["refs"]
    require(items and all(k in subjects and index[k]["type_id"] for k in items)
            and [[k, index[k]["type_id"]] for k in items] == step["types"]
            and q["support"] in {"unresolved", "ambiguous"}
            and (fields or "null_reason" not in q) and refs and step["text"].strip(),
            f"{key}: changed class or assessment")
    related = [a for a in record["qualifications"] if any(t in a["targets"] for t in part)]
    require(q in related and all("alternatives" not in a and
            (a["support"] == "well_supported" or a["id"] in (key, existing))
            for a in related), f"{key}: competing class assessment")
    binding = [[index[k] for k in items], related,
               [index[a["reasoning_ref"]] for a in related], [index[k] for k in refs]]
    require(digest(encode(binding)) == step["binding"]
            and all(evidence[k] == word for k, word in refs.items()),
            f"{key}: stale qualification or evidence")
    for a in (q, index[existing]) if existing else (q,):
        note = index[a["reasoning_ref"]]
        require(not note["premise_refs"] and not note.get("supporting_evidence_refs")
                and sum(z["reasoning_ref"] == note["id"] for z in record["qualifications"]) == 1
                and not any(a["id"] in z["premise_refs"] for z in record["reasoning"])
                and set(note["evidence_refs"]) <= refs.keys(),
                f"{key}: shared or dependent assessment")
    if existing:
        target = index[existing]
        require(target != q and target in related and target["targets"] == part
                and "null_reason" not in target and not q.get("reading_marks"),
                f"{key}: overlapping companion")
    elif fields:
        require("q_type_" + key not in index and "reason_type_" + key not in index,
                f"{key}: occupied item assessment ids")
    marks = step.get("marks", [])
    require(not marks or fields and not existing and
            all(m in q.get("reading_marks", []) and m["evidence_ref"] in refs for m in marks),
            f"{key}: unrelated reading marks")
    return q, part, fields


def repair(record, plan, original):
    evidence, _ = _witness(record["document"], original)
    index = local_index(record)
    subjects = {a["id"] for e in record["entries"] for a in e.get("items") or []}
    ready = [_check(record, index, evidence, subjects, step) for step in plan]
    items = [t["record_id"] for _, part, _ in ready for t in part]
    require(len(items) == len(set(items)), "overlapping item decisions")
    changes = []
    for step, (q, part, fields) in zip(plan, ready, strict=True):
        key = q["id"]
        if fields:
            q["targets"] = fields
        if "existing" in step:
            supported = index[step["existing"]]
            if not fields:
                record["qualifications"].remove(q)
                record["reasoning"].remove(index[q["reasoning_ref"]])
        elif not fields:
            supported = q
        else:
            note = dict(id="reason_type_" + key, premise_refs=[])
            supported = dict(id="q_type_" + key, targets=part,
                             impact=list(q["impact"]), reasoning_ref=note["id"])
            if step.get("marks"):
                supported["reading_marks"] = step["marks"]
            record["qualifications"].append(supported)
            record["reasoning"].append(note)
            index[note["id"]] = note
        supported["support"] = "well_supported"
        supported["impact"] = list(dict.fromkeys([*supported["impact"], *q["impact"], "evidence_dependence"]))
        index[supported["reasoning_ref"]].update(evidence_refs=list(step["refs"]), text=step["text"])
        changes.append(dict(claim=key, subjects=step["types"], assessment=supported["id"],
                            remaining_targets=fields))
    return changes
