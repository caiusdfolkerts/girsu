"""Reproduce reviewed distinctions between an oath clause and an instrument.

The dispatcher pins the predecessor. Each action has its own cited wording,
host, participants and assessment. A nominal formula never supplies an oath
performance on its own. Finite oath actions and their qualifications are
outside these decisions.
"""
import re
from copy import deepcopy

from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("oaths", key="action")


def _check_action(record, index, evidence, step):
    key, host = step["action"], step["entry"]
    entry, action = index[host], index[key]
    require(entry in record["entries"] and entry.get("action") is action
            and action == step["prior"] and step["reason"].strip()
            and entry.get("participants", []) == step["participants"],
            f"{key}: changed action or parties")
    ref, literal = step["anchor"], step["literal"]
    require(ref in action["evidence"] and evidence[ref] == literal
            and step["line"] in {s["line"] for s in index[ref]["spans"]},
            f"{key}: changed source evidence")
    text = " ".join(evidence[k] for k in action["evidence"])
    clean = re.sub(r"[\[\]#]", "", text)
    prior = action["type"], action["state"]
    if step["kind"] == "nominal":
        require(prior in {("document_requirement", "stated"), ("other", "source_asserts_completed")}
                and re.fullmatch(r"nam-erim2(?:-am3)?", re.sub(r"[\[\]#]", "", literal.split()[-1]))
                and clean.count("nam-erim2") == 1
                and not re.search(r"ku5|pa3|szum2|kiszib3|\bdub\b", clean),
                f"{key}: expected one nominal oath")
        result = dict(type="other", state="stated",
                      native_label=action.get("native_label", literal.split()[-1]))
    elif step["kind"] == "required":
        require(prior == ("document_requirement", "stated")
                and literal.endswith("nam-erim2# ku5#-dam")
                and any(r.get("subject_id") == host and r.get("native_label") == "nam-erim2# ku5#-dam"
                        for r in record["relations"]), f"{key}: missing marked oath obligation")
        result = dict(type="obligation", state="owed")
    else:
        require(step["kind"] == "absence" and prior == ("document_requirement", "stated")
                and literal.endswith(("kiszib3 nu-tuku", "im ka-kesz2-ra2 nu-mu-gal2"))
                and any(r.get("subject_id") == host and literal.split()[-1] in r.get("native_label", "")
                        for r in record["relations"]), f"{key}: missing documentary absence")
        result = dict(type="status", state="stated")
    for q in record["qualifications"]:
        for target in q["targets"]:
            rid, field = target["record_id"], target["field"]
            if rid == key or rid == host and field.startswith("/action"):
                require(q["support"] == "well_supported" and not q.get("alternatives")
                        and not q.get("null_reason") and field in {
                            "/type", "/state", "/action/state", "/action/type"},
                        f"{key}: competing action assessment")
    qid = "q_oath_" + key
    require(qid not in index and "reason_" + qid not in index, f"{key}: duplicate decision")
    return result


def repair(record, plan, original):
    index = local_index(record)
    evidence, _ = _witness(record["document"], original)
    require(plan and len(plan) == len({x["action"] for x in plan}), "missing or repeated decision")
    updates = [_check_action(record, index, evidence, step) for step in plan]
    edits = []
    for step, result in zip(plan, updates, strict=True):
        key, ref = step["action"], step["anchor"]
        action = index[key]
        fields = [k for k, v in result.items() if action.get(k) != v]
        prior = deepcopy(action)
        action.update(result)
        qid = "q_oath_" + key
        reason = dict(id="reason_" + qid, text=step["reason"],
                      evidence_refs=list(action["evidence"]), premise_refs=[])
        claim = dict(id=qid, support="well_supported", reasoning_ref=reason["id"],
                     impact=["meaning", "evidence_dependence", "permitted_use"],
                     targets=[dict(record_id=key, field="/" + field) for field in fields])
        marks = [dict(condition=kind, evidence_ref=ref)
                 for char, kind in (("#", "damaged"), ("[", "restored"))
                 if char in evidence[ref]]
        if marks:
            claim["reading_marks"] = marks
        record["reasoning"].append(reason)
        record["qualifications"].append(claim)
        edits.append(dict(id=key, prior=prior, result=deepcopy(action), assessment=qid,
                          line=step["line"], reason=step["reason"]))
    return edits
