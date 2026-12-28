"""Limit V1 null reasons to withheld fields without changing the assessed readings."""

from .storage import decisions_for, require
from .validator import _witness, extract_evidence, local_index, resolve_target, source_lines


def decisions():
    return decisions_for("absence", key=0)


def positive_targets(record):
    index = local_index(record)
    for claim in record["qualifications"]:
        if claim.get("null_reason") and all(
            resolve_target(index, ref) is not None for ref in claim["targets"]
        ):
            yield claim


def _contains_null(value):
    if isinstance(value, dict):
        return any(_contains_null(v) for v in value.values())
    if isinstance(value, list):
        return any(_contains_null(v) for v in value)
    return value is None


def errors(record):
    index = local_index(record)
    for claim in positive_targets(record):
        if not any(_contains_null(resolve_target(index, ref)) for ref in claim["targets"]):
            yield f"{claim['id']}: null_reason without a null target"


def repair(record, plan, original=None):
    """Narrow an enclosing reference or retire only a misapplied absence label."""
    index = local_index(record)
    positive = {q["id"] for q in positive_targets(record)}
    edits = []
    for key, cause, field in plan:
        claim = index[key]
        require(key in positive and claim["null_reason"] == cause,
                f"{key}: changed or already withheld target")
        if field is None:
            del claim["null_reason"]
        else:
            require(len(claim["targets"]) == 1 and "alternatives" not in claim,
                    f"{key}: cannot redirect a shared or conditional assessment")
            target = claim["targets"][0]
            current = resolve_target(index, target)
            if field == "/value/code":
                require(target["field"] == "/value", f"{key}: not a lexical value")
                target["field"] = field
            else:
                require(field == "/member_measurement_ids" and target["field"] == "/membership",
                        f"{key}: unexpected membership scope")
                target.update(record_id=current["id"], field=field)
            require(resolve_target(index, target) is None, f"{key}: missing underlying null")
        edits.append(dict(id=key, prior=cause, target=field))
    return edits


def losses(record, plan, original):
    """Distinguish specific losses from fields absent in a legible passage."""
    _witness(record["document"], original)
    index = local_index(record)
    lines = source_lines(original)
    changes = []
    for key, old, new, targets, anchors, text in plan:
        claim = index[key]
        require(claim in record["qualifications"] and claim.get("null_reason") == old == "not_written"
                and new == "unreadable" and claim["support"] == "unresolved"
                and "alternatives" not in claim, f"{key}: changed or conditional assessment")
        require(claim["targets"] == [dict(record_id=k, field=f) for k, f in targets]
                and all(resolve_target(index, x) is None for x in claim["targets"]),
                f"{key}: changed or positive targets")
        reason = index[claim["reasoning_ref"]]
        require(reason["text"] == text and reason["evidence_refs"] == [k for k, _, _ in anchors],
                f"{key}: changed reason or anchor")
        for ref, line, literal in anchors:
            span = index[ref]["spans"]
            require(len(span) == 1 and span[0]["line"] == line
                    and extract_evidence(index[ref], lines) == literal,
                    f"{key}: mismatched loss anchor")
        if record["document"]["source_id"] == "P111716":
            require(lines[4].strip() == "$ rest broken" and anchors[0][1] == 6,
                    f"{key}: no broken lead-in")
        else:
            require(any("[...]" in literal for _, _, literal in anchors), f"{key}: no literal loss")
        claim["null_reason"] = new
        changes.append(dict(id=key, prior=old, result=new, targets=targets))
    return changes
