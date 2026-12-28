"""Preserve limits of local purpose references on the entity field itself."""
import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("purpose_scope", key="purpose")


def _points(ix, refs):
    return {(sp["line"], pos) for key in refs for sp in ix[key]["spans"]
            for pos in range(sp["token_start"], sp["token_end"])}


def _prepare(record, ix, lines, step):
    purpose, q = ix[step["purpose"]], ix[step["claim"]]
    note = ix[q["reasoning_ref"]]
    refs = purpose["entity_refs"]
    mentions = [ix[key] for key in refs]
    require(purpose in record["document"]["purposes"] and refs and len(set(refs)) == len(refs)
            and all(m in record["mentions"] and m.get("literal") for m in mentions)
            and q["support"] == "well_supported" and "alternatives" not in q
            and dict(record_id=purpose["id"], field="/category") in q["targets"],
            "changed purpose or entity")
    require(digest(encode([purpose, q, note, mentions])) == step["pin"], "changed claim")
    targets = [dict(record_id=purpose["id"], field="/entity_refs")]
    require(not any(t in other["targets"] for other in record["qualifications"] for t in targets),
            "existing reference assessment")
    require(not any(other["support"] != "well_supported" or "alternatives" in other
                    for other in record["qualifications"]
                    if any(t["record_id"] == purpose["id"] and
                           t["field"] in {"/category", "/entity_refs"} for t in other["targets"])),
            "disputed purpose")
    pts = _points(ix, purpose["evidence"])
    nums = sorted({n for n, pos in pts})
    words = [list(line_tokens(lines[n - 1])) for n in nums]
    require(nums == step["lines"] and words == step["words"]
            and all(_points(ix, m["evidence"]) <= pts for m in mentions),
            "changed caption or reference")
    reason = _points(ix, note["evidence_refs"])
    require(all(_points(ix, m["evidence"]) & reason for m in mentions),
            "reference outside assessment evidence")
    raw = " ".join(" ".join(row) for row in words)
    normalized = re.sub(r"[#\[\]<>!?]", "", raw)
    category = purpose["category"]
    if category == "debt_or_obligation":
        require(re.search(r"(?:ur5-ra|su-su-dam|la2-ia3 su-ga|ur5-re-dam)", normalized),
                "missing obligation caption")
        text = ("The references identify the parties or classes in this account caption. "
                "The reference list alone supplies neither a completed repayment nor "
                "a separate loan, interest rate or maturity date.")
    elif category == "other":
        require(any(row[0] == "mu" and row[-1].endswith("-sze3") for row in words),
                "missing named purpose")
        text = ("The named reference belongs to the mu ... -sze3 purpose clause. "
                "This association alone establishes neither the source nor the recipient "
                "of a completed delivery.")
    elif category == "subsistence":
        require(re.search(r"(?:^| )(?:sze-ba|sza3-gal)(?: |$)", normalized),
                "missing provision caption")
        text = ("The references belong to the written provision designation. "
                "They do not independently establish a headcount, a separate delivery "
                "for each reference or an equal share.")
    elif category == "ritual_or_festival":
        require(re.search(r"(?:^| )(?:a-ru-a|sa2-du11|ki-a-nag)(?: |$)", normalized),
                "missing dedication or offering")
        text = ("The names belong to this dedication, offering or memorial caption. "
                "The reference list alone supplies neither a separate physical delivery "
                "nor proof that the rite took place.")
    else:
        raise ValueError("unreviewed purpose")
    evidence = list(dict.fromkeys([*note["evidence_refs"], *purpose["evidence"],
                                  *(ref for m in mentions for ref in m["evidence"])]))
    return targets, text, evidence, note["id"]


def repair(record, plan, original):
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({step["purpose"] for step in plan}), "duplicate purpose")
    pending = [_prepare(record, ix, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="purpose_scope")
    edits = []
    for step, (targets, text, evidence, premise) in zip(plan, pending):
        claim = editor.qualify(targets, "well_supported", ["permitted_use"], text, evidence,
                               premise_refs=[premise])
        edits.append(dict(id=step["purpose"], assessment=claim, targets=targets))
    return edits
