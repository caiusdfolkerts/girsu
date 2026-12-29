"""Restrict aggregation across the three assessed personnel positions in TÉL 239."""

from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("personnel_positions", key="claim")


_PANELS = (
    ("e9", "rel14", 9, "du-dam", ("57", "36", "30")),
    ("e10", "rel12", 13, "libir-am3", ("68", "26", "69/2")),
    ("e11", "rel13", 25, "du-dam", ("57", "26", "43/2")),
)
_GROUNDS = (
    "At L9–11 and L25–27 du-dam follows the same sequence of erin2, gudu4 and ug3-IL2 "
    "as libir-am3 at L13–15. Compare the old and prospective figures within each class. "
    "Adding the three positions would count them as independent contributions without "
    "evidence for that use. The reconciliation applies only to the final erin2 figure. "
    "The earlier 57 and the two 26s do not establish duplicate postings. Keep both "
    "half units and the difference in the ug3-IL2 figures without supplying any loss."
)


def _plan(record, original):
    doc = record["document"]
    require(doc["source_id"] == "P133753", "different personnel account")
    text, _ = _witness(doc, original)
    x = local_index(record)
    q = x["q15"]
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and q["impact"] == ["evidence_dependence"] and "alternatives" not in q
            and "The three class panels are account positions, not additive subtotals."
            in x[q["reasoning_ref"]]["text"]
            and x["rel11"]["type"] == "repeated_representation"
            and x["rel11"]["members"] == ["measure22", "measure16"],
            "different account assessment or reconciliation")
    refs, amounts = [], []
    for key, rel, line, caption, values in _PANELS:
        e, z = x[key], x[rel]
        anchors = e["evidence"][:3]
        require(e in record["entries"] and e["kind"] == "detail" and e["part_id"] == "p1"
                and z in record["relations"] and z["subject_id"] == key and z["scope_refs"]
                and z["evidence"] == e["evidence"]
                and dict(record_id=rel, field="/scope_refs") in q["targets"]
                and [sp["line"] for k in anchors for sp in x[k]["spans"]]
                == [line, line + 1, line + 2] and text[anchors[2]] == caption,
                f"{key}: changed panel scope or caption")
        if caption == "du-dam":
            a = e["action"]
            require(a["state"] == "intended" and a["native_label"] == caption
                    and a["evidence"] == [anchors[2]], f"{key}: changed prospective status")
        else:
            require(not e.get("action") and x["rel1"]["subject_id"] == key
                    and x["rel1"]["native_label"] == caption, "different old position")
        refs.extend(anchors)
        for m, item, noun, count in zip(e["measurements"], e["items"],
                                        ("erin2", "gudu4", "ug3-IL2"), values, strict=True):
            require(m["function"] == "amount" and m["subject_ref"] == item["id"]
                    and item["native_term_id"] == "atf:" + noun
                    and m["expression"]["rule"] == "entity_count" and "derivation" not in m
                    and m["adopted"] == dict(components={"count": count}, dimension="count",
                                             standard_ref=None)
                    and expression_components(m["expression"]) == {"count": count},
                    f"{key}: changed class or written amount")
            amounts.append(m["id"])
    require(amounts == [f"measure{i}" for i in range(10, 19)] and not any(
        t["record_id"] in amounts and ("permitted_use" in prior["impact"]
                                       or prior["support"] != "well_supported")
        for prior in record["qualifications"] for t in prior["targets"]),
        "changed or already restricted positions")
    return dict(claim=q["id"], amounts=amounts, evidence=refs, reason=_GROUNDS,
                pin=digest(encode(record)))


def repair(record, plan, original):
    require(plan == [_plan(record, original)], "different personnel positions or prior")
    step, = plan
    editor = RecordBuilder._for_edit(record, original, namespace="positions")
    targets = [dict(record_id=k, field="/adopted/components") for k in step["amounts"]]
    claim = editor.qualify(targets, "well_supported", ["permitted_use"], step["reason"],
                           step["evidence"], premise_refs=[step["claim"]])
    return [dict(id=claim, premise=step["claim"], measurements=step["amounts"])]
