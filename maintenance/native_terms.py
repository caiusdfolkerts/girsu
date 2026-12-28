"""Rebind selected purpose and office terms to evidence in the same witness."""

from .storage import decisions_for, require
from .validator import _witness, local_index
from .validator.native import attested
from .validator.titles import TITLE_CODES


def decisions():
    return decisions_for("native_terms", key=1)


def _conditional(index, ev, rel, claim, choice, term):
    q = index[claim]
    opt, = (o for o in q["alternatives"]["options"] if o["id"] == choice)
    target = dict(record_id=rel["id"], field="/value")
    assignment, = opt["assignments"]
    refs = rel["evidence"] + index[q["reasoning_ref"]]["evidence_refs"]
    require(rel["type"] == "title" and q["support"] == "ambiguous"
            and q["targets"] == [target] and assignment["target"] == target
            and assignment["value"] == {"native_term": term, "code": "unclassified"}
            and attested(term, [ev[k] for k in refs]), f"{claim}: changed title candidate")
    assignment["value"]["code"] = TITLE_CODES[term]
    return dict(id=choice, claim=claim, prior="unclassified", result=TITLE_CODES[term])


def shared(record, plan, original):
    """Shorten a shared purpose to its attested common cue, keeping every original anchor."""
    (key, old, cue, ref, line, count, reason), = plan
    index = local_index(record)
    evidence, _ = _witness(record["document"], original)
    purpose = index[key]
    refs = purpose["evidence"]
    links = [link for entry in record["entries"] for link in entry.get("purposes") or []
             if link["ref"] == key]
    require(len(links) == count > 1 and not purpose["entity_refs"]
            and ref in refs and index[ref]["spans"][0]["line"] == line
            and cue in evidence[ref].split() and cue in old.split(),
            f"{key}: changed purpose links or common term")
    return repair(record, [["purpose", key, old, cue, refs, reason]], original)


def repair(record, plan, original):
    index = local_index(record)
    ev, _ = _witness(record["document"], original)
    purposes = {p["id"] for p in record["document"].get("purposes", [])}
    targeted = {(t["record_id"], t["field"]) for q in record["qualifications"] for t in q["targets"]}
    edits = []
    for kind, key, old, new, refs, grounds in plan:
        obj = index[key]
        require(grounds.strip(), f"{key}: missing grounds")
        if kind == "option":
            edits.append(dict(_conditional(index, ev, obj, old, new, refs), reason=grounds))
            continue
        if kind == "purpose":
            require(key in purposes and (key, "/native_term") not in targeted,
                    f"{key}: changed or separately assessed purpose")
            value = obj
        else:
            require(kind == "title" and obj["type"] == "title" and obj["value"]
                    and (old == new or not {(key, "/value"), (key, "/value/native_term")} & targeted),
                    f"{key}: changed or separately assessed office")
            value = obj["value"]
        prior = obj["evidence"]
        require(value["native_term"] == old and (old != new or prior != refs)
                and len(set(refs)) == len(refs) and [k for k in refs if k in prior] == prior
                and attested(new, [ev[k] for k in refs]), f"{key}: unsupported term or lost evidence")
        edits.append(dict(id=key, prior=old, result=new, evidence_before=prior,
                          evidence_after=refs, reason=grounds))
        value["native_term"] = new
        obj["evidence"] = refs.copy()
    return edits
