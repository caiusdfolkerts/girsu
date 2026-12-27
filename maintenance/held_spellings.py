"""Withdraw reviewed adoption claims on spellings already held null."""

from functools import cache
from pathlib import Path

from .storage import canonical, digest, encode, require
from .validator import _witness, local_index


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "held_spellings.jsonl"
    with path.open("rb") as stream:
        for raw in stream:
            row = canonical(raw)
            sid = row["source_id"]
            require(sid not in pins and row["keys"], f"{sid}: duplicate or empty spelling plan")
            pins[sid] = row["version_hash"], row["keys"]
    return pins


def _binding(index, step):
    """Pin both assessments and their reasons after earlier amendments."""
    claim, hold = index[step["claim"]], index[step["hold"]]
    return digest(encode([index[step["mention"]], claim, index[claim["reasoning_ref"]],
                          hold, index[hold["reasoning_ref"]]]))


def repair(record, plan, original):
    """Preserve the covering hold, without altering readings, targets or options."""
    evidence, _ = _witness(record["document"], original)
    index = local_index(record)
    claims = record["qualifications"]
    reasons = record["reasoning"]
    changes, remove = [], set()
    for step in plan:
        key = step["mention"]
        mention = index[key]
        claim, hold = index[step["claim"]], index[step["hold"]]
        note, retained = index[claim["reasoning_ref"]], index[hold["reasoning_ref"]]
        target = dict(record_id=key, field="/search_form")
        require(mention["search_form"] is None
                and mention["literal"] == "\n".join(evidence[t] for t in mention["evidence"])
                and claim["support"] == "well_supported" and claim["targets"] == [target]
                and hold["support"] in {"unresolved", "ambiguous"} and target in hold["targets"]
                and not ({"alternatives", "reading_marks"} & claim.keys())
                and not note["premise_refs"] and not note.get("supporting_evidence_refs")
                and sum(q["reasoning_ref"] == note["id"] for q in claims) == 1
                and claim["id"] not in remove and _binding(index, step) == step["binding"],
                f"{key}: changed or dependent spelling assessment")
        remove.update((claim["id"], note["id"]))
        changes.append(dict(mention=key, claim=claim["id"], reason=note["id"],
                            hold=hold["id"], retained=retained["id"]))
    for change in changes:
        refs = index[change["retained"]]["evidence_refs"]
        for ref in index[change["reason"]]["evidence_refs"]:
            if ref not in refs:
                refs.append(ref)
    claims[:] = [q for q in claims if q["id"] not in remove]
    reasons[:] = [note for note in reasons if note["id"] not in remove]
    return changes
