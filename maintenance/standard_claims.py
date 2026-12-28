"""Retarget an existing standard assessment to its explicitly scoped relation.

The amendment dispatcher checks the exact predecessor hash. A null result
is never filled. Independent quantity holds and use restrictions are kept.
"""
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("standard_claims", key="claim")


def _check(record, index, literals, claim, item):
    measured, relation, hold = (index[item[k]] for k in ("measure", "relation", "hold"))
    entry = index[item["entry"]]
    amount = measured["id"]
    key = relation["id"]
    old = dict(record_id=amount, field="/adopted")
    new = dict(record_id=key, field="/value")
    require(claim["targets"].count(old) == 1 and new not in claim["targets"]
            and measured in entry["measurements"] and measured["adopted"] is None
            and measured["function"] in {"amount", "rate"} and measured["expression"]
            and not measured.get("derivation"),
            f"{amount}: changed held measurement")
    # Only the grain rate can carry a capacity standard in a joint area/rate row.
    siblings = [m for m in entry["measurements"] if m is not measured]
    require(not siblings or (measured["function"] == "rate" and len(siblings) == 1
            and (siblings[0].get("adopted") or {}).get("dimension") == "area"
            and not siblings[0]["adopted"].get("standard_ref")
            and not siblings[0]["adopted"].get("native_standard")),
            f"{amount}: mixed or competing standard scope")
    require(relation in record["relations"] and relation["type"] == "unclassified"
            and relation.get("native_label") == "metrological_standard"
            and relation.get("subject_id") == entry["id"] and not relation.get("scope_refs")
            and relation["value"] == item["value"]
            and relation["value"]["native_term"] in {"gur lugal", "gur lugal-ta"}
            and relation["value"]["code"] in {"unclassified", "gur_lugal"}
            and relation["evidence"] == item["evidence"]
            and any(relation["value"]["native_term"] in literals[ref]
                    for ref in relation["evidence"]),
            f"{key}: changed standard or evidence")
    require(hold in record["qualifications"] and hold["support"] in {"unresolved", "ambiguous"}
            and hold.get("null_reason") and old in hold["targets"],
            f"{amount}: missing independent quantity hold")
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["record_id"] != key:
                continue
            require(q is claim and target["field"] == "/type",
                    f"{key}: existing standard assessment")
    require(not any(rel is not relation and rel.get("native_label") == "metrological_standard"
                    and ({entry["id"], amount, measured["subject_ref"]} &
                         {rel.get("subject_id"), *rel.get("scope_refs", [])})
                    for rel in record["relations"]),
            f"{key}: competing standard")
    return old, new


def repair(record, plan, original):
    index = local_index(record)
    literals, _ = _witness(record["document"], original)
    require(len(plan) == 1, "one reviewed assessment per source")
    step, = plan
    claim = index[step["claim"]]
    reason = index[claim["reasoning_ref"]]
    require(claim in record["qualifications"] and claim["support"] == "well_supported"
            and not claim.get("alternatives") and not claim.get("reading_marks")
            and not claim.get("null_reason") and not reason.get("premise_refs")
            and reason["text"] == step["reason"] and step["basis"].strip(),
            "changed standard assessment")
    items = step["items"]
    require(items and len({x["measure"] for x in items}) == len(items)
            and len({x["relation"] for x in items}) == len(items),
            "missing or repeated standard mapping")
    replacements = [_check(record, index, literals, claim, item) for item in items]
    targets = claim["targets"]
    for old, new in replacements:
        targets[targets.index(old)] = new
    return [dict(id=claim["id"], targets=[dict(before=old, after=new)
                                         for old, new in replacements],
                 basis=step["basis"])]
