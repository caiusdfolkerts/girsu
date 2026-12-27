"""Withhold reviewed unknown item classes while preserving native quantities."""

from functools import cache
from pathlib import Path

from .storage import canonical, digest, encode, require
from .validator import _witness, local_index


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "item_holds.jsonl"
    with path.open("rb") as stream:
        for raw in stream:
            row = canonical(raw)
            sid = row["source_id"]
            require(sid not in pins and row["claims"], f"{sid}: duplicate or empty item plan")
            pins[sid] = row["version_hash"], row["claims"]
    return pins


def _binding(index, step):
    """Match the exact post-amendment items, qualification and supporting passage."""
    claim = index[step["claim"]]
    reason = index[claim["reasoning_ref"]]
    items = [index[key] for key in step["items"]]
    anchors = [index[ref] for ref in reason["evidence_refs"]]
    return digest(encode([items, claim, reason, anchors]))


def repair(record, plan, original):
    """An unidentified subject has no adopted type, even if its quantity is known."""
    _witness(record["document"], original)
    index = local_index(record)
    claims = record["qualifications"]
    items = {item["id"] for entry in record["entries"] for item in entry.get("items") or []}
    seen = set()
    reserved = set(index)
    pending = []
    for step in plan:
        keys, cause = step["items"], step["cause"]
        claim = index[step["claim"]]
        reason = index[claim["reasoning_ref"]]
        targets = [dict(record_id=key, field="/type_id") for key in keys]
        require(keys and len(set(keys)) == len(keys) and not seen.intersection(keys)
                and set(keys) <= items and all(index[k]["type_id"] == "unclassified" for k in keys)
                and claim["support"] in {"ambiguous", "unresolved"}
                and "alternatives" not in claim and not reason["premise_refs"]
                and not reason.get("supporting_evidence_refs")
                and cause in {"not_written", "unreadable", "unresolved"}
                and claim.get("null_reason") in (None, cause)
                and all(target in claim["targets"] for target in targets)
                and not any(t in other["targets"] for other in claims if other is not claim
                            for t in targets)
                and _binding(index, step) == step["binding"],
                f"{claim['id']}: changed or competing item assessment")
        seen.update(keys)
        split = step.get("split")
        if split:
            ids = {split["claim"], split["reason"]}
            require(len(keys) == 1 and len(ids) == 2 and not ids.intersection(reserved)
                    and claim["support"] == "unresolved" and claim.get("null_reason") is None
                    and len(claim["targets"]) == 2 and not step.get("text")
                    and not claim.get("reading_marks") and split["text"].strip()
                    and any(t["field"] == "/subject_ref" for t in claim["targets"]),
                    f"{claim['id']}: unexpected shared subject assessment")
            reserved.update(ids)
        else:
            require(claim.get("null_reason") == cause or claim["targets"] == targets,
                    f"{claim['id']}: cannot extend a cause to other targets")
            if "text" in step:
                require(claim["targets"] == targets and step["text"].strip(),
                        f"{claim['id']}: cannot rewrite a shared rationale")
                require(sum(other["reasoning_ref"] == reason["id"] for other in claims) == 1,
                        f"{claim['id']}: rationale is shared")
        pending.append((step, claim, reason, targets))

    changes = []
    for step, claim, reason, targets in pending:
        cause = step["cause"]
        split = step.get("split")
        if split:
            claim["targets"].remove(targets[0])
            claim = dict(id=split["claim"], support="unresolved", null_reason=cause,
                         impact=list(claim["impact"]), targets=targets, reasoning_ref=split["reason"])
            reason = dict(id=split["reason"], premise_refs=[], text=split["text"],
                          evidence_refs=list(reason["evidence_refs"]))
            claims.append(claim)
            record["reasoning"].append(reason)
        else:
            claim["null_reason"] = cause
            if "text" in step:
                reason["text"] = step["text"]
        for key in step["items"]:
            index[key]["type_id"] = None
            changes.append(dict(item=key, prior="unclassified", assessment=claim["id"],
                                reason=reason["id"], cause=cause))
    return changes
