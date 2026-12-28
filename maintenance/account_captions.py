"""Keep source-local account captions separate from inherited material classes."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index, native_term_id


def decisions():
    return decisions_for("account_captions", key="item")


# Exact readings in the reviewed set. Never strip editorial marks in a write.
_LABELS = {
    "gub-ba", "gub-[ba]", "gub#-[ba]", "zi-ga", "zi-ga#", "zi-[ga]",
    "ri-ri-ga", "ri-ri-ga#", "ri-[ri-ga]", "la2-ia3", "la2-ia3-am3", "mu-kux(DU)",
}
_HEADINGS = {
    "szunigin la2-ia3", "szunigin# la2-ia3", "[szunigin ...] la2-ia3",
    "szunigin ($ blank space $) la2-ia3", "szunigin ($ blank space $) zi-ga",
    "[la2-ia3 ...]", "la2-ia3 [...]", "la2-i3 ($ blank space $)",
}


def _points(x, refs):
    return {(p["line"], i) for ref in refs for p in x[ref]["spans"]
            for i in range(p["token_start"], p["token_end"])}


def relations(record, x, entry, refs, label):
    points = _points(x, refs)
    return [rel["id"] for rel in record["relations"]
            if rel.get("subject_id") == entry and rel["type"] == "unclassified"
            and any(f" {label} " in f" {line} " for line in (rel.get("native_label") or "").splitlines())
            and points <= _points(x, rel["evidence"])]


def binding(record, x, step):
    key, host = step["item"], x[step["entry"]]
    claims = [q for q in record["qualifications"] if any(
        t["record_id"] in (key, host["id"], step["measure"]) for t in q["targets"])]
    return digest(encode([record["document"]["source_version"], host, claims,
                          [x[q["reasoning_ref"]] for q in claims],
                          [x[k] for k in step["relations"] + step["refs"]],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, x, evidence, step):
    host, item = x[step["entry"]], x[step["item"]]
    key, word = item["id"], step["label"]
    refs = item["designation"]
    require(host in record["entries"] and item in host["items"] and refs
            and refs == step["designation"] and len(refs) == 1 and word == evidence[refs[0]]
            and word in _LABELS | _HEADINGS and item["native_term_id"] == native_term_id(refs, evidence)
            and step["line"] == x[refs[0]]["spans"][0]["line"]
            and step["pin"] == binding(record, x, step), f"{key}: changed caption or context")
    amounts = [m for m in host.get("measurements") or [] if m["subject_ref"] == key]
    if amounts:
        require(len(amounts) == 1 and amounts[0]["id"] == step["measure"]
                and amounts[0]["function"] == "amount", f"{key}: changed amount")
    else:
        require(not step["measure"] and word.startswith("szunigin") and host["kind"] in {"total", "balance"},
                f"{key}: different unmeasured topic")
    rels = relations(record, x, host["id"], refs, word)
    status = item.get("attributes", {}).get("status")
    require(rels == step["relations"] and (rels or word in _LABELS)
            and (status is None or status == dict(value=item["native_term_id"], evidence=refs))
            and (status is None and not rels) == step["add_status"], f"{key}: changed status")
    target = dict(record_id=key, field="/type_id")
    qs = [q for q in record["qualifications"] if any(t["record_id"] == key for t in q["targets"])]
    require([q["id"] for q in qs] == step["claims"] and all(
        target in q["targets"] and "alternatives" not in q for q in qs), f"{key}: competing support")
    if item["type_id"] is None:
        require(qs and all(q["support"] == "unresolved" for q in qs)
                and word in {"mu-kux(DU)", "la2-ia3"} and len(amounts) == 1
                and amounts[0]["adopted"]["dimension"] == "capacity", f"{key}: changed material hold")
    else:
        require(item["type_id"] == "unclassified" and word != "mu-kux(DU)"
                and all(q["support"] == "well_supported" for q in qs)
                and any(i["type_id"] in {"sheep", "goat", "lamb", "ox", "donkey"}
                        for e in record["entries"] for i in e.get("items") or [])
                and all(not m["adopted"] or m["adopted"]["dimension"] == "count" for m in amounts),
                f"{key}: different livestock account")
    if qs:
        require(not step["text"] and not step["refs"], f"{key}: unexpected assessment")
    else:
        require(step["text"].strip() and set(refs) < set(step["refs"]) <= evidence.keys()
                and len({n for n, _ in _points(x, step["refs"])}) > 1
                and "q_account_caption_" + key not in x and "reason_account_caption_" + key not in x,
                f"{key}: missing context or repeated assessment")


def repair(record, plan, original):
    evidence, _ = _witness(record["document"], original)
    x = local_index(record)
    require(plan and len(plan) == len({step["item"] for step in plan}), "empty or duplicate captions")
    for step in plan:
        _check(record, x, evidence, step)
    edits = []
    for step in plan:
        key = step["item"]
        item = x[key]
        if step["add_status"]:
            item.setdefault("attributes", {})["status"] = dict(value=item["native_term_id"],
                                                               evidence=item["designation"])
        item.update(designation=None, native_term_id=None)
        qid = None
        if not step["claims"]:
            qid, rid = "q_account_caption_" + key, "reason_account_caption_" + key
            record["qualifications"].append(dict(id=qid, targets=[dict(record_id=key, field="/type_id")],
                support="well_supported", reasoning_ref=rid, impact=["meaning", "evidence_dependence"]))
            record["reasoning"].append(dict(id=rid, text=step["text"],
                evidence_refs=list(step["refs"]), premise_refs=[]))
        edits.append(dict(id=key, assessment=qid, added_status=step["add_status"]))
    return edits
