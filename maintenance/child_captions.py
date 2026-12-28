"""Preserve a parent designation while withholding a disputed individual child."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("child_captions", key="relation")


def _pin(record, ix, lines, step):
    key, n, refs = step["relation"], step["line"], step["refs"]
    z = ix[key]
    child, parent = ix[z["subject_id"]], ix[z["object_id"]]
    require(z in record["relations"] and z["type"] == "child_of"
            and child in record["mentions"] and child["kind"] in {"person", None}
            and parent in record["mentions"] and parent["kind"] in {"person", "unnamed_role_holder"}
            and child["id"] == step["child"] and parent["id"] == step["parent"]
            and child["id"] != parent["id"] and step["text"].strip(),
            f"{key}: changed filial endpoints")
    group, = z["scope_refs"]
    anchor, = z["evidence"]
    require(ix[group] in record["entries"] and ix[group]["kind"] == "group"
            and ix[group]["evidence"] == [anchor]
            and "group_members" not in ix[group] and encode(record).count(encode(key).strip()) == 1,
            f"{key}: independent assessment or existing membership")
    def positions(obj):
        return {p["line"] for a in obj["evidence"] for p in ix[a]["spans"]}
    words = line_tokens(lines[n - 1])
    preceding = line_tokens(lines[n - 2])
    require(words[0] == "dumu" and positions(z) == positions(parent) == {n}
            and refs[-1] == anchor and len(refs) >= 3
            and [next(iter(positions(dict(evidence=[a])))) for a in refs] == list(range(n - len(refs) + 1, n + 1))
            and all(len(ix[a]["spans"]) == 1 for a in refs), f"{key}: changed caption context")
    if preceding == ["dumu-ni-me"]:
        require(positions(child) == {n - 2}, f"{key}: changed intervening caption")
    else:
        require(words[-1] == "ba-usz2-me" and positions(child) == {n - 1},
                f"{key}: changed plural clause")
    local = [r for r in record["relations"] if r["type"] == "child_of"
             and positions(r).intersection(range(n - len(refs) + 1, n + 1))]
    grounds = [ix[q] for q in step["grounds"]]
    require(grounds and all(q in record["qualifications"] and q["reasoning_ref"] in ix for q in grounds),
            f"{key}: missing related readings")
    doc = record["document"]
    basis = [doc["source_id"], doc["source_version"], local, child, parent, ix[group],
             [ix[a] for a in refs], grounds, [ix[q["reasoning_ref"]] for q in grounds]]
    return digest(encode([basis, {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len(plan) == len({p["relation"] for p in plan}), "empty or duplicate kin claim")
    for p in plan:
        require(_pin(record, ix, lines, p) == p["pin"], "changed subject assessment")
    editor = RecordBuilder._for_edit(record, original, namespace="child_caption")
    events = []
    for p in plan:
        key = p["relation"]
        target = dict(record_id=key, field="/subject_id")
        option = dict(id=editor.new_id("candidate"),
                      assignments=[dict(target=target.copy(), value=p["child"])])
        ix[key]["subject_id"] = None
        qid = editor.qualify([target], "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
                             p["text"], p["refs"], null_reason="unresolved",
                             premise_refs=[ix[q]["reasoning_ref"] for q in p["grounds"]],
                             alternatives=dict(exhaustive=False, options=[option]))
        events.append(dict(id=key, assessment=qid, targets=[target]))
    return events
