"""Remove unrelated marker dependencies introduced by participant-array scope.

The caller checks the exact predecessor and runs attribution first. Earlier
documentary.attribute edits are still reproducible without these decisions.
"""
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("marker_scope")


# Assessed participant contexts, keyed by source and prior qualification.
_CONTEXT = {
    ("P110172", "q1"): "dabin flour is rations",
    ("P116022", "q3"): "granary phrase supplies the source",
    ("P116722", "q2"): "Ibbiza is the named referent",
    ("P132651", "q4"): "stationed at ki Geshi-ka",
    ("P133471", "q1"): "subsistence for workforce",
    ("P133701", "q4"): "first three-gur grain posting",
    ("P141866", "q3"): "loom-working weaver women",
    ("P204700", "q2"): "Ur-Igalim with the Udaa patronymic",
    ("P205747", "q5"): "Puzur-Inanna and Enlil-rabi locally associate",
}


def _scope(marker):
    return dict(record_id=marker, field="/scope_refs")


def _check(sid, step, ix, text):
    key, qid = step["relation"], step["q"]
    rel, q = ix[key], ix[qid]
    ref, cue = step["party"], step["line"]
    require(q["support"] == "well_supported" and not q.get("alternatives")
            and q["targets"].count(_scope(key)) == 1, f"{qid}: changed assessment")
    require(rel["type"] == "unclassified" and rel.get("subject_id") == ref
            and rel.get("scope_refs") and rel["native_label"].split()[0] in ("kiszib3", "kiszib3#")
            and any("kiszib3" in text[k] and any(s["line"] == cue for s in ix[k]["spans"])
                    for k in rel["evidence"])
            and any(s["line"] == cue for k in ix[ref]["evidence"] for s in ix[k]["spans"]),
            f"{key}: changed documentary clause")
    links = [p["id"] for e in rel["scope_refs"] for p in ix[e]["participants"]
             if p["ref"] == ref and p["role"] == "document_party"]
    require(links and links == step["links"] and len(links) == len(rel["scope_refs"])
            and not any(t["record_id"] in links for t in q["targets"]),
            f"{key}: direct role dependency or different links")
    hosts = [t["record_id"] for t in q["targets"] if t["field"] == "/participants"]
    require(set(hosts).intersection(rel["scope_refs"]), f"{qid}: no participant array")
    note = ix[q["reasoning_ref"]]["text"]
    if sid == "P110601":
        if note.startswith("The giri3 clause closes"):
            role = "intermediary"
        else:
            require(note.startswith("This ki ...-ta source clause closes"),
                    f"{qid}: check individual seal attribution")
            role = "source"
        require(all(any(p["role"] == role and p["ref"] != ref for p in ix[e]["participants"])
                    for e in hosts), f"{qid}: changed participant group")
    else:
        require((sid, qid) in _CONTEXT and _CONTEXT[sid, qid] in note,
                f"{qid}: unexpected participant context")


def _grain(ix, text):
    """Assess one closing source and document party separately from the return."""
    require("q_shared_docket" not in ix and "reason_shared_docket" not in ix
            and text["ev18"] == "ki lu2-{d}nin-gir2-su-ta"
            and text["ev19"] == "kiszib3 lu2-usz-gi-na"
            and ix["marker_link2"]["scope_refs"] == ["entry1", "entry2", "entry3", "entry4"],
            "P133701: changed closing clauses")
    targets = [_scope("marker_link2")]
    for i in range(4):
        for j, meaning in ((1, "source"), (2, "document_party")):
            key = "link" + str(5 * i + j)
            p = ix[key]
            require(p in ix["entry" + str(i + 1)]["participants"]
                    and p["role"] == meaning and p["ref"] == "m" + str(j),
                    f"{key}: changed party or role")
            targets.append(dict(record_id=key, field="/role"))
    q = dict(id="q_shared_docket", support="well_supported", targets=targets,
             impact=["meaning", "evidence_dependence", "permitted_use"],
             reasoning_ref="reason_shared_docket")
    reason = dict(id=q["reasoning_ref"], premise_refs=[],
                  evidence_refs=["ev21", "ev20", "ev24", "ev28", "ev26", "ev18", "ev19", "ev2"],
                  text="The four consecutive postings have individual captions followed by one "
                       "ki Lu-Ningirsu-ta and one kiszib3 Lu-usz-gina before the year. This "
                       "supports a common source and documentary attribution. The su-ga "
                       "wording remains local to the first posting. No independent receipt, "
                       "repeated sealing act or shared denomination follows.")
    return q, reason


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    text, _ = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len({(x["q"], x["relation"]) for x in plan}) == len(plan),
            "missing or repeated documentary dependency")
    for step in plan:
        _check(sid, step, ix, text)
    if sid == "P132651":
        common = ix["q7"]
        require(common["support"] == "well_supported" and not common.get("alternatives")
                and "supervisor and kiszib attribution" in ix[common["reasoning_ref"]]["text"]
                and _scope("marker_link5") not in common["targets"]
                and ix["marker_link5"]["scope_refs"] == ["entry1", "entry2", "entry3"]
                and text["ev9"] == "kiszib3 lu2-gu-la",
                "P132651: changed labor assessment")
    elif sid == "P133701":
        q, reason = _grain(ix, text)
    edits = []
    for step in plan:
        key = step["relation"]
        ix[step["q"]]["targets"].remove(_scope(key))
        edit = dict(id=key, qualification=step["q"], removed=_scope(key), reason=step["reason"])
        if sid == "P132651":
            common["targets"].append(_scope(key))
            edit["assessed_by"] = common["id"]
        elif sid == "P133701":
            record["qualifications"].append(q)
            record["reasoning"].append(reason)
            edit["assessed_by"] = q["id"]
        edits.append(edit)
    return edits
