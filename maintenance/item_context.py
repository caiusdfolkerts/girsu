"""Rebind a word to its own posting or separate it from a contextual class.

A decision is specific to a cited source version. It cannot change a measure,
its subject or its interpretation. Only the stated lexical attachment and
supporting assessments change. A heading can apply to several local postings.
"""

from collections import defaultdict

from .storage import decisions_for, digest, encode, require
from .validator import _witness, extract_evidence, local_index, native_term_id


def decisions():
    return decisions_for("item_context", key=0, group="items")


def _grounds(record, index, step, keys):
    qid, reason, binding, targets, refs, text = step
    claims = [dict(record_id=k, field=path) for k, path in targets]
    require(text.strip() and refs and all(k in keys and path in ("/type_id", "/attributes/material/value")
                                         for k, path in targets), f"{qid}: unexpected item assessment")
    if binding:
        q, note = index[qid], index[reason]
        require(q["support"] == "well_supported" and "alternatives" not in q
                and q["reasoning_ref"] == reason and binding == digest(encode([q, note]))
                and sum(a["reasoning_ref"] == reason for a in record["qualifications"]) == 1
                and set(note["evidence_refs"]) <= set(refs) and not any(t in q["targets"] for t in claims),
                f"{qid}: changed or shared assessment")
        q["targets"].extend(claims)
        note.update(evidence_refs=refs, text=text)
    else:
        require(claims and qid not in index and reason not in index, f"{qid}: duplicate or empty assessment")
        index[reason] = dict(id=reason, evidence_refs=refs, premise_refs=[], text=text)
        index[qid] = dict(id=qid, targets=claims, reasoning_ref=reason, support="well_supported",
                          impact=["meaning", "evidence_dependence", "permitted_use"])
        record["reasoning"].append(index[reason])
        record["qualifications"].append(index[qid])


def repair(record, group, original):
    doc = record["document"]
    evidence, lines = _witness(doc, original)
    index = local_index(record)
    for ref, span, word in group["anchors"]:
        anchor = dict(id=ref, spans=[span])
        require(ref not in index and word == extract_evidence(anchor, lines), f"{ref}: changed source span")
        doc["evidence"].append(anchor)
        index[ref], evidence[ref] = anchor, word

    keys = {row[0] for row in group["items"]}
    require(len(keys) == len(group["items"]), "duplicate item decision")
    for step in group["grounds"]:
        _grounds(record, index, step, keys)
    subjects = defaultdict(list)
    for entry in record["entries"]:
        for m in entry.get("measurements") or ():
            subjects[m["subject_ref"]].append(m["id"])
    protected = {(t["record_id"], t["field"]) for q in record["qualifications"]
                 if q["support"] != "well_supported" or "alternatives" in q for t in q["targets"]}
    supported = {(t["record_id"], t["field"]) for q in record["qualifications"]
                 if q["support"] == "well_supported" and "alternatives" not in q for t in q["targets"]}
    changes = []
    for key, mids, kind, prior, old, selected, new, grounds in group["items"]:
        item = index[key]
        require((key, "/type_id") not in protected and grounds.strip()
                and mids and subjects[key] == mids and item["type_id"] == kind
                and item["designation"] == prior and item["native_term_id"] == old
                and (not prior or old == native_term_id(prior, evidence)) and selected != prior,
                f"{key}: changed item, subject or prior evidence")
        if selected:
            require(new == native_term_id(selected, evidence), f"{key}: changed local word")
        else:
            require(selected is new is None and (key, "/type_id") in supported,
                    f"{key}: missing positive assessment of the contextual class")
            if kind == "unclassified":
                require(old in {"atf:siki-bi", "atf:siki%23-bi"}
                        and (key, "/attributes/material/value") in supported - protected
                        and "material" not in item.get("attributes", {}),
                        f"{key}: unsupported or competing material")
                item.setdefault("attributes", {})["material"] = dict(value=old, evidence=prior)
        item.update(designation=selected, native_term_id=new)
        changes.append(dict(id=key, prior=prior, result=selected, reason=grounds))
    return changes
