"""Preserve an assigned charge separately from payment and its future counterpart."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("assigned_charges", key="entry")


def binding(r, step):
    ix = local_index(r)
    e = ix[step["entry"]]
    keys = [step["cue"], step["claim"], step["marker"]]
    keys.extend(p["ref"] for p in e.get("participants", []))
    q = ix[step["claim"]]
    keys.extend(m["evidence_ref"] for m in q.get("reading_marks", []))
    return digest(encode([r["document"]["source_version"], e, [ix[k] for k in keys],
                          ix[q["reasoning_ref"]], {k: v for k, v in step.items() if k != "pin"}]))


def _check(r, ix, lines, text, step):
    n, cue = step["line"], step["cue"]
    e, marker, q = (ix[step[k]] for k in ("entry", "marker", "claim"))
    note = ix[q["reasoning_ref"]]
    phrase = text[cue]
    words = line_tokens(lines[n - 1])
    require(n > 0 and words[-len(phrase.split()):] == phrase.split()
            and ix[cue]["spans"] == [dict(line=n, token_start=len(words) - len(phrase.split()),
                                          token_end=len(words))]
            and e in r["entries"] and q in r["qualifications"] and binding(r, step) == step["pin"],
            "changed charge or basis")
    act = e.get("action")
    require(not any(t["record_id"] == e["id"] and t["field"].startswith("/action")
                    or act and t["record_id"] == act["id"]
                    for claim in r["qualifications"] for t in claim["targets"]),
            "independent predicate assessment")
    require(not any(z is not e and z.get("action") and any(
                sp["line"] == n for k in z["action"]["evidence"] for sp in ix[k]["spans"])
                for z in r["entries"]), "charge already indexed")
    if marker in r["relations"]:
        require(marker["type"] == "unclassified" and marker["subject_id"] == e["id"]
                and marker["native_label"] == phrase and marker["evidence"] == [cue],
                "changed charge scope")
    if phrase == "ugu2-a ga2-ga2-dam#":
        require(marker in r["relations"] and marker["scope_refs"] == [e["id"]]
                and e["kind"] == "group" and e["evidence"] == [cue] and "action" not in e
                and "measurements" not in e and "participants" not in e
                and q["support"] == "ambiguous" and len(q["alternatives"]["options"]) == 2
                and q["targets"] == [dict(record_id=marker["id"], field="/scope_refs")]
                and "Only the instruction itself is secure" in note["text"],
                "changed instruction or disputed scope")
        mark, = q["reading_marks"]
        ref = mark["evidence_ref"]
        require(mark["condition"] == "damaged" and text[ref] == "ga2-ga2-dam#"
                and ix[ref]["spans"] == [dict(line=n, token_start=1, token_end=2)],
                "changed qualification on the prospective form")
        return e, "intended", [cue, ref]
    m, = e["measurements"]
    require(e["kind"] == "detail" and m["function"] == "amount" and act
            and act["type"] == "reference" and act["state"] == "stated"
            and act["evidence"] == e["evidence"] == m["evidence"]
            and phrase.startswith("ugu2 "), "independent operation on posting")
    require(phrase.endswith(" ba-a-gar"), "unexpected charge predicate")
    p, = e["participants"]
    require(marker in r["relations"] and ix[m["subject_ref"]]["type_id"] == "barley"
            and p["role"] == "document_party" and phrase.split()[1] == ix[p["ref"]]["literal"]
            and m["adopted"] and q["support"] == "well_supported" and "alternatives" not in q
            and q["targets"] == [dict(record_id=p["id"], field="/role")]
            and "places this native barley obligation" in note["text"]
            and set(m["evidence"]) <= set(note["evidence_refs"])
            and any(text[k].endswith(phrase) and any(sp["line"] == n for sp in ix[k]["spans"])
                    for k in note["evidence_refs"]), "changed named charge")
    return e, "source_asserts_completed", [*m["evidence"], cue]


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["entry"] for s in plan}) == len({s["line"] for s in plan}),
            "duplicate charge")
    checked = [_check(record, ix, lines, text, step) for step in plan]
    b = RecordBuilder._for_edit(record, original, namespace="charge")
    edits = []
    for step, (e, state, refs) in zip(plan, checked, strict=True):
        prior = e.get("action")
        key = prior["id"] if prior else b.new_id("action")
        e["action"] = dict(id=key, type="assessment", state=state, evidence=[step["cue"]])
        if step["cue"] not in e["evidence"] and not any(text[k].endswith(text[step["cue"]])
                                                       for k in e["evidence"]):
            e["evidence"].append(step["cue"])
        claim = ix[step["claim"]]
        premises = [claim["reasoning_ref"]] if claim["support"] == "well_supported" else []
        options = (dict(reading_marks=[claim["reading_marks"][0].copy()])
                   if state == "intended" else {})
        qid = b.qualify([dict(record_id=key, field=f) for f in ("/type", "/state")],
                        "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                        step["text"], refs, premise_refs=premises, **options)
        edits.append(dict(id=e["id"], prior=prior, result=e["action"], assessment=qid))
    return edits
