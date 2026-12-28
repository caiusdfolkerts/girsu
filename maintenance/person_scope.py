"""Limit comparison caveats to their bearing on attested local designations.

The old explanations, including their inherited identity limits, survive
verbatim. No new identity or lexical reading follows from a supported kind.
"""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import local_index


def decisions():
    return decisions_for("person_scope", key="claim")


def _pin(record, ix, step):
    q = ix[step["claim"]]
    note = ix[q["reasoning_ref"]]
    require(q in record["qualifications"] and q["support"] in {"ambiguous", "unresolved"}
            and "permitted_use" in q["impact"]
            and not {"alternatives", "null_reason", "reading_marks"}.intersection(q)
            and note in record["reasoning"] and note["text"].strip()
            and not note["premise_refs"], "different qualification")
    ids = step["people"]
    people = [ix[m] for m in ids]
    targets = [dict(record_id=m, field="/kind") for m in ids]
    require(ids and len(set(ids)) == len(ids) and all(t in q["targets"] for t in targets)
            and all(m in record["mentions"] and m["kind"] == "person"
                    and m["literal"] and m["literal"] == m["search_form"]
                    and not set("[]#?!<>").intersection(m["literal"]) for m in people),
            "different or dependent personal designation")
    extra = [t for t in q["targets"] if t not in targets]
    if step["mode"] == "narrow":
        require(extra and not step["basis"], "no remaining qualified interpretation")
    else:
        require(step["mode"] == "use" and step["basis"].strip(), "missing grounds")
        for t in extra:
            obj = ix[t["record_id"]]
            if t["field"] == "/value":
                require(obj in record["relations"] and obj["type"] == "title"
                        and obj["subject_id"] in ids and obj["value"]["code"] == "unclassified",
                        "different office")
            else:
                require(t["field"] == "/participants" and obj in record["entries"]
                        and len(obj["participants"]) == 1 and obj["participants"][0]["ref"] in ids
                        and obj["participants"][0]["role"] in {"supervisor", "referenced_document_party"},
                        "different office attachment")

    def tokens(refs):
        return {(sp["line"], j) for k in refs for sp in ix[k]["spans"]
                for j in range(sp["token_start"], sp["token_end"])}

    covered = tokens(note["evidence_refs"])
    require(all(tokens(m["evidence"]) and tokens(m["evidence"]) <= covered for m in people),
            "name outside cited passage")
    related = [z for z in record["relations"] if set(ids).intersection(
        [z.get("subject_id"), z.get("object_id"), *(z.get("members") or [])])]
    posts = [(e["id"], p) for e in record["entries"]
             for p in (e.get("participants") or []) if p["ref"] in ids]
    others = [o for o in record["qualifications"] if o != q
              and any(t in o["targets"] for t in targets)]
    require(not any("alternatives" in o or "null_reason" in o for o in others),
            "competing personal reading")
    for item in (q, note):
        require(encode(record).count(encode(item["id"]).strip()) == 2,
                "dependent qualification or explanation")
    refs = {k for m in people for k in m["evidence"]}.union(note["evidence_refs"])
    return digest(encode([record["document"]["source_version"], people, q, note, posts, related,
                          others, [ix[k] for k in sorted(refs)], [ix[t["record_id"]] for t in extra],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original, namespace="person_scope")
    ix = local_index(record)
    require(plan and len({s["claim"] for s in plan}) == len(plan)
            and all(_pin(record, ix, s) == s["pin"] for s in plan), "changed local assessment")
    edits = []
    for step in plan:
        q = ix[step["claim"]]
        edits.append(dict(id=q["id"], prior=q["support"], people=step["people"]))
        if step["mode"] == "narrow":
            for key in step["people"]:
                q["targets"].remove(dict(record_id=key, field="/kind"))
        else:
            q.update(support="well_supported", impact=["permitted_use"])
            note = ix[q["reasoning_ref"]]
            note["text"] = step["basis"] + " " + note["text"]
    editor.refresh()
    return edits
