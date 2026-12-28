"""Carry specific assessments of restored or queried body captions to their role fields."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("seal_claims", key="claim")


def _targets(record, ix, lines, step):
    q = ix[step["claim"]]
    reason = ix[q["reasoning_ref"]]
    name = ix[step["actor"]]
    relation = ix[step["relation"]]
    line = step["line"]
    words = list(line_tokens(lines[line - 1]))
    links = step["links"]
    require(words == step["words"] and words[0] in {
        "[kiszib3]", "[kiszib3?]", "kiszib3#?", "kiszib3?"
    } and words[1] == name["literal"], "changed queried or supplied caption")
    require(name in record["mentions"] and name["kind"] == "person"
            and any(s["line"] == line and s["token_start"] == 1
                    for ref in name["evidence"] for s in ix[ref]["spans"]),
            "changed named occurrence")
    require(relation in record["relations"] and relation["type"] == "unclassified"
            and relation["subject_id"] == name["id"]
            and relation["native_label"] in (words[0], "kiszib3")
            and any(s["line"] == line and s["token_start"] == 0
                    for ref in relation["evidence"] for s in ix[ref]["spans"]),
            "changed literal documentary attribution")
    require(q in record["qualifications"] and q["support"] in {"well_supported", "ambiguous"}
            and "alternatives" not in q and "null_reason" not in q
            and digest(encode([q, reason])) == step["pin"],
            "changed assessment or interpretation")
    pairs = [(e, p) for e in record["entries"] for p in e.get("participants", [])
             if p.get("ref") == name["id"] and e["id"] in
             relation.get("scope_refs", [relation.get("object_id")])]
    require(links and [p["id"] for e, p in pairs] == links
            and len({e["id"] for e, p in pairs}) == len(links)
            and all(p["role"] == "document_party" and e["part_id"] == name["part_id"]
                    and any(s["line"] == line and s["token_start"] == 0 and s["token_end"] >= 2
                            for ref in p["evidence"] for s in ix[ref]["spans"])
                    and set(p["evidence"]) <= set(reason["evidence_refs"]) for e, p in pairs),
            "different party or posting")
    require(all(any(t["record_id"] in (relation["id"], p["id"])
                    and t["field"] in ("/ref", "/value", "/type", "/scope_refs")
                    for t in q["targets"]) for e, p in pairs), "detached assessment")
    targets = [dict(record_id=k, field="/role") for k in links]
    require(not any(t in targets or (t["field"] == "/participants"
                    and any(t["record_id"] == e["id"] for e, p in pairs))
                    for other in record["qualifications"] for t in other["targets"]),
            "existing role or participant assessment")
    return targets


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len(plan) == len({step["claim"] for step in plan})
            and sum(len(step["links"]) for step in plan) ==
            len({key for step in plan for key in step["links"]}), "duplicate assessment")
    pending = [_targets(record, ix, lines, step) for step in plan]
    changes = []
    for step, targets in zip(plan, pending, strict=True):
        q = ix[step["claim"]]
        q["targets"].extend(targets)
        changes.append(dict(id=q["id"], targets=targets, line=step["line"]))
    return changes
