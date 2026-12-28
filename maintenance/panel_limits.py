"""Restrict caption reach to the reviewed local postings."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("panel_limits", key="rel")


def binding(ix, step):
    rel, claim = ix[step["rel"]], ix.get(step["claim"])
    note = ix[claim["reasoning_ref"]] if claim else None
    ids = list(dict.fromkeys([rel["subject_id"], *rel["scope_refs"], *step["scope"]]))
    context = [(k, ix[k]["evidence"]) for k in ids]
    return digest(encode([{k: v for k, v in step.items() if k != "pin"}, rel, claim, note,
                          context, [ix[k] for k in step["refs"]]]))


def _prepare(ix, text, step):
    rel = ix[step["rel"]]
    action, scope, key = step["mode"], step["scope"], step["claim"]
    current = rel.get("scope_refs")
    subject = rel["subject_id"]
    require(rel["type"] == "unclassified" and current and step["refs"]
            and set(step["refs"]) <= text.keys() and set(rel["evidence"]) <= set(step["refs"])
            and binding(ix, step) == step["pin"], "changed panel or decision")
    if action == "place":
        entry = ix[subject]
        members = entry["membership"]
        require(not scope and members["state"] == "complete"
                and members["member_measurement_ids"] == [ix[e]["measurements"][0]["id"] for e in current]
                and all(ix[e]["places"][0]["ref"] == entry["places"][0]["ref"] for e in current)
                and dict(record_id=members["id"], field="/member_measurement_ids") in ix[key]["targets"]
                and ix[key]["support"] == "well_supported", "changed subtotal or place")
        return
    require(scope == [subject] or (set(scope) < set(current) and
            [e for e in current if e in scope] == scope), "not a local restriction")
    target = dict(record_id=rel["id"], field="/scope_refs")
    if action == "local":
        require(scope and "la2-ia3" in rel["native_label"] and key not in ix
                and "reason_" + key not in ix, "unexpected deficit claim")
    elif action == "candidate":
        q = ix[key]
        options = q["alternatives"]["options"]
        require(q["support"] == "ambiguous" and "engar" in rel["native_label"]
                and len(options) == 2 and any(
                    a["value"] == subject and a["target"]["field"] == "/object_id"
                    and ix[a["target"]["record_id"]]["object_id"] is None
                    for o in options for a in o["assignments"]), "changed farmer options")
    else:
        require(action == "stock" and rel["native_label"] == "gub-ba libir-am3" and scope
                and ix[key]["support"] == "well_supported" and ix[key]["targets"] == [target],
                "changed standing caption")
        q = ix[step["branch"]]
        first, second = q["alternatives"]["options"]
        require(q["support"] == "ambiguous" and q["targets"] == [target]
                and first["assignments"] == [dict(target=target, value=current)]
                and second["assignments"] == [dict(target=target, value=step["other"])]
                and step["other"] and set(step["other"]).isdisjoint(current),
                "changed old-stock alternatives")


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    require(len({step["rel"] for step in plan}) == len(plan) ==
            len({step["claim"] for step in plan}), "duplicate panel")
    for step in plan:
        _prepare(ix, text, step)
    events = []
    for step in plan:
        rel, key, mode = ix[step["rel"]], step["claim"], step["mode"]
        if mode != "place":
            if step["scope"]:
                rel["scope_refs"] = list(step["scope"])
            else:
                del rel["scope_refs"]
            if mode == "stock":
                option = ix[step["branch"]]["alternatives"]["options"][0]
                option["assignments"][0]["value"] = list(step["scope"])
        if mode == "local":
            note = dict(id="reason_" + key, premise_refs=[])
            record["reasoning"].append(note)
            record["qualifications"].append(dict(
                id=key, support="well_supported", impact=["meaning", "permitted_use"],
                targets=[dict(record_id=rel["id"], field="/scope_refs")], reasoning_ref=note["id"]))
        else:
            note = ix[ix[key]["reasoning_ref"]]
        note.update(text=step["text"], evidence_refs=list(dict.fromkeys(
            [*note.get("evidence_refs", []), *step["refs"]])))
        events.append(dict(id=rel["id"], assessment=key, reason=note["id"]))
    return events
