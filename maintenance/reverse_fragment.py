"""Consolidate the reverse item hold after reviewed_premises on P114582."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("reverse_fragment", key="claim")


def _binding(record, index):
    keys = ("entry6", "q6", "reason6", "q7", "reason7", "q8", "reason8",
            "ev4", "ev20", "ev21", "ev22", "ev23", "ev24")
    return digest(encode([record["document"]["source_version"], [index[k] for k in keys]]))


def repair(record, plan, original):
    step, = plan
    evidence, _ = _witness(record["document"], original)
    index = local_index(record)
    item, measured = index["item6"], index["measure6"]
    claims, reasons = record["qualifications"], record["reasoning"]
    q7, q8 = index["q7"], index["q8"]
    old, kept = index["reason7"], index["reason8"]
    target = dict(record_id="item6", field="/type_id")
    require(record["document"]["source_id"] == "P114582" and step["claim"] == "q8"
            and _binding(record, index) == step["binding"]
            and [q for q in claims if target in q["targets"]] == [q7, q8]
            and q7["targets"] == q8["targets"] == [target]
            and q7["support"] == q8["support"] == "unresolved"
            and q7["null_reason"] == "not_written" and q8["null_reason"] == "unreadable"
            and q7["impact"] == q8["impact"] and not any(
                q.get("alternatives") or q.get("reading_marks") for q in (q7, q8))
            and item["type_id"] is None and measured["adopted"] is None
            and measured["subject_ref"] == item["id"]
            and [t["number"] for t in measured["expression"]["terms"]] == ["540", None, "360", None]
            and evidence["ev24"] == "9(gesz2) [...] 6(gesz2) [...]" and evidence["ev4"] == "udu"
            and not any(n.get("premise_refs") or n.get("supporting_evidence_refs")
                        for n in (old, kept)) and step["text"].strip(),
            "P114582: changed reverse context or missing preceding assessment repair")
    require(encode(record).count(b'"q7"') == 2 and encode(record).count(b'"reason7"') == 2
            and encode(record).count(b'"reason8"') == 2,
            "P114582: shared reverse assessment")
    edit = dict(id="q8", target=target, before=kept.copy(),
                after=dict(kept, text=step["text"],
                           evidence_refs=list(dict.fromkeys(kept["evidence_refs"] + old["evidence_refs"]))),
                withdrawn=dict(qualification=q7, reason=old,
                               qualification_index=claims.index(q7), reason_index=reasons.index(old)))
    kept.update(edit["after"])
    claims.remove(q7)
    reasons.remove(old)
    record["document"]["important_uncertainty"].remove("q7")
    return [edit]
