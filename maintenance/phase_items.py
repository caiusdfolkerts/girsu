"""Separate accounting captions from the subjects of reviewed source postings."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index, native_term_id


def decisions():
    return decisions_for("phase_items", key="item")


def _field(key, path):
    return {"record_id": key, "field": path}


def _related(record, step):
    fields = {step["item"], step["entry"], *step["measures"], *step["relations"]}
    if step["membership"]:
        fields.add(step["membership"])
    return [q for q in record["qualifications"] if any(
        v["record_id"] in fields for v in q["targets"])]


def binding(record, index, step):
    """Pin the exact account context, including qualifications that must survive."""
    touched = _related(record, step)
    return digest(encode([
        record["document"]["source_version"], index[step["entry"]], touched,
        [index[q["reasoning_ref"]] for q in touched],
        [index[k] for k in step["relations"]], [index[k] for k in step["refs"]],
        [index[k] for k in step.get("scope", [])],
    ]))


def _check_context(step, index, evidence, host, item):
    mode = step["mode"]
    term, refs = step["term"], step["designation"]
    if mode == "index":
        require(not term and not refs and not item["designation"] and not item["native_term_id"],
                f"{item['id']}: expected contextual class")
        close, heading = (index[k] for k in step["relations"])
        scope = step["scope"]
        require(close["subject_id"] == host["id"] and close["scope_refs"] == [heading["subject_id"]]
                and heading["scope_refs"] == scope and len(scope) == 2
                and all(index[k]["kind"] == "detail" and len(index[k]["items"]) == 1
                        and index[k]["items"][0]["type_id"] == "sheep" for k in scope)
                and heading["native_label"] in {"zi-ga", "ri-ri-ga"}
                and close["native_label"].endswith(heading["native_label"])
                and step["result"] == "sheep" and "membership" not in host,
                f"{item['id']}: changed phase subjects")
        return
    require(refs and term == native_term_id(refs, evidence)
            and set(refs) <= set(step["refs"]), f"{item['id']}: changed caption")
    if mode == "restore":
        require(item["designation"] is None and item["native_term_id"] is None
                and host["kind"] == "balance" and term == "atf:la2-ia3"
                and item["type_id"] == "flour" and step["result"] == "flour",
                f"{item['id']}: changed residual")
    else:
        require(item["designation"] == refs and item["native_term_id"] == term,
                f"{item['id']}: changed designation")
    status = item.get("attributes", {}).get("status")
    if mode in {"status", "restore", "existing"}:
        require(term in {"atf:zi-ga", "atf:la2-ia3"} and
                (status == {"value": term, "evidence": refs} if mode == "existing" else status is None),
                f"{item['id']}: competing status")
    elif mode == "local":
        require(step["relations"] and any(
            index[k]["subject_id"] == host["id"] and index[k]["type"] == "unclassified"
            and set(index[k]["evidence"]).intersection(step["refs"])
            for k in step["relations"]), f"{item['id']}: missing native context")
    else:
        require(mode == "marker" and "szunigin" in term and step["prior"] == step["result"]
                and host["kind"] in {"total", "subtotal"}, f"{item['id']}: unexpected marker")


def _prepare(record, step, index, evidence):
    key, entry = step["item"], step["entry"]
    item, host = index[key], index[entry]
    prior, result = step["prior"], step["result"]
    require(host in record["entries"] and item in host["items"]
            and prior == item["type_id"] and result in {"sheep", "goat", "lamb", "ox", "flour", "unclassified", None}
            and (prior == result or prior == "unclassified" and result in {"sheep", "ox"})
            and step["measures"] == [m["id"] for m in host.get("measurements") or ()
                                    if m["subject_ref"] == key]
            and step["membership"] == (host.get("membership") or {}).get("id"),
            f"{key}: changed subject, amount or account")
    refs = step["refs"]
    require(refs and len(refs) == len(set(refs)) and set(refs) <= evidence.keys()
            and step["binding"] == binding(record, index, step),
            f"{key}: changed source evidence or qualifications")
    _check_context(step, index, evidence, host, item)
    claims = [q for q in record["qualifications"] if _field(key, "/type_id") in q["targets"]]
    require([q["id"] for q in claims] == step["claims"]
            and not any("alternatives" in q for q in claims)
            and not any(v["record_id"] == key and v["field"].startswith("/attributes/status")
                        for q in record["qualifications"] for v in q["targets"]),
            f"{key}: competing class or status")
    if result is None:
        require(prior is None and claims and all(q["support"] in {"unresolved", "ambiguous"} for q in claims)
                and not step.get("text"), f"{key}: changed hold")
    else:
        require(all(q["support"] == "well_supported" for q in claims),
                f"{key}: unsupported subject")
        if change := step.get("revise"):
            require(change in step["claims"] and step["text"].strip(),
                    f"{key}: missing positive assessment")
            reason = index[index[change]["reasoning_ref"]]
            require(set(reason["evidence_refs"]) <= set(refs)
                    and sum(q["reasoning_ref"] == reason["id"] for q in record["qualifications"]) == 1,
                    f"{key}: shared or incomplete grounds")
        elif claims:
            require(prior == result and not step.get("text"), f"{key}: old class reason needs revision")
        else:
            require(step["text"].strip() and "q_phase_item_" + key not in index
                    and "reason_phase_item_" + key not in index, f"{key}: missing contextual assessment")
    return item


def repair(record, plan, original):
    """Review all pins before changing any item or reason."""
    evidence, _ = _witness(record["document"], original)
    index = local_index(record)
    require(plan and len({step["item"] for step in plan}) == len(plan),
            "missing or repeated caption decision")
    items = [_prepare(record, step, index, evidence) for step in plan]
    revised = [s["revise"] for s in plan if s.get("revise")]
    require(len(set(revised)) == len(revised), "competing changes to one assessment")
    edits = []
    for step, item in zip(plan, items, strict=True):
        key = step["item"]
        item.update(designation=None, native_term_id=None, type_id=step["result"])
        if step["mode"] in {"status", "restore"}:
            item.setdefault("attributes", {})["status"] = dict(
                value=step["term"], evidence=step["designation"])
        claims = list(step["claims"])
        if change := step.get("revise"):
            reason = index[index[change]["reasoning_ref"]]
            reason.update(evidence_refs=step["refs"], text=step["text"])
        elif not claims:
            qid, rid = "q_phase_item_" + key, "reason_phase_item_" + key
            record["qualifications"].append(dict(id=qid, targets=[_field(key, "/type_id")],
                support="well_supported", impact=["meaning", "evidence_dependence"],
                reasoning_ref=rid))
            record["reasoning"].append(dict(id=rid, evidence_refs=step["refs"],
                premise_refs=[], text=step["text"]))
            claims.append(qid)
        edits.append(dict(id=key, mode=step["mode"], prior=step["prior"],
                          result=step["result"], assessments=claims))
    return edits
