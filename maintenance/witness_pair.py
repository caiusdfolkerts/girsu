"""Index the two individually identified witnesses under their existing caption."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("witness_pair", key="entry")


def _pin(record, step):
    ix = local_index(record)
    keys = [step["entry"], *step["actors"], *step["relations"], *step["evidence"]]
    return digest(encode([record["document"]["source_version"],
                          {k: v for k, v in step.items() if k != "pin"}, [ix[k] for k in keys]]))


def repair(record, plan, original):
    require(len(plan) == 1, "expected one witness clause")
    step, = plan
    ix = local_index(record)
    doc = record["document"]
    text, lines = _witness(doc, original)
    e = ix[step["entry"]]
    action = e.get("action") or {}
    label, n = "lu2-inim-ma-bi-me", step["line"]
    names = ["sag-{d}nanna-tuku", "kal-la-mu"]
    roles = e.get("participants") or []
    require(doc["source_id"] == "P110927" and doc["document_type"] == "legal_record"
            and n == 22 and 22 <= len(lines) and step["reason"].strip()
            and step["pin"] == _pin(record, step)
            and [line_tokens(lines[i - 1]) for i in range(20, 23)] == [[v] for v in [*names, label]]
            and line_tokens(lines[18])[:2] == ["1(disz)", "nin-du10-ga"]
            and e in record["entries"] and action.get("native_label") == label
            and action["type"] == "other" and action["state"] == "stated"
            and len(roles) == 3 and roles[0]["ref"] == "m13"
            and ix["m13"]["literal"] == "nin-du10-ga" and roles[0]["role"] == "document_party"
            and [p["id"] for p in roles[1:]] == step["links"]
            and [p["ref"] for p in roles[1:]] == step["actors"],
            "changed legal clause or parties")
    require(len(step["evidence"]) == 4 and len(action["evidence"]) == 1,
            "changed witness anchors")
    first, p1, p2, pred = step["evidence"]
    require(action["evidence"] == [pred] and roles[0]["evidence"] == [first]
            and text[pred] == label and ix[pred]["spans"] == [dict(line=n, token_start=0, token_end=1)]
            and [r["id"] for r in record["relations"] if r.get("native_label") == label
                 and e["id"] in (r.get("scope_refs") or [])] == step["relations"]
            and len(step["relations"]) == 2, "changed witness scope")
    for i, p in enumerate(roles[1:]):
        m = ix[p["ref"]]
        rel = ix[step["relations"][i]]
        ref = (p1, p2)[i]
        require(p["role"] == "document_party" and "native_label" not in p
                and m in record["mentions"] and m["kind"] == "person"
                and m["part_id"] == e["part_id"] and p["evidence"] == m["evidence"] == [ref]
                and ix[ref]["spans"] == [dict(line=20 + i, token_start=0, token_end=1)]
                and text[ref] == m["literal"] == m["search_form"] == names[i]
                and rel["subject_id"] == m["id"] and rel["scope_refs"] == [e["id"]]
                and rel["type"] == "unclassified" and rel["evidence"] == [pred]
                and rel["value"] == dict(code="unclassified", native_term=label),
                "different witness or conflicting native relation")
    protected = {e["id"], action["id"], *step["actors"], *step["links"], *step["relations"]}
    for q in record["qualifications"]:
        require(not any(t["record_id"] in protected for t in q["targets"])
                and not any(z["target"]["record_id"] in protected
                            for opt in q.get("alternatives", {}).get("options", [])
                            for z in opt["assignments"]), "prior or competing witness assessment")
    editor = RecordBuilder._for_edit(record, original, namespace="witness_pair")
    qid = editor.qualify([dict(record_id=k, field="/role") for k in step["links"]],
                         "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                         step["reason"], step["evidence"], premise_refs=step["relations"])
    changes = []
    for p in roles[1:]:
        before = p.copy()
        p.update(role="witness", evidence=[*p["evidence"], pred])
        changes.append(dict(id=p["id"], prior=before, result=p.copy(), assessment=qid))
    return changes
