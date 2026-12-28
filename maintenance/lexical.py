"""Reselect the words naming an item, keeping the complete source expressions."""

from . import designations
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import extract_evidence, local_index


def decisions():
    return decisions_for("lexical", key="id")


def repair(record, plan, original):
    """Apply individually selected readings on an authenticated predecessor."""
    editor = RecordBuilder._for_edit(record, original, namespace="lex")
    index = local_index(record)
    by_id = {p["id"]: p for p in plan}
    require(plan and len(plan) == len(by_id), "empty or duplicate item decision")
    claims = {(t["record_id"], t["field"]): q for q in record["qualifications"]
              for t in q["targets"] if q["support"] == "well_supported"}
    for key, step in by_id.items():
        item = index[key]
        old = item["designation"]
        line = step["line"]
        require(item in index[step["owner"]]["items"] and item["type_id"] == step["type"]
                and old == step["prior"] and old
                and all(s["line"] == line for k in old for s in index[k]["spans"])
                and all(s["line"] == line for s in step["spans"])
                and " ".join(extract_evidence(index[k], editor.lines) for k in old) == step["before"],
                f"{key}: changed item, line or prior wording")
        if "purpose" in step:
            purpose = index[step["purpose"]]
            require(purpose["category"] == "remuneration" and purpose["evidence"] == old
                    and purpose["native_term"] == step["before"] and step["literal"]
                    and any(link["ref"] == purpose["id"] and link["evidence"] == old
                            for link in index[step["owner"]]["purposes"]),
                    f"{key}: changed purpose counterpart")
        if "basis" in step:
            basis = step["basis"]
            require((key, "/type_id") not in claims and item["type_id"] is not None
                    and basis["text"].strip() and set(old) <= set(basis["refs"])
                    and all(index[k].get("spans") for k in basis["refs"])
                    and all(index[k]["support"] == "well_supported" for k in basis["premises"]),
                    f"{key}: check inherited classification")
        elif not step["spans"] and item["type_id"] is not None:
            require((key, "/type_id") in claims, f"{key}: missing contextual type")
    results = designations.apply(record, by_id, original)
    for result in results:
        key = result["id"]
        if "purpose" in by_id[key]:
            purpose = index[by_id[key]["purpose"]]
            purpose.update(evidence=result["result"].copy(), native_term=by_id[key]["literal"])
            result["purpose"] = purpose["id"]
        basis = by_id[key].get("basis")
        if basis:
            result["qid"] = editor.qualify(
                [dict(record_id=key, field="/type_id")], "well_supported",
                ["meaning", "evidence_dependence"], basis["text"], basis["refs"],
                premise_refs=basis["premises"])
    return results
