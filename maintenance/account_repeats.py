"""Link the measured counterparts of reviewed account repetitions."""

from collections import Counter
from itertools import combinations, product

from .author import RecordBuilder
from .correspondence import _check_operands, _compatible, _local_witness
from .storage import decisions_for, require
from .validator.common import local_index


def decisions():
    return decisions_for("account_repeats", key="relation")


def repair(record, plan, original):
    """Distinguish supported pairs from restrictions on cross-witness arithmetic."""
    editor = RecordBuilder._for_edit(record, original, namespace="repeat")
    index = local_index(record)
    entries = {e["id"]: e for e in record["entries"]}
    items = {x["id"]: x for e in entries.values() for x in e.get("items") or ()}
    grouped = {m for r in record["relations"] if r["type"] == "repeated_representation"
               for m in r["members"] or ()}
    held = {(t["record_id"], t["field"]) for q in record["qualifications"]
            if q["support"] != "well_supported" for t in q["targets"]}
    edits = []
    for step in plan:
        key = step["relation"]
        rel = index[key]
        require(rel in record["relations"] and rel["type"] == "repeated_representation"
                and len(rel["members"] or ()) == 2, f"{key}: expected entry pair")
        first, second = (entries[k] for k in rel["members"])
        targets, pairs, refs = [], [], list(rel["evidence"])
        for left, right in step["pairs"]:
            a, b = index[left], index[right]
            for m, e in ((a, first), (b, second)):
                require(m in e["measurements"] and m["id"] not in grouped and m["adopted"]
                        and _local_witness(m, index[e["part_id"]], index),
                        f"{key}: missing local amount or already paired")
                refs.extend(m["evidence"])
                grouped.add(m["id"])
            _check_operands(a, b, first, second, items, held, key, key)
            rid = f"repeat_{left}_{right}"
            require(rid not in index, f"{key}: occupied relation ID")
            anchors = a["evidence"] + b["evidence"] + rel["evidence"]
            pairs.append(dict(id=rid, type="repeated_representation", members=[left, right],
                              evidence=list(dict.fromkeys(anchors))))
            targets.append(dict(record_id=rid, field="/members"))
        for mid in step.get("restrict", ()):
            m = index[mid]
            require(mid not in grouped and m["adopted"]
                    and any(m in e["measurements"] for e in (first, second)),
                    f"{key}: restriction outside entry pair")
            refs.extend(m["evidence"])
            targets.append(dict(record_id=mid, field="/adopted"))
        require(targets and len({t["record_id"] for t in targets}) == len(targets),
                f"{key}: missing or repeated targets")
        if "claim" in step:
            qid = step["claim"]
            q = index[qid]
            require(q in record["qualifications"] and q["support"] == "well_supported"
                    and "permitted_use" in q["impact"] and "alternatives" not in q
                    and dict(record_id=key, field="/members") in q["targets"]
                    and not any(t in q["targets"] for t in targets), f"{key}: changed basis")
            q["targets"].extend(targets)
        else:
            require(step["text"].strip(), f"{key}: missing assessment")
            impact = ["permitted_use"]
            if pairs:
                impact.extend(["meaning", "evidence_dependence"])
            qid = editor.qualify(targets, "well_supported", impact, step["text"],
                                 list(dict.fromkeys(refs)), premise_refs=step.get("premises"))
        record["relations"].extend(pairs)
        edits.append(dict(id=key, assessment=qid, targets=targets))
    return edits


def errors(record):
    """Report unaddressed amounts in an explicit documentary repetition.

    A shared restriction can rule out summing two readings even when the
    evidence cannot support a numerical group. Never infer one here.
    """
    repeats = [r for r in record["relations"]
               if r["type"] == "repeated_representation" and r["members"]]
    if not repeats:
        return
    entries = {e["id"]: e for e in record["entries"]}
    documents = [r for r in repeats if r["members"][0] in entries]
    if not documents:
        return
    controls = [set(r["members"]) for r in repeats if r["members"][0] not in entries]
    for e in entries.values():
        group = e.get("membership")
        if group and group["member_measurement_ids"]:
            controls.append({group["target_measurement_ref"], *group["member_measurement_ids"]})
    for q in record["qualifications"]:
        if "permitted_use" in q["impact"]:
            keys = {t["record_id"] for t in q["targets"] if t["field"] == "/adopted"}
            if len(keys) > 1:
                controls.append(keys)
    items = {x["id"]: x for e in entries.values() for x in e.get("items") or ()}
    for rel in documents:
        for first, second in combinations(rel["members"], 2):
            left = entries[first].get("measurements") or ()
            right = entries[second].get("measurements") or ()
            pairs = [(a["id"], b["id"]) for a, b in product(left, right)
                     if a["subject_ref"] in items and b["subject_ref"] in items
                     and _compatible(a, b, items)]
            counts = Counter(k for pair in pairs for k in pair)
            for a, b in pairs:
                if counts[a] == counts[b] == 1 and not any(
                    a in group and b in group for group in controls
                ):
                    yield f"{rel['id']}: no numerical scope for {a} and {b}"
