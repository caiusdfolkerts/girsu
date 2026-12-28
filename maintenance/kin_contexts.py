"""Limit documentary context at reviewed breaks in family rosters."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("kin_contexts", key="caption")


def _pin(record, ix, lines, step):
    key, n, cut = step["caption"], step["line"], step["boundary"]
    caption = ix[key]
    anchor, = caption["evidence"]
    span, = ix[anchor]["spans"]
    require(caption["type"] == "unclassified" and caption in record["relations"]
            and "dumu" in caption["native_label"] and span["line"] == n
            and 0 < cut < n and step["text"].strip(), f"{key}: changed caption")
    entries = [ix[k] for k in caption["scope_refs"]]
    require(len(entries) > 1 and all(e in record["entries"] and e["kind"] in {"detail", "group"}
                                    for e in entries), f"{key}: changed posting")
    positions = {}
    for entry in entries:
        ref, = entry["evidence"]
        pos, = {s["line"] for s in ix[ref]["spans"]}
        positions[entry["id"]] = pos
    keep = [k for k, i in positions.items() if cut < i <= n]
    require(keep == step["keep"] and len(keep) < len(entries) and max(positions.values()) <= n
            and (not keep or max(positions.values()) >= n - 1), f"{key}: changed boundary")
    peers = [r for r in record["relations"] if r["evidence"] == [anchor]]
    twins = [r for r in peers if r.get("scope_refs") == caption["scope_refs"]]
    require([r["id"] for r in twins] == step["relations"] and twins[0] == caption
            and (len(twins) == 1 or (len(twins) == 2 and twins[1]["type"] == "child_of"
                                    and twins[1]["object_id"] is None
                                    and "dumu" in lines[n - 1])), f"{key}: changed paired scope")
    claims = []
    for r in twins:
        target = dict(record_id=r["id"], field="/scope_refs")
        qs = [q for q in record["qualifications"] if target in q["targets"]]
        if not qs:
            require(r == caption and len(twins) == 2, f"{key}: unassessed scope")
            continue
        q, = qs
        require(set(q) == {"id", "impact", "reasoning_ref", "support", "targets"}
                and q["support"] in {"ambiguous", "well_supported"}
                and anchor in ix[q["reasoning_ref"]]["evidence_refs"]
                and all(t == target or (t["field"] == "/type" and ix[t["record_id"]] in peers)
                        for t in q["targets"]), f"{key}: changed assessment")
        claims.append(q)
    if not keep:
        require(len(twins) == 1 and len(claims[0]["targets"]) == 2
                and "broken" in lines[cut - 1] and cut == n - 1, f"{key}: unsupported omission")
    refs = list(dict.fromkeys([anchor] + [ix[k]["evidence"][0] for k in keep]))
    require(step["refs"] == refs and step["claims"] == [q["id"] for q in claims],
            f"{key}: changed assessment basis")
    doc = record["document"]
    basis = [doc["source_id"], doc["source_version"], lines[cut - 1:n], peers, entries, claims,
             [ix[q["reasoning_ref"]] for q in claims],
             [ix[a] for a in [anchor] + [e["evidence"][0] for e in entries]]]
    return digest(encode([basis, {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan, "empty kin review")
    seen = set()
    for step in plan:
        require(_pin(record, ix, lines, step) == step["pin"], "changed kin context")
        for key in step["relations"] + step["claims"] + [ix[q]["reasoning_ref"] for q in step["claims"]]:
            require(key not in seen, "overlapping kin review")
            seen.add(key)
    events = []
    for step in plan:
        key, refs, keep = step["caption"], step["refs"], step["keep"]
        for rid in step["relations"]:
            if keep:
                ix[rid]["scope_refs"] = list(keep)
            else:
                del ix[rid]["scope_refs"]
        for qid in step["claims"]:
            q = ix[qid]
            if not keep:
                q["targets"] = [t for t in q["targets"] if t["field"] != "/scope_refs"]
            elif len(step["relations"]) > len(step["claims"]):
                q["targets"].append(dict(record_id=key, field="/scope_refs"))
            note = ix[q["reasoning_ref"]]
            note["evidence_refs"] = list(refs)
            note["text"] = step["text"] + (" " + note["text"] if len(step["relations"]) > 1 else "")
        events.append(dict(id=key, relations=step["relations"], scope=keep, assessments=step["claims"]))
    return events
