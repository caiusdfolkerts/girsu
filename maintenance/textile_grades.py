"""Preserve written textile grades on the individually counted garment class."""

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id

_CLASSES = {"guz-za", "nig2-lam2", "bar-dul5", "nig2-dag", "aktum", "bar-si"}
_GRADES = {"3(disz)-kam us2": "third", "4(disz)-kam us2": "fourth"}


def decisions():
    return decisions_for("textile_grades", key="item")


def _reading(grade):
    return (f"The {_GRADES[grade]}-grade label {grade} follows the counted garment type. "
            "Preserve the written quality rank on the textile, independently of its count or weight.")


def _check(record, index, evidence, lines, step):
    key, entry = step["item"], index[step["entry"]]
    item = index[key]
    n, pos = step["at"]
    require(1 <= n <= len(lines) and 0 <= pos and line_tokens(lines[n - 1]) == step["words"],
            f"{key}: changed line")
    words = step["words"]
    head = words[pos:pos + 4]
    grade = " ".join(head[2:])
    require(head == step["heads"] and head[0] == "tug2" and head[1] in _CLASSES
            and grade in _GRADES and step["reason"] == _reading(grade)
            and words.count("tug2") == 1 and words.count(head[2]) == 1,
            f"{key}: changed garment or ordinal")
    refs = step["designation"]
    require(entry in record["entries"] and entry["items"] == [item] and item["type_id"] == "textile"
            and refs == item["designation"] and len(refs) == 1
            and native_term_id(refs, evidence) == item["native_term_id"]
            and evidence[refs[0]] in (" ".join(head[:2]), " ".join(head)),
            f"{key}: changed designation")
    end = pos + len(evidence[refs[0]].split())
    require(index[refs[0]]["spans"] == [dict(line=n, token_start=pos, token_end=end)],
            f"{key}: changed designation anchor")
    measurements = entry["measurements"]
    operands = {entry["id"], key, *step["measures"]}
    require(not any(a["type"] == "repeated_representation" and operands.intersection(a["members"])
                    for a in record["relations"]), f"{key}: documentary counterpart")
    require([m["id"] for m in measurements] == step["measures"]
            and all(m["subject_ref"] == key and m["function"] == "amount" and not m.get("derivation")
                    for m in measurements)
            and [(m["adopted"] or {}).get("dimension") for m in measurements] in (["count"], ["count", "mass"]),
            f"{key}: changed measurements")
    terms = measurements[0]["expression"]["terms"]
    require(any(sp["line"] == n and sp["token_end"] <= pos
                for m in terms for k in m["evidence"] for sp in index[k]["spans"]),
            f"{key}: detached count")
    require(not any(t["record_id"] == key for q in record["qualifications"]
                    for t in q["targets"] + [a["target"] for opt in q.get("alternatives", {}).get("options", [])
                                             for a in opt["assignments"]]),
            f"{key}: existing interpretation")
    context = [z for z in record["relations"] if z.get("subject_id") == entry["id"]
               and grade in (z.get("native_label") or "")]
    require([a["id"] for a in context] == step["context"] and all(
        a["type"] == "unclassified" and any(sp["line"] == n and sp["token_start"] <= pos + 2
                                          and sp["token_end"] >= pos + 4
                                          for ref in a["evidence"] for sp in index[ref]["spans"])
        for a in context), f"{key}: detached caption")
    attrs = item.get("attributes", {})
    if step["prior"] == "quality":
        previous = attrs["quality"]
        prior_refs = previous["evidence"]
        require(set(attrs) == {"quality"} and len(prior_refs) == 1 and evidence[prior_refs[0]] == grade
                and previous["value"] == native_term_id(prior_refs, evidence)
                and index[prior_refs[0]]["spans"] == [dict(line=n, token_start=pos + 2, token_end=pos + 4)],
                f"{key}: changed written quality")
    else:
        require(step["prior"] is None and not attrs and (end == pos + 4 or context),
                f"{key}: missing original grade evidence")
    return item


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    require(len({step["item"] for step in plan}) == len(plan) > 0, "missing or repeated grades")
    checked = [_check(record, index, evidence, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="textile_grade")
    edits = []
    for item, step in zip(checked, plan, strict=True):
        key = item["id"]
        n, pos = step["at"]
        attrs = item.setdefault("attributes", {})
        if step["prior"]:
            attrs["grade"] = attrs.pop("quality")
            anchor = attrs["grade"]["evidence"][0]
        else:
            anchor = editor.anchor(n, pos + 2, pos + 4)
            attrs["grade"] = dict(value=editor.native_unit([anchor]), evidence=[anchor])
        qid = editor.qualify([dict(record_id=key, field="/attributes/grade/value")],
                             "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                             step["reason"], list(dict.fromkeys([*item["designation"], anchor])))
        rid = record["qualifications"][-1]["reasoning_ref"]
        edits.append(dict(id=key, prior=step["prior"], result="grade", assessment=qid, reason=rid,
                          new_anchor=None if anchor in index else anchor))
    return edits
