"""Attach intact engar in individually reviewed ki PN engar-ta source clauses."""
from .storage import decisions_for, require
from .validator import _witness, local_index
from .validator.common import line_tokens


def decisions():
    return decisions_for("farmer_sources", key="mention")


def _check(record, index, literals, lines, step):
    key, n, anchor = step["mention"], step["line"], step["evidence"]
    words = line_tokens(lines[n - 1])
    require(len(words) == 3 and words[0] == "ki"
            and words[2] in {"engar-ta", "engar-ta#", "engar-[ta]"}
            and " ".join(words) == step["clause"] == literals[anchor]
            and index[anchor]["spans"] == [dict(line=n, token_start=0, token_end=3)],
            f"{key}: changed farmer clause")
    m, link, host = index[key], index[step["link"]], index[step["entry"]]
    require(m in record["mentions"] and m["kind"] == "person"
            and m["literal"] == words[1] and m["search_form"] == step["key"]
            and m["evidence"] == [step["name_evidence"]]
            and index[step["name_evidence"]]["spans"] == [
                dict(line=n, token_start=1, token_end=2)]
            and host in record["entries"] and host["part_id"] == m["part_id"]
            and link in host["participants"] and link["role"] == "source"
            and link["ref"] == key and link["evidence"] == [anchor],
            f"{key}: changed source reference")
    require(not any(rel["type"] == "title" and (rel["subject_id"] == key
                    or any(s["line"] == n for k in rel["evidence"]
                           for s in index[k]["spans"])) for rel in record["relations"]),
            f"{key}: existing title")
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["record_id"] in {key, link["id"]}:
                require(not q.get("alternatives") and (
                    (target["record_id"] == key and target["field"] == "/search_form"
                     and m["search_form"] is None and q["support"] == "unresolved") or
                    (target["record_id"] == link["id"] and target["field"] == "/role"
                     and q["support"] == "well_supported")), f"{key}: changed assessment")
        for option in q.get("alternatives", {}).get("options", []):
            require(all(a["value"] != key for a in option["assignments"]),
                    f"{key}: candidate bearer")
    support = step["support"]
    require(support and step["reason"].strip() and all(literals[k] == phrase
            and "engar" in phrase for k, phrase in support.items()), f"{key}: changed parallels")


def repair(record, plan, original):
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len({s["mention"] for s in plan}) == len(plan),
            "missing or repeated farmer decision")
    for step in plan:
        _check(record, index, text, lines, step)
    edits = []
    for step in plan:
        key, n = step["mention"], step["line"]
        tid, aid, qid, rid = ["farmer_" + tag + key for tag in ("", "word_", "q_", "why_")]
        require(not {tid, aid, qid, rid}.intersection(index), f"{key}: reserved farmer ID")
        # In both marked forms the editorial intervention concerns the ending.
        span = dict(line=n, token_start=2, token_end=3, character_start=0, character_end=5)
        record["document"]["evidence"].append(dict(id=aid, spans=[span]))
        record["relations"].append(dict(id=tid, type="title", subject_id=key, evidence=[aid],
                                        value=dict(native_term="engar", code="farmer")))
        record["qualifications"].append(dict(
            id=qid, targets=[dict(record_id=tid, field=f) for f in ("/subject_id", "/value")],
            impact=["meaning", "evidence_dependence", "permitted_use"],
            reasoning_ref=rid, support="well_supported"))
        record["reasoning"].append(dict(id=rid, premise_refs=[], text=step["reason"],
                                        evidence_refs=[step["evidence"], aid, *step["support"]]))
        edits.append(dict(id=tid, mention=key, line=n, qualification=qid, reason=step["reason"]))
    return edits
