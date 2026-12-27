"""Keep ATF cancellations in the evidence and out of operative calendar keys."""

import re

from .calendar_keys import _spelling
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("calendar_deletions", key=0)


def _key(text):
    # A whole determinative or a hyphenated sign can be the cancelled unit.
    cleaned = re.sub(r"\{<<[^<>]+>>\}|-<<[^<>]+>>(?=-|\{|\s|$)|<<[^<>]+>>", "", text)
    require(cleaned != text, "missing editorial cancellation")
    return _spelling(cleaned)


def repair(record, plan, original):
    index = local_index(record)
    ev, _ = _witness(record["document"], original)
    changes = []
    for key, field, old, new, ref, qid, grounds in plan:
        date = index[key]
        target = dict(record_id=key, field="/" + field)
        claims = [q for q in record["qualifications"] if target in q["targets"]]
        literal = old if old != new else ev[ref]
        require(date["kind"] == "calendar" and field in {"month_name", "year_formula"}
                and grounds.strip() and date[field] == old and ref in date["evidence"]
                and literal in ev[ref] and _key(literal) == new,
                f"{key}: changed or unsupported calendar reading")
        if qid:
            q = index[qid]
            reason = index[q["reasoning_ref"]]
            require(claims == [q] and q["support"] == "well_supported" and "alternatives" not in q
                    and ref in reason["evidence_refs"], f"{key}: changed assessment")
        else:
            qid, rid = "deletion_" + key, "reason_deletion_" + key
            require(not claims and qid not in index and rid not in index, f"{key}: competing assessment")
            q = dict(id=qid, targets=[target], reasoning_ref=rid, support="well_supported",
                     impact=["evidence_dependence"])
            reason = dict(id=rid, evidence_refs=[ref], premise_refs=[])
            record["qualifications"].append(q)
            record["reasoning"].append(reason)
        marks = q.setdefault("reading_marks", [])
        if not any(t["condition"] == "editorial_deletion" and ev[t["evidence_ref"]] in ev[ref] for t in marks):
            marks.append(dict(condition="editorial_deletion", evidence_ref=ref))
        reason["text"] = grounds
        date[field] = new
        changes.append(dict(id=key, field=field, prior=old, result=new, claim=qid))
    return changes
