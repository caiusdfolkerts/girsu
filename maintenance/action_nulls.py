"""Withhold a genuinely disputed stage without altering the supported operation."""

from .storage import decisions_for, require
from .validator import line_tokens, local_index, source_lines


def decisions():
    return decisions_for("action_nulls", key=0)


def repair(record, plan, original):
    index = local_index(record)
    text = source_lines(original)
    require(len({step[0] for step in plan}) == len(plan), "repeated action")
    ready = []
    for key, qid, anchor, line, clause, interpretation in plan:
        action, claim = index[key], index[qid]
        stage = {"record_id": key, "field": "/state"}
        predicate = {"record_id": key, "field": "/type"}
        refs = [q["id"] for q in record["qualifications"] if stage in q["targets"]]
        tokens = line_tokens(text[line - 1])
        require(refs == [qid] and claim["support"] == "ambiguous"
                and "meaning" in claim["impact"] and "permitted_use" in claim["impact"]
                and action["state"] == "unspecified" and action["evidence"] == [anchor]
                and anchor in index[claim["reasoning_ref"]]["evidence_refs"]
                and index[anchor]["spans"] == [{"line": line, "token_start": 0, "token_end": len(tokens)}]
                and " ".join(tokens) == clause, f"{key}: changed action or disputed clause")
        if interpretation == "iterative":
            require(action["type"] == "other" and action["native_label"] == clause == "ni-ib2-ku4-ku4"
                    and claim["targets"] == [stage] and "alternatives" not in claim
                    and "null_reason" not in claim
                    and "without deciding completed versus prospective" in index[claim["reasoning_ref"]]["text"],
                    f"{key}: expected unresolved stage of iterative entry")
        else:
            require((interpretation == "receipt" and "ku4?" in clause)
                    or (interpretation == "inventory" and clause == "i3-[gal2]"),
                    f"{key}: unexpected conditional verb")
            value = "source_asserts_completed" if interpretation == "receipt" else "stated"
            assignments = [{"target": predicate, "value": interpretation}, {"target": stage, "value": value}]
            require(action["type"] is None and claim["targets"] == [predicate, stage]
                    and claim.get("null_reason") == "unreadable"
                    and claim.get("alternatives") == {"exhaustive": False, "options": [
                        {"id": "opt" + key.removeprefix("action"), "assignments": assignments}]},
                    f"{key}: changed or independent state alternative")
        ready.append((action, claim))
    for action, claim in ready:
        action["state"] = None
        claim.setdefault("null_reason", "unresolved")
    return [dict(id=action["id"], qualification=claim["id"], prior="unspecified", field="/state")
            for action, claim in ready]
