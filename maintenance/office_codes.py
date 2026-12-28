"""Index an adopted title independently of its bearer and any posting role."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index
from .validator.titles import TITLE_CODES


def decisions():
    return decisions_for("office_codes", key=0)


def marked(record, plan, original):
    """The same V1 codes apply to accepted, explicitly qualified edition readings."""
    return repair(record, plan, original, marked_reading=True)


def repair(record, plan, original, *, marked_reading=False):
    index = local_index(record)
    evidence, _ = _witness(record["document"], original)
    held, disputed = set(), set()
    for q in record["qualifications"]:
        if q["support"] == "well_supported" and "alternatives" not in q:
            continue
        targets = list(q["targets"])
        for option in q.get("alternatives", {}).get("options", []):
            targets.extend(a["target"] for a in option["assignments"])
        for target in targets:
            field = target["field"]
            if field == "/subject_id":
                held.add(target["record_id"])
            if field == "/value" or field.startswith("/value/"):
                disputed.add(target["record_id"])

    edits = []
    for key, *step in plan:
        obj = index[key]
        if len(step) == 3:
            qid, binding, text = step
            claim = index[qid]
            require(edits and claim["reasoning_ref"] == key and text.strip() and text != obj["text"]
                    and digest(encode([claim, obj])) == binding, f"{key}: changed title assessment")
            obj["text"] = text
            edits.append(dict(id=key, field="text", assessment=qid))
            continue
        old, code, term, bearer, anchors, grounds = step
        require(obj["type"] == "title" and obj["value"] == dict(code=old, native_term=term)
                and obj["subject_id"] == bearer and (bearer is None) == (key in held)
                and key not in disputed and grounds.strip()
                and anchors and anchors == {ref: evidence[ref] for ref in obj["evidence"]},
                f"{key}: expected unchanged, adopted title evidence")
        office = "nu-banda3" if term == "nu-[banda3]" else term
        if term in {"sagi\n{d}gu3-de2-a", "sagi {d}nin-gir2-su"}:
            require(term == "\n".join(evidence[k] for k in obj["evidence"]),
                    f"{key}: changed title complement")
            office = "sagi"
        if marked_reading:
            office = term.translate(str.maketrans("", "", "[]#!?<>"))
            require(office != term and term in " ".join(anchors.values()) and "<<" not in term,
                    f"{key}: changed marked title")
        require((old == "unclassified" or (old, term) == ("administrator", "nu-banda3"))
                and code and TITLE_CODES.get(office) == code,
                f"{key}: unsupported office classification")
        obj["value"]["code"] = code
        edits.append(dict(id=key, field="value/code", prior=old, result=code, reason=grounds))
    return edits


def compared(record, plan, original):
    """Cite the parallel office and retain the actual marks on both readings."""
    titles, assessments = plan
    edits = marked(record, titles, original)
    index = local_index(record)
    for edit, (qid, prior, refs, marks) in zip(edits, assessments, strict=True):
        q = index[qid]
        reason = index[q["reasoning_ref"]]
        key = edit["id"]
        require(digest(encode([q, reason])) == prior and q["support"] == "well_supported"
                and q["targets"] == [dict(record_id=key, field="/value")]
                and set(reason["evidence_refs"]) <= set(refs) and marks
                and all(m in marks for m in q.get("reading_marks", []))
                and all(m["evidence_ref"] in index[key]["evidence"] and m["evidence_ref"] in refs
                        for m in marks), f"{key}: changed office or assessment")
        reason.update(text=edit["reason"], evidence_refs=refs)
        q["reading_marks"] = marks
        edit["assessment"] = qid
    return edits
