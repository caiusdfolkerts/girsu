"""Supply the previous posting for three separately assessed native counterparts."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("assessed_counterparts", key="relation")


_PAIRS = {
    "P132663": ("rel1", "e2", "e1", "q3", ["measure4", "measure5"], 7, "ev3", "ev19",
                "1(gesz2) ninda gur", "igi 1(u)-gal2-bi 6(asz) gur", "igi 1(u)-gal2-bi",
                "L8 gives a tenth share after the sixty gur of ninda at L7. "
                "The connection to the group concerns only its bread amount, measure4. "
                "The earlier sixty gur of beer have a separate vessel clause. "
                "Keep the six gur within the bread figure and the palace predicate unresolved."),
    "P135218": ("rel6", "entry6", "entry5", "q5", ["measure6", "measure7", "measure8"],
                12, "ev24", "ev27", "2(asz) sze ur5-ra", "masz2 mu 1(disz)-a-bi 2(barig)",
                "masz2 mu 1(disz)-a-bi",
                "L12 begins another barley loan after the earlier dated occasions. "
                "The following masz2 mu 1(disz)-a-bi at L13 gives its interest for one year. "
                "The loan at L12 is the principal for this reference. "
                "Keep the separate silver clause at L14 outside it. No percentage or payment is inferred."),
    "P316292": ("rel1", "entry2", "entry1", "q3", ["measure2", "measure3"], 5, "ev12", "ev19",
                "2(u) 8(disz) kaskal muszen 6(disz) gin2-ta",
                "sze-bi 2(disz) 2/3(disz) sila3 8(disz) gin2", "sze-bi",
                "The six gin2-ta beside the twenty-eight birds at L5 supplies the rate for the "
                "sze-bi assessment at L6. Keep the written barley counterpart with that posting. "
                "Agreement under a particular gin2 to sila3 conversion remains conditional. "
                "The later taking of birds gives no separate receipt of grain."),
}


def _plan(record, original):
    text, _ = _witness(record["document"], original)
    ix = local_index(record)
    sid = record["document"]["source_id"]
    require(sid in _PAIRS, "different source")
    rel, host, base, qid, amounts, n, a, b, first, second, phrase, reason = _PAIRS[sid]
    z, e, prior, q = (ix[k] for k in (rel, host, base, qid))
    evidence = [a, b]
    require(z in record["relations"] and z["type"] == "unclassified" and z["subject_id"] == host
            and "scope_refs" not in z and z["native_label"] == phrase == z["value"]["native_term"]
            and z["value"]["code"] == "unclassified" and [text[k] for k in z["evidence"]] == [phrase]
            and e in record["entries"] and prior in record["entries"] and prior["part_id"] == e["part_id"]
            and [text[k] for k in evidence] == [first, second]
            and [s["line"] for k in evidence + z["evidence"] for s in ix[k]["spans"]] == [n, n + 1, n + 1],
            "changed native counterpart")
    require(q in record["qualifications"] and q["support"] == "well_supported" and "alternatives" not in q
            and all(k in ix[q["reasoning_ref"]]["evidence_refs"] for k in evidence)
            and all(dict(record_id=k, field="/adopted") in q["targets"] and ix[k]["adopted"]
                    and ix[k] in (prior if i == 0 else e)["measurements"] for i, k in enumerate(amounts))
            and not any(t["record_id"] in set(amounts + [rel]) for other in record["qualifications"]
                        if other["support"] != "well_supported" for t in other["targets"]),
            "changed or disputed assessment")
    return dict(relation=rel, base=base, amounts=amounts, claim=qid, evidence=evidence, reason=reason,
                pin=digest(encode(record)))


def repair(record, plan, original):
    require(plan == [_plan(record, original)], "changed counterpart plan")
    step, = plan
    editor = RecordBuilder._for_edit(record, original, namespace="counterpart_scope")
    z = local_index(record)[step["relation"]]
    z["scope_refs"] = [step["base"]]
    target = dict(record_id=z["id"], field="/scope_refs")
    claim = editor.qualify([target], "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           step["reason"], step["evidence"], premise_refs=step["amounts"])
    return [dict(id=z["id"], scope=step["base"], assessment=claim)]
