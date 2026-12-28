"""Restrict additive use of separately written short and longer account representations."""

from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("period_guards")


def repair(record, plan, original):
    index = local_index(record)
    evidence, _ = _witness(record["document"], original)
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    measures = {k: index[k] for k in owners}
    items = {x["id"]: x for e in record["entries"] for x in e.get("items") or ()}
    memberships = {m["target_measurement_ref"]: set(m.get("member_measurement_ids") or ())
                   for e in record["entries"] if (m := e.get("membership"))}
    prior_guards = [{a["record_id"] for a in q["targets"] if a["field"] == "/adopted"}
                    for q in record["qualifications"] if "permitted_use" in q["impact"]]
    result = []
    for ids, refs, premises, reason in plan:
        key = ids[0]
        claim, note = "q_period_guard_" + key, "reason_period_guard_" + key
        require(len(ids) >= 2 and len(ids) == len(set(ids)) and set(ids) <= measures.keys()
                and claim not in index and note not in index and reason.strip(),
                f"{key}: changed or repeated guard")
        require(refs and len(refs) == len(set(refs)) and set(refs) <= evidence.keys()
                and len(premises) == len(set(premises)) and set(premises) <= index.keys()
                and not set(premises).intersection(evidence),
                f"{key}: changed evidence or premises")
        require(not any(set(ids) <= targets for targets in prior_guards),
                f"{key}: already governed jointly")
        for mid in ids:
            m = measures[mid]
            require(m["function"] == "amount" and m.get("expression") and not m.get("derivation")
                    and owners[mid]["kind"] != "calculation"
                    and (m.get("adopted") or {}).get("dimension") == "capacity"
                    and set(m["evidence"]) <= set(refs),
                    f"{mid}: expected a separately written capacity")
        types = {items[measures[mid]["subject_ref"]]["type_id"] for mid in ids}
        require(len(types) == 1 and not types.intersection({None, "unclassified"})
                and not any(set(ids) - {mid} <= memberships.get(mid, set()) for mid in ids),
                f"{key}: changed subjects or already complete member list")
        require(not any(q["support"] != "well_supported" and any(
            t["record_id"] in ids and t["field"] in ("/adopted", "/function", "/subject_ref")
            for t in q["targets"]) for q in record["qualifications"]),
            f"{key}: held measure")
        record["reasoning"].append(dict(id=note, text=reason, evidence_refs=list(refs),
                                        premise_refs=list(premises)))
        record["qualifications"].append(dict(id=claim, support="well_supported",
            impact=["evidence_dependence", "permitted_use"], reasoning_ref=note,
            targets=[dict(record_id=mid, field="/adopted") for mid in ids]))
        index[claim] = record["qualifications"][-1]
        index[note] = record["reasoning"][-1]
        prior_guards.append(set(ids))
        result.append(dict(id=key, assessment=claim, measurements=list(ids)))
    return result
