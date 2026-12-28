"""Surface documentary use limits on the quantities actually read in isolation."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("witness_use", key="claim")


def binding(r, p):
    ix = local_index(r)
    doc = r["document"]
    hosts = [[e["id"], e["part_id"], e.get("membership")] for e in r["entries"]
             if any(m["id"] in p["measures"] for m in e.get("measurements") or ())]
    keys = p["measures"] + p["premises"] + p["evidence"]
    keys += [ix[k]["reasoning_ref"] for k in p["premises"]]
    keys += [ix[k]["subject_ref"] for k in p["measures"] if ix[k].get("subject_ref")]
    return digest(encode([doc["source_id"], doc["source_version"], hosts, [ix[k] for k in keys],
                          {k: v for k, v in p.items() if k != "binding"}]))


def _shared(ms, ix, literals):
    require(len(ms) == 2 and all(m["function"] == "amount" for m in ms)
            and ms[0]["adopted"] == ms[1]["adopted"]
            and ms[0]["adopted"]["dimension"] == "capacity"
            and ms[0]["evidence"] == ms[1]["evidence"]
            and [ix[m["subject_ref"]]["type_id"] for m in ms] == ["beer", "bread"]
            and any("kasz ninda" in literals[k] for k in ms[0]["evidence"]),
            "changed paired allowance")
    a, b = [m["expression"]["terms"] for m in ms]
    require(len(a) == len(b) == 1 and a[0]["evidence"] == b[0]["evidence"],
            "the two capacities no longer share one coefficient")


def _panel(p, ix, owners):
    ids = p["measures"]
    rows = [owners[k] for k in ids]
    require(len({e["part_id"] for e in rows}) == 1
            and all(ix[k]["function"] == "amount" for k in ids),
            "changed inline panel")
    assessed = {t["record_id"] for q in p["premises"] if "permitted_use" in ix[q]["impact"]
                for t in ix[q]["targets"]}
    if p["kind"] == "series":
        require(all(e["kind"] == "total" and (k in assessed or e["id"] in assessed)
                    for k, e in zip(ids, rows)), "unassessed parallel series")
        return
    split = p["contributors"]
    members = []
    require(0 < split < len(ids), "missing recap")
    for k in ids[split:]:
        mem = owners[k].get("membership") or {}
        require(owners[k]["kind"] == "total" and mem.get("state") == "complete"
                and mem.get("target_measurement_ref") == k and mem["id"] in assessed,
                "changed recap tier")
        members.extend(mem["member_measurement_ids"])
    require(sorted(members) == sorted(ids[:split]), "different recap contributors")


def repair(record, plan, original):
    literal, _ = _witness(record["document"], original)
    ix = local_index(record)
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    require(plan and len(plan) == len({p["claim"] for p in plan}), "duplicate use restriction")
    touched = set()
    for p in plan:
        key, ids = p["claim"], p["measures"]
        require(key not in ix and "why_" + key not in ix and ids and len(ids) == len(set(ids))
                and not touched.intersection(ids) and set(ids) <= owners.keys()
                and binding(record, p) == p["binding"], f"{key}: changed or repeated quantities")
        touched.update(ids)
        require(p["premises"] and all(ix[k] in record["qualifications"]
                and ix[k]["support"] == "well_supported" and "alternatives" not in ix[k]
                for k in p["premises"]), f"{key}: changed assessment")
        ms = [ix[k] for k in ids]
        require(p["text"].strip() and set(p["evidence"]) <= literal.keys()
                and all(m["adopted"] and set(m["evidence"]) <= set(p["evidence"])
                        for m in ms), f"{key}: missing evidence or held quantity")
        require(not any("permitted_use" in q["impact"] and set(ids) <=
                        {t["record_id"] for t in q["targets"] if t["field"] == "/adopted"}
                        for q in record["qualifications"]), f"{key}: already protected")
        kind = p["kind"]
        if kind == "shared":
            _shared(ms, ix, literal)
        elif kind in {"series", "tier"}:
            _panel(p, ix, owners)
        else:
            require(kind in {"witness", "recap", "conditional", "secondary"}
                    and {ix[owners[k]["part_id"]]["kind"] for k in ids} == {"tablet", "envelope"},
                    f"{key}: missing witness side")
        if kind == "recap":
            mem = owners[ids[-1]].get("membership") or {}
            require(mem.get("state") == "complete" and mem.get("target_measurement_ref") == ids[-1]
                    and mem.get("member_measurement_ids") ==
                    [m["id"] for m in ms[:-1] if m["function"] == "amount"],
                    f"{key}: changed documentary membership")
        if kind == "secondary":
            require(all(m["function"] is None for m in ms), "changed secondary function")
    changes = []
    for p in plan:
        key = p["claim"]
        targets = [dict(record_id=k, field="/adopted") for k in p["measures"]]
        record["qualifications"].append(dict(id=key, support="well_supported",
            impact=["permitted_use"], targets=targets, reasoning_ref="why_" + key))
        record["reasoning"].append(dict(id="why_" + key, text=p["text"],
            evidence_refs=p["evidence"].copy(), premise_refs=p["premises"].copy()))
        changes.append(dict(id=key, assessment=key, targets=targets))
    return changes
