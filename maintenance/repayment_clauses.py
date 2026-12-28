"""Recognize return obligations at their existing postings and clause scope."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("repayment_clauses", key="entry")


def binding(ix, step):
    e, q = ix[step["entry"]], ix[step["basis"]]
    data = [e.get(k) for k in ("id", "part_id", "kind", "evidence", "action")]
    return digest(encode([data, q, ix[q["reasoning_ref"]], ix[step["marker"]],
                          ix.get(step.get("relation")), {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, ix, text, lines, step):
    e, q, ref = ix[step["entry"]], ix[step["basis"]], step["marker"]
    k, n = e["id"], step["line"]
    a = e.get("action")
    reason = ix[q["reasoning_ref"]]
    words = list(line_tokens(lines[n - 1]))
    require(e in record["entries"] and binding(ix, step) == step["pin"] and step["reason"].strip()
            and n > 0 and words == step["wording"].split() and words[-1] == "su-su-dam"
            and words.count("su-su-dam") == 1 and text[ref].split()[-1] == "su-su-dam"
            and q in record["qualifications"] and q["support"] == "well_supported"
            and "alternatives" not in q, f"{k}: changed repayment clause or assessment")

    def contains(refs):
        return any(z["line"] == n and z["token_start"] < len(words) and z["token_end"] == len(words)
                   and "character_start" not in z for eid in refs for z in ix[eid]["spans"])

    require(contains([ref]) and contains(reason["evidence_refs"]), f"{k}: missing terminal predicate")
    require(not any(other is not e and (other.get("action") or {}).get("type")
                    in {"obligation", "return", "loan"} and contains(other["action"]["evidence"])
                    for other in record["entries"]), f"{k}: already indexed repayment")
    if "relation" in step:
        rel = ix[step["relation"]]
        require(rel in record["relations"] and rel["type"] == "unclassified"
                and rel["subject_id"] == k and ref in rel["evidence"]
                and rel["value"]["native_term"] == text[ref], f"{k}: detached native clause")
    else:
        require(a and contains(a["evidence"]), f"{k}: detached action")
    if a is None:
        require("action" not in e and "relation" in step and ref in e["evidence"]
                and e["kind"] == "detail" and not e.get("measurements")
                and not e.get("participants") and "repay_" + k not in ix,
                f"{k}: separate clause no longer isolated")
        aid, evidence = "repay_" + k, [ref]
    else:
        require((a["type"], a["state"]) in {("reference", "stated"), ("reference", "referenced"),
                ("other", "stated"), ("other", "owed"), ("other", "intended")}
                and a.get("native_label", "su-su-dam") == "su-su-dam", f"{k}: competing predicate")
        aid, evidence = a["id"], list(dict.fromkeys([*a["evidence"], ref]))
    for claim in record["qualifications"]:
        require(not any(t["record_id"] == aid or (t["record_id"] == k and t["field"] == "/action")
                        for t in claim["targets"]), f"{k}: existing action assessment")
        for opt in claim.get("alternatives", {}).get("options", []):
            require(all(t["target"]["record_id"] not in (aid, k) for t in opt["assignments"]),
                    f"{k}: competing action branch")
    result = dict(id=aid, type="obligation", state="owed", evidence=evidence)
    if a and a["state"] == "intended":
        result["state"] = "intended"
    if step.get("named_return"):
        require(a and e.get("measurements") and any(
                p.get("ref") and ix[p["ref"]].get("kind") == "person"
                for p in (e.get("participants") or ())) and not step.get("receipt"),
                f"{k}: detached return on a named posting")
        result["type"] = "return"
    if step.get("receipt"):
        receipt = ix[step["receipt"]]
        require(receipt in record["entries"] and receipt["part_id"] == e["part_id"]
                and receipt["action"]["type"] == "receipt"
                and receipt["action"]["state"] == "source_asserts_completed"
                and a and a["state"] == "owed" and not e.get("measurements")
                and text[ref] == "su-su-dam" and any("szu ba-ti" in text[z]
                       for z in receipt["action"]["evidence"]), f"{k}: missing earlier receipt")
        result.update(type="return", evidence=[ref])
    return e, result, list(dict.fromkeys([*evidence, *reason["evidence_refs"]]))


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["entry"] for s in plan}), "Empty or repeated posting")
    pending = [_check(record, ix, text, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="repayment_clause")
    edits = []
    for step, (e, result, refs) in zip(plan, pending):
        prior = e.get("action")
        e["action"] = result
        targets = ([dict(record_id=e["id"], field="/action")] if prior is None else
                   [dict(record_id=result["id"], field="/" + field)
                    for field in ("type", "state") if prior[field] != result[field]])
        qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                             step["reason"], refs, premise_refs=[step["basis"]])
        edits.append(dict(id=e["id"], prior=prior, result=result, assessment=qid))
    return edits
