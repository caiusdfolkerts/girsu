"""Separate an inferred grain class from the noun written on a different amount.

Each decision names the rate item and measure, the amount whose word was
borrowed, the supporting amount in the schedule, the denominator population,
the local evidence, any existing type assessment and the grounds for the edit.
A shared item, standalone heading or uncertain assignment is outside this pass.
"""

from collections import Counter
import re

from .local_designations import _tokens
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("rate_material", key=0)


def _operands(index, measure):
    return {p for term in (measure.get("expression") or {}).get("terms", [])
            for p in _tokens(index, term["evidence"])}


def _counterpart(index, mid, material, word):
    measure = index[mid]
    item = index[measure["subject_ref"]]
    position = set(_tokens(index, item["designation"]))
    lines = {n for n, _ in _operands(index, measure)}
    require(measure["function"] == "amount" and item["type_id"] == material
            and item["native_term_id"] == "atf:" + word and len(position) == 1
            and next(iter(position))[0] in lines, f"{mid}: expected a separate written counterpart")
    return position


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    hosts = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    counts = Counter(index[mid]["subject_ref"] for mid in hosts)
    guarded = {t["record_id"] for q in record["qualifications"]
               if q["support"] != "well_supported" or "alternatives" in q for t in q["targets"]}
    for q in record["qualifications"]:
        for option in q.get("alternatives", {}).get("options", []):
            for assignment in option["assignments"]:
                guarded.add(assignment["target"]["record_id"])
                if isinstance(assignment["value"], str):
                    guarded.add(assignment["value"])
    for rel in record["relations"]:
        if rel["type"] == "repeated_representation":
            guarded.update(rel["members"])
    changes = []
    for key, mid, previous, local, population, refs, claim, grounds in plan:
        item, m, entry = index[key], index[mid], hosts[mid]
        material = item["type_id"]
        word = {"barley": "sze-bi", "flour": "zi3-bi"}.get(material)
        value, expr = m.get("adopted") or {}, m.get("expression") or {}
        scope = {key, mid, entry["id"], expr.get("id"), *(t["id"] for t in expr.get("terms", []))}
        require(grounds.strip() and word and item["native_term_id"] == "atf:" + word
                and set(item) == {"id", "designation", "native_term_id", "type_id"}
                and m["function"] == "rate" and m["subject_ref"] == key and counts[key] == 1
                and value.get("population_ref") == population
                and value.get("numerator", {}).get("dimension") == "capacity"
                and not scope & guarded, f"{key}: changed or disputed rate")
        borrowed = _counterpart(index, previous, material, word)
        noun = _counterpart(index, local, material, word)
        units = _operands(index, m)
        locations = {n for n, _ in units}
        require(borrowed == set(_tokens(index, item["designation"])) and len(locations) == 1
                and all(n not in locations for n, _ in borrowed | noun)
                and not any(re.match(r"^(?:sze|zi3)(?:-|$)", re.sub(r"[<>#!?\[\]]", "", token))
                            for token in line_tokens(lines[next(iter(locations)) - 1])),
                f"{key}: check the local rate wording")
        target = dict(record_id=key, field="/type_id")
        if claim:
            q = index[claim]
            require(q["support"] == "well_supported" and "alternatives" not in q
                    and target in q["targets"], f"{key}: changed assessment of inferred material")
        else:
            reason = "rate_material_" + key
            claim = "q_" + reason
            require(reason not in index and claim not in index
                    and units | noun <= set(_tokens(index, refs)), f"{key}: missing local support")
            record["reasoning"].append(dict(id=reason, evidence_refs=refs, premise_refs=[], text=grounds))
            record["qualifications"].append(dict(id=claim, targets=[target], reasoning_ref=reason,
                                                 support="well_supported", impact=["meaning", "evidence_dependence"]))
        changes.append(dict(id=key, prior=item["designation"], assessment=claim, reason=grounds))
        item.update(designation=None, native_term_id=None)
    return changes
