"""Recover an omitted title on an independently attested local occurrence.

The review selected individual mentions and exact versions. This is not a
parser for new texts. Preserve the existing case reading and participant links.
"""
from .storage import decisions_for, require
from .validator import _witness, local_index
from .validator.common import line_tokens


def decisions():
    return decisions_for("office_holders", key="mention")


def _overlap(index, refs, span):
    return any(s["line"] == span["line"] and s["token_start"] < span["token_end"]
               and span["token_start"] < s["token_end"]
               for ref in refs for s in index[ref]["spans"])


def _check(record, index, literals, lines, step):
    key, n, k = step["mention"], step["line"], step["evidence"]
    m = index[key]
    require(m in record["mentions"] and m["kind"] == step["kind"]
            and m["kind"] in {"unnamed_role_holder", "person"}
            and m["search_form"] == step["key"] and m["search_form"]
            and m["evidence"] == [k] and literals[k] == m["literal"] == step["literal"]
            and step["reason"].strip(), f"{key}: changed office occurrence")
    span, = index[k]["spans"]
    require(span["line"] == n and " ".join(line_tokens(lines[n - 1])) == step["clause"],
            f"{key}: changed local clause")
    for support in step["support"]:
        require(literals[support] == step["support"][support], f"{key}: changed support")
    for rel in record["relations"]:
        if rel["type"] == "title":
            require(rel["subject_id"] != key and not _overlap(index, rel["evidence"], span),
                    f"{key}: existing title or disputed bearer")
        require(key not in (rel.get("members") or []), f"{key}: linked identity")
    for q in record["qualifications"]:
        if any(t["record_id"] == key for t in q["targets"]):
            require(q["support"] == "well_supported" and not q.get("alternatives"),
                    f"{key}: guarded mention")
        for option in q.get("alternatives", {}).get("options", []):
            require(all(a["value"] != key and a["target"]["record_id"] != key
                        for a in option["assignments"]), f"{key}: candidate bearer")
    if m["kind"] == "person":
        require(m["literal"] in {"lugal", "lugal-sze3", "szabra-e2"}
                and (step["clause"].startswith("masz-da-re-")
                     if m["literal"].startswith("lugal")
                     else step["clause"] == "giri3 szabra-e2"),
                f"{key}: no reviewed office-only frame")
    require(step["code"] in {"administrator", "governor", "messenger", "unclassified"},
            f"{key}: unexpected code")
    title = m["literal"].split()[0]
    expected = ("administrator" if title in {"szabra-e2-ta", "szabra-e2", "szabra"}
                else "governor" if title in {"ensi2", "ensi2#", "ensi2-sze3", "ensi2-ka"}
                else "messenger" if m["literal"] in {"lu2 kas4 lugal", "lu2 kin-gi4-a"}
                else "unclassified")
    require(step["code"] == expected, f"{key}: changed title classification")
    if "complement" in step:
        head, tail = m["literal"].split()
        require(m["kind"] == "unnamed_role_holder"
                and span["token_end"] == span["token_start"] + 2
                and "character_start" not in span and m["search_form"] == m["literal"]
                and ((step["complement"] == "deity" and tail.startswith("{d}")
                      and head in {"sanga", "szabra", "nin-dingir", "en"})
                     or (step["complement"] == "place" and head == "ensi2"
                         and tail == "szuszin{ki}"))
                and not any(a != m and _overlap(index, a["evidence"], span)
                            for a in record["mentions"]), f"{key}: check office complement")
    return span


def _complement(record, index, step, tid, targets, refs):
    key, k, kind = step["mention"], step["evidence"], step["complement"]
    m = index[key]
    mid, eid, rid = "complement_" + key, "ev_complement_" + key, "ref_" + tid
    require(not {mid, eid, rid}.intersection(index), f"{key}: existing complement")
    span, = index[k]["spans"]
    selected = [dict(span, token_start=span["token_start"] + 1)]
    found = [e["id"] for e in record["document"]["evidence"] if e["spans"] == selected]
    if found:
        eid = found[0]
    else:
        record["document"]["evidence"].append(dict(id=eid, spans=selected))
    literal = m["literal"].split()[1]
    record["mentions"].append(dict(id=mid, kind=kind, part_id=m["part_id"], evidence=[eid],
                                   literal=literal, search_form=literal))
    relation = dict(id=rid, subject_id=key, object_id=mid, scope_refs=[tid], evidence=[k])
    if kind == "deity":
        relation.update(type="unclassified", native_label=m["literal"])
    else:
        relation["type"] = "affiliation"
    record["relations"].append(relation)
    targets.extend([dict(record_id=rid, field=f) for f in ("/subject_id", "/object_id",
                                                           "/scope_refs")])
    refs.append(eid)


def repair(record, plan, original):
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len({s["mention"] for s in plan}) == len(plan),
            "missing or repeated holder decisions")
    for step in plan:
        _check(record, index, text, lines, step)
    edits = []
    for step in plan:
        key, k, n = step["mention"], step["evidence"], step["line"]
        tid, qid, rid = ("office_" + key, "q_office_" + key, "reason_office_" + key)
        require(not {tid, qid, rid}.intersection(index), f"{key}: reserved office ID")
        value = dict(code=step["code"], native_term=text[k])
        record["relations"].append(dict(id=tid, type="title", subject_id=key, value=value,
                                        evidence=[k]))
        targets = [dict(record_id=tid, field=f) for f in ("/subject_id", "/value")]
        if step["kind"] == "person":
            index[key]["kind"] = "unnamed_role_holder"
            targets.append(dict(record_id=key, field="/kind"))
        q = dict(id=qid, targets=targets, support="well_supported", reasoning_ref=rid,
                 impact=["meaning", "evidence_dependence", "permitted_use"])
        if "#" in text[k]:
            q["reading_marks"] = [dict(evidence_ref=k, condition="damaged")]
        if "[" in text[k]:
            q["reading_marks"] = [dict(evidence_ref=k, condition="restored")]
        refs = list(dict.fromkeys([k, *step["support"]]))
        if "complement" in step:
            _complement(record, index, step, tid, targets, refs)
        record["qualifications"].append(q)
        record["reasoning"].append(dict(id=rid, evidence_refs=refs, premise_refs=[],
                                        text=step["reason"]))
        edits.append(dict(id=tid, mention=key, prior_kind=step["kind"], line=n, value=value,
                          qualification=qid, reason=step["reason"]))
    return edits
