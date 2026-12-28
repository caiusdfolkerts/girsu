"""Withhold an unsupported crop carry while retaining the written grain account.

The prior category survives as one non-exhaustive candidate at each posting.
Neither the grouping of quantities nor any numerical reading is changed.
"""
from copy import deepcopy

from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("grain_scope", key="item")


def binding(record, rows):
    """Pin the assessed panel, its references and the exact six decisions."""
    ix = local_index(record)
    claims = [ix[f"q{i}"] for i in [*range(1, 9), 10, 13, 15]]
    reasons = [ix[q["reasoning_ref"]] for q in claims]
    anchors = {ev for step in rows for ev in step["evidence"]}
    anchors.update(ev for reason in reasons for ev in reason["evidence_refs"])
    readings = [ix[f"entry{i}"] for i in range(1, 10)]
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], claims, reasons, readings,
                          [ix[k] for k in ("rel2", "rel6", "rel7", "rel8")],
                          [ix[k] for k in sorted(anchors)], rows]))


def _check_account(ix, raw, lines):
    require(line_tokens(lines[4]) == ["[...]", "sze", "gur"]
            and line_tokens(lines[7]) == ["4(asz)", "2(barig)", "ziz2", "gur"]
            and line_tokens(lines[11]) == ["sza3-bi-ta"]
            and line_tokens(lines[22])[0] == "szunigin"
            and line_tokens(lines[23])[0] == "zi-ga"
            and raw["ev3"] == "sze" and raw["ev9"] == "ziz2"
            and ix["item1"]["native_term_id"] == "atf:sze"
            and ix["item1"]["type_id"] == ix["item2"]["type_id"] == "barley"
            and ix["measure1"]["adopted"] is None
            and ix["item3"]["native_term_id"] == "atf:ziz2"
            and ix["item3"]["type_id"] == "unclassified"
            and ix["measure3"]["adopted"]["components"] == {"gur": "4", "barig": "2"}
            and all(ix[k]["support"] == "well_supported" for k in ("q2", "q10", "q13", "q15")),
            "changed crop evidence")
    require(ix["rel8"]["subject_id"] == ix["rel6"]["subject_id"] == "entry5"
            and ix["rel8"]["scope_refs"] == ["entry1", "entry2", "entry3", "entry4"]
            and ix["rel6"]["scope_refs"] == ["entry6", "entry7", "entry8"]
            and ix["rel6"]["native_label"] == "sza3-bi-ta"
            and ix["rel7"]["subject_id"] == "entry9"
            and "membership" not in ix["entry5"] and ix["entry9"]["membership"] == dict(
                id="membership1", state="complete", target_measurement_ref="measure9",
                member_measurement_ids=["measure6", "measure7", "measure8"])
            and ix["measure5"]["adopted"] == ix["measure9"]["adopted"]
            and ix["measure5"]["adopted"]["components"] == {"gur": "318", "barig": "2"}
            and "no sum of emmer as barley" in ix[ix["q13"]["reasoning_ref"]]["text"],
            "changed incoming scope or outgoing allocation")


def repair(record, plan, original):
    doc = record["document"]
    raw, lines = _witness(doc, original)
    ix = local_index(record)
    require(doc["source_id"] == "P114581" and len(plan) == 6
            and [(r["item"], r["claim"], r["line"]) for r in plan] == [
                (f"item{i}", f"q{i - 1}", n) for i, n in enumerate((10, 11, 13, 17, 20, 23), 4)],
            "expected complete reviewed crop sequence")
    rows = [{k: v for k, v in step.items() if k != "pin"} for step in plan]
    require(set(step["pin"] for step in plan) == {binding(record, rows)}, "changed panel or decision")
    _check_account(ix, raw, lines)
    changes = []
    for i, step in enumerate(plan, 4):
        item, q, m = ix[step["item"]], ix[step["claim"]], ix[f"measure{i}"]
        y = ix[q["reasoning_ref"]]
        target = dict(record_id=item["id"], field="/type_id")
        key = "crop_barley_" + item["id"]
        n = step["line"]
        require(item == dict(id=f"item{i}", type_id="barley", designation=None, native_term_id=None)
                and ix[f"entry{i}"]["items"] == [item] and ix[f"entry{i}"]["measurements"] == [m]
                and m["subject_ref"] == item["id"] and m["function"] == "amount" and "derivation" not in m
                and m["adopted"]["dimension"] == "capacity"
                and expression_components(m["expression"]) == m["adopted"]["components"]
                and not ({"sze", "ziz2"} & set(line_tokens(lines[n - 1])))
                and len(m["evidence"]) == 1 and raw[m["evidence"][0]] == " ".join(line_tokens(lines[n - 1])),
                f"{key}: changed grain posting")
        require(q["support"] == "well_supported" and q["targets"] == [target]
                and "alternatives" not in q and "null_reason" not in q and key not in ix
                and [prior for prior in record["qualifications"]
                     if target in prior["targets"] or prior["reasoning_ref"] == y["id"]] == [q]
                and y["evidence_refs"] == m["evidence"] + ["ev3"] and not y["premise_refs"]
                and {*y["evidence_refs"], "ev2", "ev8"} <= set(step["evidence"])
                and step["reason"].strip() and all(k in ix for k in step["premises"]),
                f"{key}: changed crop assessment")
        changes.append(dict(id=item["id"], claim=q["id"], before=item["type_id"],
                            prior_claim=deepcopy(q), prior_reason=deepcopy(y), candidate=key))
    for edit, step in zip(changes, plan, strict=True):
        q = ix[edit["claim"]]
        ix[edit["id"]]["type_id"] = None
        candidate = dict(target=q["targets"][0].copy(), value=edit["before"])
        choice = dict(id=edit["candidate"], assignments=[candidate])
        q.update(support="ambiguous", null_reason="unresolved",
                 impact=["meaning", "evidence_dependence", "permitted_use"],
                 alternatives=dict(exhaustive=False, options=[choice]))
        ix[q["reasoning_ref"]].update(text=step["reason"], evidence_refs=step["evidence"].copy(),
                                      premise_refs=step["premises"].copy())
    return changes
