"""Expose reviewed limits on vessel class quantities without changing their functions."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index, resolve_target


def decisions():
    return decisions_for("boat_replay", key="q")


def binding(record, index, q, ids, literals):
    """Pin each size, its host entry, and the original assessment and evidence."""
    doc = record["document"]
    note = index[q["reasoning_ref"]]
    hosts = [e for e in record["entries"]
             if any(m["id"] in ids for m in e.get("measurements") or ())]
    refs = set(note["evidence_refs"])
    for key in ids:
        m = index[key]
        refs.update(m["evidence"])
        for term in m["expression"]["terms"]:
            refs.update(term["evidence"])
    for e in hosts:
        refs.update(e["evidence"])
    evidence = [[index[key], literals[key]] for key in sorted(refs)]
    return digest(encode([doc["source_id"], doc["source_version"], q, note, hosts, ids, evidence]))


def repair(record, plan, original):
    index = local_index(record)
    literals, _ = _witness(record["document"], original)
    require(plan and len({step["q"] for step in plan}) == len(plan),
            "missing or repeated vessel assessment")
    checked = []
    used = set()
    for step in plan:
        key, ids = step["q"], step["ids"]
        q = index.get(key)
        require(q in record["qualifications"] and q["support"] == "well_supported"
                and "permitted_use" not in q["impact"] and not q.get("alternatives")
                and not q.get("reading_marks"), f"{key}: changed assessment")
        require(ids and len(set(ids)) == len(ids) and not used.intersection(ids),
                f"{key}: duplicate or missing size")
        used.update(ids)
        require(set(ids) == {t["record_id"] for t in q["targets"]
                             if t["record_id"] in ids},
                f"{key}: changed size targets")
        for mid in ids:
            m = index.get(mid)
            require(m and m.get("function") in {"amount", "rate"} and m.get("adopted")
                    and m["expression"]["terms"] and
                    m["adopted"].get("numerator", m["adopted"])["dimension"] == "capacity",
                    f"{mid}: expected adopted vessel capacity")
            require(not any("permitted_use" in other["impact"] and
                            any(t["record_id"] == mid for t in other["targets"])
                            for other in record["qualifications"]),
                    f"{mid}: existing use limit")
        require(binding(record, index, q, ids, literals) == step["binding"],
                f"{key}: changed evidence, reasoning or posting")
        note = index[q["reasoning_ref"]]
        extra = step["adopted"]
        require(len(set(extra)) == len(extra) and set(extra) <= set(ids)
                and all({"record_id": m, "field": "/adopted"} not in q["targets"] for m in extra)
                and isinstance(step["append"], str) and
                (not step["append"] or step["append"].strip()),
                f"{key}: invalid scope extension")
        require(not any(other is not q and other["reasoning_ref"] == note["id"]
                        for other in record["qualifications"]) or not step["append"],
                f"{key}: shared reasoning")
        for mid in extra:
            resolve_target(index, {"record_id": mid, "field": "/adopted"})
        checked.append((q, note, step))

    changes = []
    for q, note, step in checked:
        q["impact"].append("permitted_use")
        q["targets"].extend({"record_id": mid, "field": "/adopted"} for mid in step["adopted"])
        if step["append"]:
            note["text"] += " " + step["append"]
        changes.append(dict(id=q["id"], measurements=step["ids"],
                            adopted=step["adopted"], append=step["append"]))
    return changes
