"""Separate reviewed personal-name and unnamed-holder readings from lexical keys.

Only /kind varies. A companion, parent, child, source or other human party can
remain explicit without the document settling how that party is designated.
"""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import local_index


def decisions():
    return decisions_for("mention_classes", key="id")


def _pin(record, ix, step):
    key, qid = step["id"], step["claim"]
    members = [key]
    claims = [qid]
    extra = []
    if "repeat" in step:
        # The adjacent Lu-Enki designation is repeated in full. Resolve the
        # reading of its parent expression jointly, with no new identity edge.
        require(record["document"]["source_id"] == "P107050" and key == "m7"
                and qid == "q2" and step["repeat"] == ["m23", "q5"]
                and ix["rel18"].get("members") == ["m6", "m22"], "changed parent pair")
        members.append("m23")
        claims.append("q5")
        extra = [ix[k] for k in ("m6", "m22", "rel18", "q6", "reason6")]
    names = [ix[m] for m in members]
    qs = [ix[k] for k in claims]
    reasons = [ix[q["reasoning_ref"]] for q in qs]
    refs = {ref for m in names for ref in m["evidence"]}
    raw = encode(record)

    def tokens(keys):
        return {(sp["line"], pos) for k in keys for sp in ix[k]["spans"]
                for pos in range(sp["token_start"], sp["token_end"])}

    for m, q, reason in zip(names, qs, reasons, strict=True):
        target = dict(record_id=m["id"], field="/kind")
        require(m in record["mentions"] and m["kind"] in ("person", "unnamed_role_holder", None)
                and q in record["qualifications"] and "alternatives" not in q
                and any(t["record_id"] == m["id"] and t["field"] in ("/kind", "/search_form")
                        for t in q["targets"])
                and all(o == q or target not in o["targets"] for o in record["qualifications"]),
                "changed or competing kind decision")
        # No assessment is reused as another inference's premise. In particular
        # the two assessments on the repeated designation must be independent.
        mentions = 1 + (q["id"] in record["document"]["important_uncertainty"])
        require(raw.count(encode(q["id"]).strip()) == mentions
                and raw.count(encode(reason["id"]).strip()) == 2,
                "dependent designation assessment")
        refs.update(reason["evidence_refs"])
        require(tokens(m["evidence"]) and tokens(m["evidence"]) <= tokens(reason["evidence_refs"]),
                "detached designation")
    links = [(e["id"], p) for e in record["entries"] for p in (e.get("participants") or [])
             if p["ref"] in members]
    relations = [z for z in record["relations"] if set(members).intersection(
        [z.get("subject_id"), z.get("object_id"), *(z.get("members") or [])])]
    require((links or relations) and all(z["type"] not in ("title", "local_coreference")
                                        for z in relations), "different human context")
    return digest(encode([record["document"]["source_version"], names, qs, reasons, extra,
                          links, relations, [ix[k] for k in sorted(refs)],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original, namespace="designation_kind")
    ix = local_index(record)
    seen = set()
    for step in plan:
        ids = [step["id"]] + step.get("repeat", [])[:1]
        require(seen.isdisjoint(ids) and step["pin"] == _pin(record, ix, step),
                "different designation assessment")
        seen.update(ids)
    edits = []
    for step in plan:
        key = step["id"]
        q = ix[step["claim"]]
        reason = ix[q["reasoning_ref"]]
        ids = [key] + step.get("repeat", [])[:1]
        targets = [dict(record_id=m, field="/kind") for m in ids]
        before = [ix[m]["kind"] for m in ids]
        for m in ids:
            ix[m]["kind"] = None
        options = [dict(id=editor.new_id("option"),
                        assignments=[dict(target=t.copy(), value=v) for t in targets])
                   for v in ("person", "unnamed_role_holder")]
        alternatives = dict(exhaustive=False, options=options)
        if q["targets"] == targets[:1]:
            if "repeat" in step:
                record["qualifications"].remove(ix["q5"])
                record["reasoning"].remove(ix["reason5"])
                reason.update(evidence_refs=ix["reason6"]["evidence_refs"].copy(), text=step["text"])
            q.update(targets=targets, support="ambiguous", null_reason="unresolved",
                     alternatives=alternatives)
            assessment = q["id"]
        else:
            if targets[0] in q["targets"]:
                q["targets"].remove(targets[0])
            if "lexical" in step:
                require(q["targets"] == [dict(record_id=key, field="/search_form")]
                        and ix[key]["search_form"] == ix[key]["literal"], "different intact key")
                q["support"] = "well_supported"
                q.pop("null_reason", None)
                reason["text"] = step["lexical"]
            assessment = editor.qualify(targets, "ambiguous", ["meaning", "permitted_use"],
                                        step["text"], reason["evidence_refs"].copy(),
                                        null_reason="unresolved", alternatives=alternatives)
        edits.append(dict(id=key, prior=before, assessment=assessment, targets=targets))
    editor.refresh()
    return edits
