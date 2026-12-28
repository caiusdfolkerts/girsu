"""Preserve direct panel associations while holding disputed earlier extensions."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("panel_minima", key="relation")


def _check(record, index, literals, step):
    key, minimum, extra = (step[k] for k in ("relation", "secure", "disputed"))
    relation, support, branch = index[key], index[minimum], index[extra]
    caption = index[relation["subject_id"]]
    actor, = caption["participants"]
    who = index[actor["ref"]]
    targets = [dict(record_id=key, field="/scope_refs")]
    scope = step["postings"]
    require(relation in record["relations"] and relation["type"] == "unclassified"
            and relation["scope_refs"] == scope and len(set(scope)) == len(scope) > 0
            and caption in record["entries"] and caption["kind"] == "group"
            and actor["id"] == step["party"] and actor["role"] == step["role"]
            and actor["role"] in {"associated_person", "custodian"}
            and actor["ref"] == step["person"] and who in record["mentions"]
            and who["kind"] == "person" and who["part_id"] == caption["part_id"]
            and relation["evidence"] == actor["evidence"] == caption["evidence"]
            and len(actor["evidence"]) == 1
            and literals[actor["evidence"][0]] == step["caption"],
            f"{key}: changed closing clause")
    require(support in record["qualifications"] and support["support"] == "well_supported"
            and targets[0] in support["targets"] and not support.get("alternatives")
            and branch in record["qualifications"] and branch["support"] == "ambiguous"
            and branch["targets"] == targets and not branch["alternatives"]["exhaustive"],
            f"{key}: changed minimum or competing assessment")
    options = branch["alternatives"]["options"]
    choices = [o["assignments"] for o in options]
    require(len(choices) == 2 and all(len(c) == 1 and c[0]["target"] == targets[0]
                                    and set(scope) <= set(c[0]["value"]) for c in choices)
            and any(set(scope) < set(c[0]["value"]) for c in choices),
            f"{key}: alternative excludes the local panel")
    refs = actor["evidence"]
    line = index[refs[0]]["spans"][0]["line"]
    require(line == step["line"] and step["reason"].strip(), f"{key}: changed caption")
    if actor["role"] == "custodian":
        require(step["line"] == 25 and step["caption"] == "ur-mes i3-dab5"
                and caption["action"]["type"] == "custody" and scope == ["entry10"]
                and index["entry10"]["kind"] == "total", "different receipt context")
    else:
        require(caption["action"]["type"] == "status" and caption["action"]["state"] == "stated"
                and "measurements" not in caption, "different panel")
    guarded = {actor["id"], who["id"], caption["id"], *scope}
    for q in record["qualifications"]:
        if q["support"] == "well_supported" and not q.get("alternatives"):
            continue
        require(not any(t["record_id"] in guarded and t["field"] in
                        {"/role", "/kind", "/ref", "/participants", "/part_id"}
                        for t in q["targets"]), f"{key}: disputed local association")
    pending = []
    for eid in scope:
        e = index[eid]
        spans = [s for k in e["evidence"] for s in index[k]["spans"]]
        require(e in record["entries"] and e["part_id"] == caption["part_id"]
                and e["kind"] in {"detail", "total", "subtotal", "balance"}
                and spans and max(x["line"] for x in spans) < line
                and all(a["ref"] != actor["ref"] for a in e.get("participants") or [])
                and "panel_" + key + "_" + eid not in index,
                f"{key}: changed or already attached posting")
        pending.append(e)
    require(not any(x in index for x in ("q_panel_" + key, "reason_panel_" + key)),
            f"{key}: duplicate decision")
    return pending, actor, support


def repair(record, plan, original):
    index = local_index(record)
    text, _ = _witness(record["document"], original)
    pin = digest(encode(record))
    require(plan and all(step["prior"] == pin for step in plan)
            and len({step["relation"] for step in plan}) == len(plan),
            "different predecessor or duplicate panel")
    pending = [_check(record, index, text, step) for step in plan]
    changes = []
    for step, (entries, party, prior) in zip(plan, pending, strict=True):
        key = step["relation"]
        name = "panel_" + key
        targets = []
        refs = list(party["evidence"])
        for entry in entries:
            link = dict(id=name + "_" + entry["id"], ref=party["ref"], role=party["role"],
                        evidence=list(dict.fromkeys([*entry["evidence"], *party["evidence"]])))
            entry.setdefault("participants", []).append(link)
            targets.extend(dict(record_id=link["id"], field=path) for path in ("/ref", "/role"))
            refs.extend(entry["evidence"])
            changes.append(dict(id=link["id"], entry=entry["id"], assessment="q_" + name))
        record["qualifications"].append(dict(id="q_" + name, support="well_supported",
            impact=["meaning", "evidence_dependence", "permitted_use"], targets=targets,
            reasoning_ref="reason_" + name))
        record["reasoning"].append(dict(id="reason_" + name, evidence_refs=list(dict.fromkeys(refs)),
            premise_refs=[prior["id"]], text=step["reason"]))
    return changes
