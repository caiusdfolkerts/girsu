"""Withhold a reviewed class while retaining the written designation.

An unclassified code still asserts a known class. An unresolved occupational
fragment can preserve its literal and its bearer with no such assertion.
"""
from . import item_holds
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index, resolve_target


def decisions():
    return decisions_for("open_classes", key="claim")


def binding(record, index, literals, claim):
    note = index[claim["reasoning_ref"]]
    keys = {t["record_id"] for t in claim["targets"]}
    rels = [r for r in record["relations"] if r["id"] in keys]
    holders = [index[r["subject_id"]] for r in rels]
    hosts = [e for e in record["entries"] if any(item["id"] in keys
             for item in e.get("items") or [])]
    refs = set(note["evidence_refs"])
    for obj in [*rels, *holders, *hosts]:
        refs.update(obj["evidence"])
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], claim, note, rels,
                          holders, hosts, [[index[k], literals[k]] for k in sorted(refs)]]))


def repair(record, plan, original):
    step, = plan
    index = local_index(record)
    literals, _ = _witness(record["document"], original)
    claim = index[step["claim"]]
    note = index[claim["reasoning_ref"]]
    targets = claim["targets"]
    keys = {t["record_id"] for t in targets}
    require(claim in record["qualifications"] and note in record["reasoning"]
            and not note["premise_refs"] and not note.get("supporting_evidence_refs")
            and "alternatives" not in claim and step["text"].strip()
            and step["pin"] == binding(record, index, literals, claim)
            and all(q is claim or (q["reasoning_ref"] != note["id"] and
                    all(t["record_id"] not in keys for t in q["targets"]))
                    for q in record["qualifications"]), "changed or shared classification")

    kind = step["kind"]
    if kind == "missing":
        require(claim["support"] == "unresolved" and
                all(t["field"] == "/type_id" and index[t["record_id"]]["designation"] is None
                    for t in targets), "expected an unnamed measured subject")
        hold = dict(claim=claim["id"], cause=step["cause"], text=step["text"],
                    items=[t["record_id"] for t in targets])
        hold["binding"] = item_holds._binding(index, hold)
        return item_holds.repair(record, [hold], original)

    old = note["text"]
    if kind == "title":
        target, = targets
        rel = index[target["record_id"]]
        term = rel["value"]["native_term"]
        require(claim["support"] == "unresolved" and "null_reason" not in claim
                and target["field"] == "/value" and rel in record["relations"]
                and rel["type"] == "title" and rel["value"]["code"] == "unclassified"
                and term == step["term"] == " ".join(literals[r] for r in rel["evidence"])
                and step["cause"] in {"unreadable", "unresolved", "not_written"},
                "changed title or prior reading")
        target["field"] = "/value/code"
        rel["value"]["code"] = None
        claim["null_reason"] = step["cause"]
        note["text"] = step["text"]
        return [dict(id=rel["id"], prior="unclassified", assessment=claim["id"],
                     field="value/code", cause=claim["null_reason"], before=old, after=note["text"])]

    require(claim["support"] == "ambiguous" and not claim.get("reading_marks")
            and claim.get("null_reason") in (None, "unresolved"),
            "expected one conditional reading")
    values = [(t["field"], resolve_target(index, t)) for t in targets]
    if kind == "erased":
        require(values == [("/type_id", "oil"), ("/attributes/quality/value", "atf:gesz")]
                and len(keys) == 1 and index[targets[0]["record_id"]]["native_term_id"] == "atf:gesz"
                and [literals[r] for r in note["evidence_refs"]] ==
                ["gesz", "# 2(disz) gin2 i3 erased before gesz"],
                "changed erased oil reference")
    else:
        require(kind == "portion" and values ==
                [("/type_id", "personnel"), ("/adopted", None),
                 ("/function", "rate"), ("/adopted", None)]
                and "1(u) 2(ban2) ur-{d}lamma" in [literals[r] for r in note["evidence_refs"]],
                "changed personnel and portion hypothesis")
    oid = "possible_class_" + claim["id"]
    require(oid not in index, "occupied option id")
    assignments = []
    for t, (field, value) in zip(targets, values, strict=True):
        if value is None:
            continue
        assignments.append(dict(target=t.copy(), value=value))
        obj = index[t["record_id"]]
        if field == "/attributes/quality/value":
            obj["attributes"]["quality"]["value"] = None
        else:
            obj[field[1:]] = None
    option = dict(id=oid, assignments=assignments)
    claim.update(null_reason="unresolved", alternatives=dict(exhaustive=False, options=[option]))
    note["text"] = step["text"]
    return [dict(id=claim["id"], option=option, before=old, after=note["text"])]
