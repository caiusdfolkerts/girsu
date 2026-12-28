"""Preserve local half-work classifications separately from the counted headcount."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id

_SCOPE = "a2 1/2(disz)"
_REASON = ("The written a2 half qualifies the worker class. The preceding numeral counts "
           "personnel independently. Neither multiplication nor a second count follows.")


def decisions():
    return decisions_for("work_grades", key="item")


def _check(record, index, evidence, lines, step):
    key, n, pos = step["item"], step["line"], step["pos"]
    item = index[key]
    entry = index[step["entry"]]
    measure = index[step["measure"]]
    words = step["words"]
    require(1 <= n <= len(lines) and line_tokens(lines[n - 1]) == words and pos == len(words) - 2
            and " ".join(words[pos:]) == _SCOPE and step["reason"] == _REASON
            and entry in record["entries"] and entry["items"] == [item] and entry["measurements"] == [measure]
            and measure["subject_ref"] == key and measure["function"] == "amount"
            and measure["adopted"] == dict(components={"count": step["count"]}, dimension="count", standard_ref=None)
            and item["type_id"] == "personnel", f"{key}: changed workforce class")
    refs = item["designation"]
    require(len(refs) == 1 and evidence[refs[0]] == words[pos - 1]
            and item["native_term_id"] == native_term_id(refs, evidence)
            and index[refs[0]]["spans"] == [dict(line=n, token_start=pos - 1, token_end=pos)],
            f"{key}: changed personnel designation")
    claim = index[step["claim"]]
    reason = index[claim["reasoning_ref"]]
    require(claim["support"] == "well_supported" and "alternatives" not in claim
            and reason["text"] == step["basis"] and any(
                sp["line"] == n and sp["token_end"] == len(words)
                for k in reason["evidence_refs"] for sp in index[k]["spans"]),
            f"{key}: changed assessment")
    require(not any(t["record_id"] == key and (q is not claim or t["field"] != "/attributes/grade")
                    for q in record["qualifications"]
                    for t in q["targets"] + [a["target"] for opt in q.get("alternatives", {}).get("options", [])
                                             for a in opt["assignments"]]), f"{key}: competing class")
    if step["prior"]:
        grade = item["attributes"]["grade"]
        old = step["prior"]
        terms = measure["expression"]["terms"]
        require(words[:3] == ["3(u)", "la2", "1(disz)"] and words[3] in ("geme2", "geme2#")
                and [(t["op"], t["number"], t["unit"]) for t in terms] == [
                    ("add", "30", "count"), ("subtract", "1", "count")]
                and grade["evidence"] == [old] and evidence[old] == " ".join(words[1:])
                and grade["value"] == native_term_id([old], evidence)
                and index[old]["spans"] == [dict(line=n, token_start=1, token_end=6)]
                and dict(record_id=key, field="/attributes/grade") in claim["targets"],
                f"{key}: changed subtraction or grade")
    else:
        caption = index[step["caption"]]
        require(words == ["szunigin", "4(disz)", "gurusz", "a2", "1/2(disz)"]
                and "attributes" not in item and entry["kind"] == "subtotal"
                and caption["type"] == "unclassified" and caption["subject_id"] == entry["id"]
                and caption["native_label"] == _SCOPE and len(caption["evidence"]) == 1
                and index[caption["evidence"][0]]["spans"] == [dict(line=n, token_start=pos, token_end=pos + 2)]
                and dict(record_id=entry["id"], field="/measurements") in claim["targets"],
                f"{key}: changed half-work recap")
    return item


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    require(len({step["item"] for step in plan}) == len(plan) > 0, "missing or repeated workforce decisions")
    checked = [_check(record, index, evidence, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="work_grade")
    edits = []
    for item, step in zip(checked, plan, strict=True):
        key, n, pos = item["id"], step["line"], step["pos"]
        anchor = editor.anchor(n, pos, pos + 2)
        item.setdefault("attributes", {})["grade"] = dict(value=editor.native_unit([anchor]), evidence=[anchor])
        change = dict(id=key, prior=step["prior"], new_anchor=None if anchor in index else anchor)
        if not step["prior"]:
            qid = editor.qualify([dict(record_id=key, field="/attributes/grade/value")],
                                 "well_supported", ["meaning", "permitted_use", "evidence_dependence"],
                                 step["reason"], [*item["designation"], anchor],
                                 [index[step["claim"]]["reasoning_ref"]])
            change.update(assessment=qid, reason=record["qualifications"][-1]["reasoning_ref"])
        edits.append(change)
    return edits
