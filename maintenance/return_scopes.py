"""Connect a separate prospective return to its single measured receipt."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("return_scopes", key="stage")


def binding(record, step):
    ix = local_index(record)
    keys = [step["receipt"], step["stage"], *step["basis"], *step["refs"]]
    keys.extend(ix[q]["reasoning_ref"] for q in step["basis"])
    if step["existing"]:
        keys.append(step["existing"])
    return digest(encode([record["document"]["source_version"], [ix[k] for k in keys],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, step, ix, text, lines):
    h, k, z = step["receipt"], step["stage"], step["existing"]
    e, f = ix[h], ix[k]
    require(step["pin"] == binding(record, step) and step["reason"].strip()
            and e in record["entries"] and f in record["entries"] and e["part_id"] == f["part_id"]
            and [i["id"] for i in record["entries"] if i["part_id"] == e["part_id"]
                 and i.get("measurements")] == [h]
            and [m["function"] for m in e["measurements"]] == ["amount"]
            and "measurements" not in f, "changed principal or return")
    a, b = e["action"], f["action"]
    amount, verb, cue = step["refs"][:3]
    require(e["measurements"][0]["evidence"] == [amount] and a["evidence"] == [verb]
            and b["evidence"] == [cue] and a["type"] == "receipt"
            and a["state"] == "source_asserts_completed"
            and text[verb] in {"szu ba-ti", "szu ba-an-ti#"}
            and ((b["state"] == "owed" and b["type"] in {"obligation", "return", "other"}
                  and text[cue] in {"su-su-dam", "gur-bi su-su", "gur-bi su-su-dam",
                                    "gur-bi [su-su-dam]"})
                 or (b["state"] == "intended" and b["type"] == "return"
                     and text[cue] in {"gi4-gi4-de3#", "sze ki-ba ga2-ga2-dam"})),
            "changed predicate or completion")
    n = step["line"]
    require(n > 0 and {p["line"] for p in ix[cue]["spans"]} == {n}
            and " ".join(line_tokens(lines[n - 1])) == step["words"]
            and step["words"] in {text[cue], "sze ur5 su-su-dam"}
            and all(q in record["qualifications"] and q["support"] == "well_supported"
                    and "alternatives" not in q for q in (ix[t] for t in step["basis"])),
            "changed clause or assessment")
    for rel in record["relations"]:
        ids = {rel.get("subject_id"), rel.get("object_id"), *(rel.get("scope_refs") or []),
               *(rel.get("members") or [])}
        require(not {h, k} <= ids, "receipt already connected")
    if z:
        rel = ix[z]
        require(rel in record["relations"] and rel["type"] == "unclassified"
                and rel["subject_id"] in {h, k} and "scope_refs" not in rel
                and "value" in rel and (cue in rel["evidence"] or
                    (rel["native_label"] == "sze ur5" and step["words"] == "sze ur5 su-su-dam"
                     and any(text[p] == "sze ur5" and ix[p]["spans"][0]["line"] == n
                             for p in rel["evidence"]))), "changed native relation")
    else:
        require("return_scope_" + k not in ix and not any(
            t["type"] == "unclassified" and cue in t["evidence"] for t in record["relations"]),
            "existing caption")
        rel = dict(id="return_scope_" + k, type="unclassified", subject_id=k,
                   evidence=[cue], native_label=text[cue],
                   value=dict(code="unclassified", native_term=text[cue]))
    return rel, [k if rel["subject_id"] == h else h]


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({p["stage"] for p in plan}) == len({p["receipt"] for p in plan}),
            "empty or duplicate pair")
    pending = [_check(record, p, ix, text, lines) for p in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="return_scope")
    edits = []
    for step, (rel, scope) in zip(plan, pending):
        if not step["existing"]:
            record["relations"].append(rel)
        rel["scope_refs"] = scope
        extra = {"reading_marks": step["marks"]} if step["marks"] else {}
        q = editor.qualify([dict(record_id=rel["id"], field="/scope_refs")], "well_supported",
                           ["meaning", "evidence_dependence", "permitted_use"], step["reason"],
                           step["refs"], premise_refs=step["basis"], **extra)
        edits.append(dict(id=rel["id"], added=not step["existing"], result=scope, assessment=q))
    return edits
