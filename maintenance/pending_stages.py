"""Keep explicit future predicates distinct from account captions and completion."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("pending_stages", key="line")


READINGS = {
    "return": ("obligation", "su-su-dam", "obligation", "owed"),
    "bringing": ("obligation", "tum3-dam", "obligation", "owed"),
    "document": ("document_requirement", "tum3-dam", "document_requirement", "intended"),
    "animals": ("reference", "su-su-dam", "obligation", "owed"),
    "charge": ("reference", "ga2-ga2-dam", "assessment", "intended"),
}


def binding(doc, ix, step):
    e, q = ix[step["entry"]], ix[step["basis"]]
    note = ix[q["reasoning_ref"]]
    rel = ix.get(step.get("relation"))
    refs = set(e["evidence"] + e["action"]["evidence"] + note["evidence_refs"])
    return digest(encode([doc["source_id"], doc["source_version"], e, q, note, rel,
                          [ix[r] for r in sorted(refs)],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, ix, text, lines, step):
    k, n, family = step["entry"], step["line"], step["family"]
    e, q = ix[k], ix[step["basis"]]
    a, note = e["action"], ix[q["reasoning_ref"]]
    old, ending, typ, state = READINGS[family]
    words = line_tokens(lines[n - 1])
    require(n > 0 and words and " ".join(words) == step["words"]
            and words[-1].translate(str.maketrans("", "", "#?]")) == ending
            and step["reason"].strip() and step["phrase"] in note["text"]
            and e in record["entries"] and q in record["qualifications"]
            and q["support"] == "well_supported" and "alternatives" not in q
            and (a["type"], a["state"]) == (old, "stated")
            and binding(record["document"], ix, step) == step["pin"],
            f"{k}: changed predicate or assessment")

    def hits(ref):
        return any(z["line"] == n and z["token_start"] < len(words) == z["token_end"]
                   and "character_start" not in z for z in ix[ref]["spans"])

    ref = step["marker"]
    require(ref in a["evidence"] and hits(ref) and text[ref].split()[-1] == words[-1]
            and any(hits(r) for r in note["evidence_refs"])
            and not any(hits(r) for other in record["entries"] if other != e
                        for r in (other.get("action") or {}).get("evidence", [])),
            f"{k}: missing or competing stage")
    if family == "return":
        require(e.get("measurements") and ref in note["evidence_refs"]
                and (a["evidence"] == [ref] or
                     (a["evidence"] == ["ev8", ref] and text["ev8"] == "in-da-gal2"
                      and lines[n].strip() == "#tr.en: it is to be repaid;")),
                f"{k}: changed return posting")
    if family in {"bringing", "document"}:
        require(a["evidence"] == [ref] and text[ref] == "tum3-dam"
                and any(hits(r) and text[r] == step["words"] for r in note["evidence_refs"]),
                f"{k}: detached bringing")
    if family == "bringing":
        require(words == ["ka5-a-mu", "tum3-dam"] and not e.get("measurements")
                and "unstated object" in note["text"], f"{k}: changed object scope")
    if family == "document":
        require(words[0:2] == ["kiszib3", "ur-dun"] and
                dict(record_id=a["id"], field="/type") in q["targets"],
                f"{k}: changed document requirement")

    rel = ix.get(step.get("relation"))
    if family in {"animals", "charge"}:
        require(rel in record["relations"] and rel["type"] == "unclassified"
                and rel["evidence"] == [ref] and ref in note["evidence_refs"]
                and rel["native_label"] == text[ref] == step["words"]
                and dict(record_id=rel["id"], field="/value") in q["targets"],
                f"{k}: detached native clause")
    if family == "animals":
        require(rel["subject_id"] == k and e["evidence"] == a["evidence"] == [ref]
                and not e.get("measurements") and not e.get("participants")
                and words[-1] in {"su-su#-dam", "su-su-dam#?"}
                and (words[-1] != "su-su-dam#?" or
                     "prospective-return fragment" in ix[ix["q41"]["reasoning_ref"]]["text"]
                     and ix["q41"]["support"] == "well_supported"
                     and ref in ix[ix["q41"]["reasoning_ref"]]["evidence_refs"]),
                f"{k}: changed animal posting")
    if family == "charge":
        require(words == ["ugu2", "[...", "ga2-ga2-dam]"] and rel["scope_refs"] == ["entry66"]
                and ix["entry66"] in record["entries"] and ix["entry66"]["part_id"] == e["part_id"]
                and ix[rel["subject_id"]]["kind"] is None
                and "pending_charge" not in ix and "act_pending_charge" not in ix,
                f"{k}: changed assessment scope")

    protected = {a["id"], k}
    if rel:
        protected.add(rel["id"])

    def competes(t):
        return t["record_id"] in protected and (t["record_id"] != k or
                                               t["field"].startswith("/action"))

    for claim in record["qualifications"]:
        require(not any(competes(t) and (claim["support"] != "well_supported"
                     or t["field"] in {"/state", "/action/state", "/scope_refs"})
                     for t in claim["targets"])
                and not any(competes(x["target"]) for opt in claim.get("alternatives", {}).get("options", [])
                            for x in opt["assignments"]), f"{k}: competing assessment")
    return e, q, rel, typ, state, list(dict.fromkeys([ref, *note["evidence_refs"]]))


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["entry"] for s in plan}) == len({s["line"] for s in plan}),
            "empty or overlapping stages")
    pending = [_check(record, ix, text, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="pending_stage")
    changes = []
    for step, (e, q, rel, typ, state, refs) in zip(plan, pending):
        a = e["action"]
        change = dict(id=a["id"], prior=[a["type"], a["state"]], result=[typ, state])
        targets, marks = [], []
        if step["family"] == "charge":
            added = dict(id="pending_charge", kind="group", part_id=e["part_id"],
                         evidence=[step["marker"]], action=dict(id="act_pending_charge",
                         type=typ, state=state, evidence=[step["marker"]]))
            record["entries"].append(added)
            rel["scope_refs"] = [*rel["scope_refs"], added["id"]]
            targets.append(dict(record_id=rel["id"], field="/scope_refs"))
            change.update(added=added["id"], relation=rel["id"])
            a = added["action"]
            marks.append(dict(condition="restored", evidence_ref=step["marker"]))
        else:
            a.update(type=typ, state=state)
        if step["family"] == "animals":
            n = step["line"]
            end = len(line_tokens(lines[n - 1]))
            mark = editor.anchor(n, end - 1, end)
            marks.append(dict(condition="damaged", evidence_ref=mark))
            if step["words"].endswith("?"):
                marks.append(dict(condition="queried", evidence_ref=mark))
            refs = list(dict.fromkeys([*refs, mark]))
        if step["family"] in {"animals", "charge"}:
            targets.append(dict(record_id=a["id"], field="/type"))
        targets.append(dict(record_id=a["id"], field="/state"))
        impact = ["meaning", "permitted_use"]
        if marks:
            impact.append("evidence_dependence")
        basis = [q["id"]]
        if step["family"] == "animals" and step["words"].endswith("?"):
            basis.append("q41")
        change["assessment"] = editor.qualify(targets, "well_supported", impact, step["reason"],
                                             refs, premise_refs=basis,
                                             **({"reading_marks": marks} if marks else {}))
        changes.append(change)
    return changes
