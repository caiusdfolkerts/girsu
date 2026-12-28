"""Index the existing named associate of an assessed GAN2-gu4 group caption."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("field_parties", key="caption")


def support(record, ix, clause):
    host = ix[clause["subject_id"]]
    link, = host["participants"]
    keys = {clause["id"], host["id"], host["action"]["id"], link["id"], link["ref"]}
    return [q for q in record["qualifications"] if any(t["record_id"] in keys for t in q["targets"])]


def binding(record, ix, step):
    clause = ix[step["caption"]]
    host = ix[clause["subject_id"]]
    person = ix[step["person"]]
    facts = [[q, ix[q["reasoning_ref"]]] for q in support(record, ix, clause)]
    return digest(encode([clause, host, person, facts, step["reason"]]))


def _check(record, ix, text, lines, step):
    clause, person = ix[step["caption"]], ix[step["person"]]
    host = ix[clause["subject_id"]]
    link, = host["participants"]
    head, = clause["evidence"]
    name, = person["evidence"]
    n = step["line"]
    words = list(line_tokens(lines[n - 1]))
    label = " ".join(words)
    require(binding(record, ix, step) == step["pin"] and step["reason"].strip()
            and clause in record["relations"] and clause["type"] == "unclassified"
            and host in record["entries"] and host["kind"] == "group"
            and host["action"]["type"] == "reference" and host["action"]["evidence"] == [head]
            and host["evidence"] == link["evidence"] == [head]
            and link["role"] == "unclassified" and link["id"] == step["link"]
            and link["native_label"] == clause["native_label"] == text[head] == label
            and clause["value"] == dict(code="unclassified", native_term=label),
            f"{n}: changed field clause")
    require(person in record["mentions"] and person["kind"] == "person"
            and person["part_id"] == host["part_id"] and person["search_form"]
            and person["id"] == link["ref"] and person["literal"] == text[name]
            and n > 0 and words[:2] == ["GAN2-gu4", text[name]]
            and ix[head]["spans"] == [dict(line=n, token_start=0, token_end=len(words))]
            and ix[name]["spans"] == [dict(line=n, token_start=1, token_end=2)]
            and (len(words) == 2 or (len(words) == 4 and words[2] == "dumu"
                 and any(a["type"] == "child_of" and a.get("subject_id") == person["id"]
                         and a["evidence"] == [head] and ix[a["object_id"]]["literal"] == words[3]
                         for a in record["relations"])))
            and not any(a["type"] == "title" and a.get("subject_id") == person["id"]
                        for a in record["relations"]),
            f"{n}: changed named associate")
    claims = support(record, ix, clause)
    proof = ix[step["scope"]]
    require(proof in claims and dict(record_id=clause["id"], field="/scope_refs") in proof["targets"]
            and head in ix[proof["reasoning_ref"]]["evidence_refs"]
            and all(q["support"] == "well_supported" and "alternatives" not in q for q in claims)
            and clause["scope_refs"] and all(ix[k] in record["entries"]
                and ix[k]["part_id"] == host["part_id"]
                and all(span["line"] < n for ref in ix[k]["evidence"] for span in ix[ref]["spans"])
                for k in clause["scope_refs"]), f"{n}: changed scope or competing assessment")
    return link, [head, name]


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    pending = [_check(record, ix, text, lines, step) for step in plan]
    require(pending and len({p["id"] for p, refs in pending}) == len(plan), "Empty or repeated caption")
    editor = RecordBuilder._for_edit(record, original, namespace="field_party")
    edits = []
    for step, (p, refs) in zip(plan, pending):
        q = editor.qualify([dict(record_id=p["id"], field="/role")], "well_supported",
                           ["meaning", "evidence_dependence", "permitted_use"], step["reason"], refs)
        edits.append(dict(id=p["id"], prior=p.pop("native_label"),
                          result="associated_person", assessment=q))
        p["role"] = "associated_person"
    return edits
