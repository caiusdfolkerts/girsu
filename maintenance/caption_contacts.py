"""Preserve local caption parties when the complete relation extent is held."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("caption_contacts", key="relation", group="rows")


def _prepare(record, ix, literals, step):
    key, qid = step["relation"], step["claim"]
    rel, claim = ix[key], ix[qid]
    group, link, who = (ix[step[k]] for k in ("caption", "link", "person"))
    role, ev = step["role"], step["anchor"]
    words = step["literal"].split()
    require(group in record["entries"] and group["kind"] == "group"
            and not group.get("group_members") and not group.get("measurements")
            and group["participants"] == [link] and link["role"] == role
            and group["evidence"] == link["evidence"] == [ev]
            and link["ref"] == who["id"] and who in record["mentions"]
            and who["kind"] == "person" and group["part_id"] == who["part_id"]
            and who["literal"] in words and literals[ev] == step["literal"]
            and {s["line"] for a in [ev, *who["evidence"]] for s in ix[a]["spans"]} == {step["line"]},
            f"{key}: changed party or caption")
    target = dict(record_id=key, field="/scope_refs")
    require(rel in record["relations"] and rel["type"] == "unclassified"
            and rel["subject_id"] == group["id"] and ev in rel["evidence"]
            and step["literal"] in rel["native_label"].splitlines()
            and claim in record["qualifications"] and claim["support"] == "ambiguous"
            and claim["targets"] == [target] and claim["alternatives"]["exhaustive"] is False,
            f"{key}: changed scope or assessment")
    # Compatibility only. The ATF and prior interpretation supply the positive reading.
    scope = step["postings"]
    choices = [o["assignments"] for o in claim["alternatives"]["options"]]
    require(len(choices) >= 2 and all(len(c) == 1 and c[0]["target"] == target
                                      and c[0]["value"] for c in choices)
            and len(set(scope)) == len(scope) > 0
            and set(scope) == (set(rel["scope_refs"]).intersection(
                *(c[0]["value"] for c in choices)) - {group["id"]})
            and any(set(c[0]["value"]) - {group["id"]} > set(scope) for c in choices),
            f"{key}: changed local scope or possible extensions")
    guarded = {group["id"], link["id"], who["id"], *scope}
    for q in record["qualifications"]:
        if q["support"] != "well_supported" or q.get("alternatives"):
            require(not any(t["record_id"] in guarded and t["field"] in
                            {"/ref", "/role", "/participants", "/part_id", "/kind"}
                            for t in q["targets"]), f"{key}: disputed party")
    if role == "custodian":
        # Preserve one named group role. Individual allocations gain no custodian.
        prior = ix[step["premise"]]
        require(prior in record["qualifications"] and prior["support"] == "well_supported"
                and not prior.get("alternatives")
                and prior["targets"] == [dict(record_id=link["id"], field="/role")]
                and words[-1] == "i3-dab5" and group["action"]["type"] == "custody"
                and group["action"]["state"] == "stated" and len(scope) > 1,
                f"{key}: changed administrative group")
        ref, use = group["id"], "associated_person"
    else:
        require(not step["premise"] and len(scope) == 1
                and ((role == "intermediary" and words[0] == "giri3")
                     or (role == "recipient" and words[-1] == "ib2-dab5"
                         and group["action"]["type"] == "receipt")
                     or (role == "supervisor" and words[0] == "nu-banda3")),
                f"{key}: changed local role")
        ref, use = who["id"], role
    anchors = step["evidence"]
    require(ev in anchors and step["reason"].strip() and len(set(anchors)) == len(anchors)
            and set(ix[claim["reasoning_ref"]]["evidence_refs"]) <= set(anchors) <= literals.keys(),
            f"{key}: missing evidence")
    pending = []
    for eid in scope:
        e = ix[eid]
        refs = e["evidence"]
        require(e in record["entries"] and e["part_id"] == group["part_id"]
                and e["kind"] == "detail" and e.get("measurements") and refs
                and set(refs) <= set(anchors)
                and max(s["line"] for k in refs for s in ix[k]["spans"]) < step["line"]
                and all(a["ref"] not in (group["id"], who["id"]) and a["role"] != use
                        for a in e["participants"])
                and (role != "custodian" or (e["action"]["type"] == "allocation"
                     and [a["role"] for a in e["participants"]] == ["beneficiary"])),
                f"{key}: changed or already attached posting")
        pending.append((e, dict(id=f"contact_{key}_{eid}", ref=ref, role=use,
                                evidence=[*refs, ev])))
    require(all(k not in ix for k in ["q_contact_" + key, "reason_contact_" + key,
                                       *(p["id"] for _, p in pending)]), f"{key}: duplicate decision")
    return pending


def repair(record, plan, original):
    rows = plan["rows"]
    require(rows and plan["pin"] == digest(encode([record, rows]))
            and len({step["relation"] for step in rows}) == len(rows)
            and sum(len(s["postings"]) for s in rows) == len({k for s in rows for k in s["postings"]}),
            "changed or repeated closing clause")
    ix = local_index(record)
    literals, _ = _witness(record["document"], original)
    pending = [_prepare(record, ix, literals, step) for step in rows]
    changes = []
    for step, links in zip(rows, pending, strict=True):
        key = step["relation"]
        why, qid = "reason_contact_" + key, "q_contact_" + key
        targets = []
        for e, p in links:
            e["participants"].append(p)
            targets.extend(dict(record_id=p["id"], field=k) for k in ("/ref", "/role"))
            changes.append(dict(id=p["id"], entry=e["id"], assessment=qid))
        record["reasoning"].append(dict(id=why, evidence_refs=list(step["evidence"]),
            premise_refs=[step["premise"]] if step["premise"] else [], text=step["reason"]))
        record["qualifications"].append(dict(
            id=qid, support="well_supported", reasoning_ref=why, targets=targets,
            impact=["meaning", "evidence_dependence", "permitted_use"]))
    return changes
