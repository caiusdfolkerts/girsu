"""Express the shared local scope of separately stored count and mass clauses."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("paired_weights", key="mass")


def binding(record, plan):
    index = local_index(record)
    doc = record["document"]
    rows = [[index[p["count"]], index[p["mass"]], [index[k] for k in p["anchors"]]]
            for p in plan]
    return digest(encode([doc["source_id"], doc["source_version"], rows,
                          [{k: v for k, v in p.items() if k != "binding"} for p in plan]]))


def repair(record, plan, original):
    doc = record["document"]
    require(plan and digest(original) == doc["source_version"]["sha256"]
            and plan[0]["binding"] == binding(record, plan), "changed pair or evidence")
    index = local_index(record)
    literal, _ = _witness(doc, original)
    inventory = doc["source_id"] == "P317778"
    qid, why = "q_weight_scope", "reason_weight_scope"
    require(qid not in index and why not in index and len(plan) == (22 if inventory else 1)
            and len({p[k] for p in plan for k in ("count", "mass")}) == 2 * len(plan),
            "repeated or incomplete panel")
    refs, relations, changes = [], [], []
    for p in plan:
        count, mass, anchors = p["count"], p["mass"], p["anchors"]
        a, b = index[count], index[mass]
        x, = a["measurements"]
        y, = b["measurements"]
        i, = a["items"]
        j, = b["items"]
        label = literal[p["anchor"]]
        rid = "rel_weight_" + mass
        require(rid not in index and a in record["entries"] and b in record["entries"]
                and a["kind"] == b["kind"] == ("detail" if inventory else "total")
                and a["part_id"] == b["part_id"] and a["evidence"][0] == anchors[0]
                and b["evidence"] == anchors and p["anchor"] in anchors
                and i["designation"] == j["designation"] and i["native_term_id"] == j["native_term_id"]
                and x["subject_ref"] == i["id"] and y["subject_ref"] == j["id"]
                and x["function"] == y["function"] == "amount"
                and (x["adopted"] or {}).get("dimension") == "count"
                and (y["adopted"] is None if doc["source_id"] == "P133805"
                     else (y["adopted"] or {}).get("dimension") == "mass"),
                f"{mass}: owner, designation or dimension changed")
        if inventory:
            require(" gurdub " in label and "-ta" not in label and "..." not in label,
                    f"{mass}: rate or broken posting")
        else:
            require("ki-la2" in label and "tug2 hi-a" in literal[anchors[0]],
                    f"{mass}: changed recap")
        require(not any({count, mass} <= {r.get("subject_id"), r.get("object_id"),
                                          *r.get("scope_refs", ())} for r in record["relations"]),
                f"{mass}: existing joint relation")
        refs.extend(anchors)
        relations.append(dict(id=rid, type="unclassified", native_label=label,
                              value=dict(code="unclassified", native_term=label),
                              subject_id=mass, scope_refs=[count], evidence=anchors.copy()))
        changes.append(dict(id=rid, mass=mass, count=count))
    if inventory:
        require(literal["ev15"].endswith("gu2-ta") and literal["ev20"].endswith("gu2-ta"),
                "changed rate contrast")
        refs.extend(["ev15", "ev20"])
    record["relations"].extend(relations)
    record["qualifications"].append(dict(id=qid, support="well_supported",
        impact=["meaning", "evidence_dependence", "permitted_use"], reasoning_ref=why,
        targets=[dict(record_id=r["id"], field="/scope_refs") for r in relations]))
    record["reasoning"].append(dict(id=why, text=plan[0]["text"],
                                   evidence_refs=refs, premise_refs=[]))
    return changes
