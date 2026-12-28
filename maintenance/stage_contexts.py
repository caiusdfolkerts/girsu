"""Constrain operational clauses to their own stages or coordinated captions."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("stage_contexts", key="rel")


def binding(ix, step):
    rel, q = ix[step["rel"]], ix[step["claim"]]
    keys = [rel["subject_id"], *rel["scope_refs"], *step["scope"]]
    context = [[k, ix[k]["evidence"], ix[k].get("dates"), ix[k].get("measurements")]
               for k in dict.fromkeys(keys)]
    return digest(encode([{k: v for k, v in step.items() if k != "pin"}, rel, q,
                          ix[q["reasoning_ref"]], context, ix.get(step.get("peer")),
                          [ix[k] for k in step["refs"]]]))


def _prepare(ix, text, step, entries, targets):
    rel, q = ix[step["rel"]], ix[step["claim"]]
    scope, mode, refs = step["scope"], step["mode"], step["refs"]
    note = ix[q["reasoning_ref"]]
    require(rel["type"] == "unclassified" and rel["subject_id"] in entries
            and scope != rel.get("scope_refs") and len(set(scope)) == len(scope) >= 2
            and set(scope) <= entries and refs and set(refs) <= text.keys()
            and set(rel["evidence"]) <= set(refs) and step["text"].strip()
            and set(note["evidence_refs"]) <= set(refs)
            and binding(ix, step) == step["pin"], "changed context or decision")
    require(q["support"] == "well_supported" and "alternatives" not in q
            and q["targets"] == [dict(record_id=rel["id"], field="/scope_refs")]
            and targets[rel["id"]] == [q["id"]], "competing scope assessment")
    if mode == "coordinated":
        peer = ix[step["peer"]]
        require(rel["native_label"].startswith("u3 ") and "engar" in rel["native_label"]
                and peer["type"] == "unclassified" and peer["scope_refs"] == scope
                and set(rel["evidence"]) <= set(peer["evidence"])
                and set(peer["evidence"]) <= set(refs), "changed coordinated caption")
        return
    require("u4" in rel["native_label"] and (mode == "period" or set(scope) < set(rel["scope_refs"])),
            "changed operational clause")
    days = [k for k in scope if any(m["function"] == "duration"
                                   for m in ix[k].get("measurements") or [])]
    require(days and all(ix[k]["evidence"] == rel["evidence"] for k in days),
            "foreign duration")
    rest = [ix[k] for k in scope if k not in days]
    work = [e for e in rest if any(m["function"] == "relative_work"
                                   for m in e.get("measurements") or [])]
    if mode == "rotation":
        require(len(days) == len(rest) == 1 and any(
            x["role"] == "reference_date" and x["ref"] and set(x["evidence"]) <= set(refs)
            for x in rest[0].get("dates") or []), "missing dated work group")
    elif mode == "basis":
        require(len(days) == len(rest) == len(work) == 1 and work[0]["evidence"] == rel["evidence"],
                "changed work basis")
    elif mode == "period":
        require(len(days) == len(work) == 1 and "3(u)" in rel["native_label"]
                and all(set(e["evidence"]) <= set(refs) for e in rest), "changed period block")
    else:
        require(mode == "plough" and len(rest) == 3 and not work
                and all(not e.get("dates") for e in rest), "changed plough stage")


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    entries = {e["id"] for e in record["entries"]}
    targets = {}
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["field"] == "/scope_refs":
                targets.setdefault(target["record_id"], []).append(q["id"])
    require(plan and len(plan) == len({s["rel"] for s in plan}) ==
            len({ix[s["claim"]]["reasoning_ref"] for s in plan}), "repeated stage")
    for step in plan:
        _prepare(ix, text, step, entries, targets)
    events = []
    for step in plan:
        rel, q = ix[step["rel"]], ix[step["claim"]]
        note = ix[q["reasoning_ref"]]
        rel["scope_refs"] = list(step["scope"])
        note.update(text=step["text"], evidence_refs=list(step["refs"]))
        events.append(dict(id=rel["id"], assessment=q["id"], reason=note["id"]))
    return events
