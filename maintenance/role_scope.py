"""Carry a reviewed common-role restriction to the individual role fields."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("role_scope", key="actor")


def _role(words, role):
    if role == "supervisor":
        return any(word in {"ugula", "nu-banda3", "nu-banda3-gu4"} for word in words)
    if role == "intermediary":
        return "giri3" in words
    if role == "custodian":
        return words[-1] == "i3-dab5"
    if role == "source":
        return words[0] == "ki" and words[-1].endswith("-ta")
    if role == "recipient":
        return words[-2:] == ("szu", "ba-ti")
    if role == "document_party":
        return words[0] == "kiszib3"
    return False


def _prepare(record, ix, lines, step):
    actor = ix[step["actor"]]
    role, q = step["role"], ix[step["claim"]]
    note = ix[q["reasoning_ref"]]
    links = [(e, p) for e in record["entries"] for p in (e.get("participants") or [])
             if p.get("ref") == actor["id"] and p.get("role") == role]
    require(actor in record["mentions"] and actor["kind"] in {"person", "unnamed_role_holder", "collective"}
            and len(links) >= 2 and len({e["id"] for e, p in links}) == len(links)
            and all(e["part_id"] == actor["part_id"] for e, p in links)
            and [p["id"] for e, p in links] == step["links"], "changed role or passage")
    require(q["support"] == "well_supported" and "alternatives" not in q
            and all(dict(record_id=p["id"], field="/ref") in q["targets"] for e, p in links),
            "changed role assessment")
    require(digest(encode([actor, q, note, links])) == step["pin"], "changed participant scope")
    anchor, = links[0][1]["evidence"]
    span, = ix[anchor]["spans"]
    n = span["line"]
    words = line_tokens(lines[n - 1])
    require(n == step["line"] and list(words) == step["words"] and _role(words, role)
            and all(p["evidence"] == [anchor] for e, p in links)
            and all(z["line"] == n for ref in actor["evidence"] for z in ix[ref]["spans"])
            and any(z["line"] == n for ref in note["evidence_refs"] for z in ix[ref]["spans"]),
            "changed common caption")
    target_ids = {p["id"] for e, p in links}
    require(not any(t["record_id"] in target_ids and t["field"] == "/role"
                    for other in record["qualifications"] for t in other["targets"]),
            "existing role assessment")
    refs = list(dict.fromkeys([*note["evidence_refs"], anchor, *actor["evidence"],
                               *(ref for e, p in links for ref in e["evidence"])]))
    targets = [dict(record_id=p["id"], field="/role") for e, p in links]
    return targets, refs, note["id"]


def repair(record, plan, original):
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({step["actor"] for step in plan}), "duplicate role assessments")
    pending = [_prepare(record, ix, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="role_scope")
    edits = []
    for step, (targets, refs, premise) in zip(plan, pending):
        text = ("The same written clause supplies this role for the listed postings. "
                "These applications reuse one occurrence. They do not establish additional "
                "acts, separate attestations or an identity with a name elsewhere.")
        claim = editor.qualify(targets, "well_supported", ["permitted_use"], text, refs,
                               premise_refs=[premise])
        edits.append(dict(id=step["actor"], assessment=claim, targets=targets))
    return edits
