"""Source-specific decisions about an office following a filiation.

The position of a title alone does not determine its bearer. Preserve the
written title and any independent assessments of its reading. Where an
office and an affiliation turn on one choice, vary their subjects together.
"""

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("bearers", key="title", group="titles")


def _citations(step, lines, index, evidence):
    key = step["title"]
    numbers = [n for n, _ in step["lines"]]
    require(numbers == sorted(set(numbers)) and step["basis"].strip(), f"{key}: incomplete basis")
    refs = []
    for n, line in step["lines"]:
        require(0 < n <= len(lines) and lines[n - 1] == line, f"{key}: changed line {n}")
        spans = [dict(line=n, token_start=0, token_end=len(line_tokens(line)))]
        ref = next((e["id"] for e in evidence if e["spans"] == spans), None)
        if ref is None:
            ref = f"ev_bearer_{n}"
            require(ref not in index and line_tokens(line), f"{key}: invalid new anchor")
            index[ref] = dict(id=ref, spans=spans)
            evidence.append(index[ref])
        refs.append(ref)
    return refs


def _assessment(record, index, step, refs, targets, revised):
    key = step["title"]
    hold = step["decision"] == "hold"
    claims = record["qualifications"]
    existing = [q for q in claims if any(t in targets for t in q["targets"])]
    require([q["id"] for q in existing] == step["assessments"], f"{key}: changed assessment")
    kept = []
    for q in existing:
        reason = index[q["reasoning_ref"]]
        require(q["support"] == "well_supported" and "alternatives" not in q
                and sum(other["reasoning_ref"] == reason["id"] for other in claims) == 1,
                f"{key}: disputed or shared reason")
        remaining = [t for t in q["targets"] if t not in targets]
        if remaining:
            require(reason["id"] in revised, f"{key}: missing separate reasoning")
            q["targets"] = remaining
        else:
            require(not reason["premise_refs"] and not reason.get("supporting_evidence_refs")
                    and reason["id"] not in revised, f"{key}: conflicting rationale")
            kept.append(q)
    if not kept:
        rid, qid = f"reason_bearer_{key}", f"q_bearer_{key}"
        require(rid not in index and qid not in index, f"{key}: occupied claim ID")
        reason = dict(id=rid, evidence_refs=[], premise_refs=[])
        record["reasoning"].append(reason)
        index[rid] = reason
        claim = dict(id=qid, targets=targets, reasoning_ref=rid, support="well_supported",
                     impact=["meaning", "evidence_dependence"])
        claims.append(claim)
        kept.append(claim)
    if len(kept) == 1:
        kept[0]["targets"] = targets
    else:
        require(not hold and [t for q in kept for t in q["targets"]] == targets,
                f"{key}: split decision")
    for q in kept:
        reason = index[q["reasoning_ref"]]
        reason["text"] = step["basis"]
        reason["evidence_refs"] = list(dict.fromkeys([*reason["evidence_refs"], *refs]))
        if hold:
            options = []
            for side in ("child", "parent"):
                oid = f"option_bearer_{key}_{side}"
                require(oid not in index, f"{key}: occupied option ID")
                options.append(dict(id=oid, assignments=[
                    dict(target=t, value=step[side]) for t in targets
                ]))
            q.update(support="ambiguous", null_reason="unresolved",
                     alternatives=dict(exhaustive=False, options=options))
            q["impact"] = list(dict.fromkeys([*q["impact"], "meaning", "permitted_use"]))
    return [q["id"] for q in kept]


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    index = local_index(record)
    revised = []
    for key, old, new in plan["reasons"]:
        reason = index[key]
        require(reason in record["reasoning"] and reason["text"] == old
                and new != old and new.strip(), f"{key}: changed related explanation")
        reason["text"] = new
        revised.append(key)
    labels = []
    for key, old, new in plan["labels"]:
        link = index[key]
        require(link["role"] == "unclassified" and link["ref"] == plan["titles"][0]["child"]
                and link["native_label"] == old == "ma2-lah5-ta" and new == "ma2"
                and any(new in literal[ref].split() for ref in link["evidence"]),
                f"{key}: changed boat association")
        link["native_label"] = new
        labels.append(key)
    edits = []
    for step in plan["titles"]:
        key, kin = step["title"], index[step["filiation"]]
        child, parent, prior = step["child"], step["parent"], step["prior"]
        choice = step["decision"]
        subjects = [key, *step["joined"]]
        require(choice in {"hold", "support", "correct"} and index[key]["type"] == "title"
                and kin["type"] == "child_of" and child != parent and prior in {child, parent}
                and (kin["subject_id"], kin["object_id"]) == (child, parent)
                and all(index[k]["type"] in {"affiliation", "unclassified"} for k in step["joined"])
                and all(index[k]["subject_id"] == prior for k in subjects),
                f"{key}: changed office or filiation")
        cited = {n for n, _ in step["lines"]}
        require(all(span["line"] in cited for k in [child, parent, kin["id"], *subjects]
                    for ref in index[k]["evidence"] for span in index[ref]["spans"]),
                f"{key}: incomplete clause")
        refs = _citations(step, lines, index, record["document"]["evidence"])
        targets = [dict(record_id=k, field="/subject_id") for k in subjects]
        assessments = _assessment(record, index, step, refs, targets, revised)
        other = parent if prior == child else child
        result = {"hold": None, "support": prior, "correct": other}[choice]
        for k in subjects:
            index[k]["subject_id"] = result
        edits.append(dict(id=key, subjects=subjects, prior=prior, result=result,
                          decision=choice, assessments=assessments, evidence=refs))
    edits[0].update(reasons=revised, labels=labels)
    return edits
