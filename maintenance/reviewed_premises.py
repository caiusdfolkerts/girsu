"""Reconcile reviewed explanations with the exact field and surviving witness.

Each decision pins its prior assessment, reason, posting, same-field assessments
and cited evidence. The predecessor hash is checked by the amendment dispatcher.
"""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index, resolve_target


def decisions():
    return decisions_for("reviewed_premises", key="claim")


def _scope(record, index, claim):
    target, = claim["targets"]
    key = target["record_id"]
    hosts = [e for e in record["entries"]
             if any(obj["id"] == key for field in ("items", "measurements")
                    for obj in e.get(field) or [])]
    require(len(hosts) == 1, f"{key}: changed posting")
    others = [q for q in record["qualifications"] if target in q["targets"]]
    return target, hosts[0], others


def _binding(record, index, claim, literals, context):
    _, host, claims = _scope(record, index, claim)
    notes = [index[q["reasoning_ref"]] for q in claims]
    refs = {ref for n in notes for ref in n["evidence_refs"]}.union(context)
    source = record["document"]
    return digest(encode([source["source_id"], source["source_version"], host, claims, notes, context,
                          [[index[ref], literals[ref]] for ref in sorted(refs)]]))


def _check(record, index, literals, step):
    key = step["claim"]
    claim = index.get(key)
    require(claim in record["qualifications"] and len(claim["targets"]) == 1
            and not claim.get("alternatives") and not claim.get("reading_marks"),
            f"{key}: changed assessment or protected readings")
    target, _, others = _scope(record, index, claim)
    require(target["field"] in {"/type_id", "/adopted", "/function"}
            and resolve_target(index, target) is None
            and _binding(record, index, claim, literals, step["context"]) == step["binding"],
            f"{key}: changed target, reasoning or evidence")
    note = index[claim["reasoning_ref"]]
    require(note in record["reasoning"] and not note["premise_refs"]
            and not note.get("supporting_evidence_refs")
            and step["text"].strip() and step["text"] != note["text"],
            f"{key}: unsupported or empty explanation")
    if step["hold"] is None:
        require(claim["support"] == "unresolved" and claim.get("null_reason")
                and not any(q is not claim and q["support"] != "well_supported" for q in others),
                f"{key}: expected an independent hold")
        return claim, note, note

    hold = index.get(step["hold"])
    require(claim["support"] == "well_supported" and not claim.get("null_reason")
            and hold in others and hold["support"] == "unresolved"
            and hold.get("null_reason") and not hold.get("alternatives")
            and not hold.get("reading_marks") and set(claim["impact"]) <= set(hold["impact"]),
            f"{key}: missing covering assessment")
    kept = index[hold["reasoning_ref"]]
    require(kept in record["reasoning"] and not kept["premise_refs"]
            and not kept.get("supporting_evidence_refs")
            and kept["id"] != note["id"] and step["text"] != kept["text"],
            f"{key}: changed retained explanation")
    # The withdrawn IDs must have no other structural users.
    require(encode(record).count(encode(key).rstrip()) == 1
            and encode(record).count(encode(note["id"]).rstrip()) == 2,
            f"{key}: shared assessment or reason")
    return claim, note, kept


def repair(record, plan, original):
    literals, _ = _witness(record["document"], original)
    index = local_index(record)
    require(plan and len({step["claim"] for step in plan}) == len(plan),
            "missing or repeated premise decision")
    checked = [_check(record, index, literals, step) for step in plan]
    require(len({kept["id"] for _, _, kept in checked}) == len(plan),
            "overlapping retained explanations")
    claims, reasons = record["qualifications"], record["reasoning"]
    removed, changes = set(), []
    for step, (claim, note, kept) in zip(plan, checked, strict=True):
        edit = dict(id=claim["id"], target=claim["targets"][0],
                    retained=step["hold"] or claim["id"], reason=kept["id"],
                    before=kept.copy(), after=dict(kept, text=step["text"]))
        edit["after"]["evidence_refs"] = list(dict.fromkeys(
            kept["evidence_refs"] + note["evidence_refs"] + step["context"]))
        if kept is not note:
            edit["withdrawn"] = dict(qualification=claim, reason=note,
                                     qualification_index=claims.index(claim),
                                     reason_index=reasons.index(note))
            removed.update((claim["id"], note["id"]))
        kept.update(edit["after"])
        changes.append(edit)
    claims[:] = [q for q in claims if q["id"] not in removed]
    reasons[:] = [n for n in reasons if n["id"] not in removed]
    return changes
