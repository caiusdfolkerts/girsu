"""Preserve an independently supported standard when the quantity stays held.

Each decision names its source assessment, the exact designation, comparable
adopted readings and the entries in scope. No standards are inferred by voting.
"""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index, native_term_id


def decisions():
    return decisions_for("held_standards", key="heading")


def _pin(record, step):
    ix = local_index(record)
    doc = record["document"]
    keys = set(step["evidence"] + step["peers"])
    keys.update(basis[0] for basis in step["assessments"])
    for entry, key, hold, *_ in step["rows"]:
        keys.update([entry, key, hold])
        if ix[key]["subject_ref"]:
            keys.add(ix[key]["subject_ref"])
    keys.update(ix[k]["reasoning_ref"] for k in list(keys) if "reasoning_ref" in ix[k])
    return digest(encode([doc["source_id"], doc["source_version"],
                          {k: v for k, v in step.items() if k != "pin"},
                          [ix[k] for k in sorted(keys)]]))


def _context(record, ix, literals, step):
    ref = step["heading"]
    label, code = step["term"], step["code"]
    require(ref in step["evidence"] and step["reason"].strip() and step["peers"]
            and step["assessments"] and step["rows"], "missing standard assessment")
    require(all(literals[k].strip() for k in step["evidence"]), "missing context")
    if code == "gur_lugal":
        royal = "lugal#" if step["mark"] == "damaged" else "lugal"
        require(label == "gur lugal" and literals[ref].split()[-2:] == ["gur", royal],
                "changed royal designation")
    else:
        require(code == "unclassified" and literals[ref] == label
                and label in {"gur lugal", "lugal", "gur lugal-ta", "[na4]-mah-ta"},
                "changed native designation")
    mark = ("restored" if "[" in literals[ref] else "damaged" if "#" in literals[ref] else None)
    require(step["mark"] == mark, "changed condition of standard")
    for key, phrase in step["assessments"]:
        q = ix[key]
        require(q in record["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q and phrase.strip()
                and phrase in ix[q["reasoning_ref"]]["text"], "changed scope assessment")
    for key in step["peers"]:
        m = ix[key]
        value = m["adopted"] or {}
        v = value.get("numerator", value)
        require(v.get("dimension") == ("mass" if label == "[na4]-mah-ta" else "capacity"),
                "missing comparable quantity")
        if code == "gur_lugal":
            require(v["standard_ref"] == code and ref in m["evidence"]
                    and "native_standard" not in v, "changed registered standard")
        else:
            require(v["standard_ref"] is None and v.get("native_standard") ==
                    dict(evidence=[ref], native_term_id=native_term_id([ref], literals)),
                    "changed native standard")


def _erased_pair(ix, step, row):
    # The addition repeats the two axes of the principal. Its surviving gur
    # is the only capacity unit. The other erased operand is silver.
    require(row == ["e2", "measure3", "q2", 8, "amount"] and step["code"] == "gur_lugal"
            and ix["e2"]["evidence"] == ["ev13", "ev14", "ev15"]
            and ix["rel2"]["subject_id"] == "e2" and ix["rel2"]["native_label"].endswith("dah-u3")
            and ix["q3"]["support"] == "unresolved" and ix["q3"].get("null_reason") == "unreadable"
            and dict(record_id="measure4", field="/adopted") in ix["q3"]["targets"],
            "changed erased addition")
    for entry in ("e1", "e2", "e5", "e6", "e7", "e8"):
        grain, silver = ix[entry]["measurements"]
        require(ix[grain["subject_ref"]]["type_id"] == "barley"
                and ix[silver["subject_ref"]]["type_id"] == "silver", "changed material order")
        if entry == "e2":
            require(grain["evidence"] == ["ev13"] and silver["evidence"] == ["ev14"]
                    and silver["id"] == "measure4" and silver["adopted"] is None
                    and [[(t["unit"], t["number"]) for t in m["expression"]["terms"]]
                         for m in (grain, silver)] == [[("gur", None)], [("gin2", None)]],
                    "changed erased operands")
        else:
            require(grain["id"] in step["peers"] and "gur" in grain["adopted"]["components"]
                    and silver["adopted"]["dimension"] == "mass"
                    and silver["adopted"]["standard_ref"] is None, "changed grain and silver pair")


def _scope(record, ix, step, row):
    eid, mid, qid, line, function = row
    e, m, q = ix[eid], ix[mid], ix[qid]
    require(e in record["entries"] and m in e["measurements"] and m["adopted"] is None
            and m["function"] == function in {"amount", "rate"} and m["expression"]
            and not m.get("derivation") and set(m["evidence"]) <= set(step["evidence"]),
            f"{mid}: changed held measurement")
    require(q in record["qualifications"] and q["support"] == "unresolved"
            and q.get("null_reason") and "alternatives" not in q
            and dict(record_id=mid, field="/adopted") in q["targets"],
            f"{mid}: missing independent hold")
    terms = m["expression"]["terms"]
    units = {"ma-na", "gin2"} if step["term"] == "[na4]-mah-ta" else {"gur", "barig", "ban2", "sila3"}
    require(any(t.get("unit") in units for t in terms)
            and {span["line"] for t in terms for k in t["evidence"] for span in ix[k]["spans"]} == {line},
            f"{mid}: changed operands")
    siblings = [v for v in e["measurements"] if v is not m]
    if record["document"]["source_id"] == "P206522":
        _erased_pair(ix, step, row)
    elif siblings:
        require(function == "rate" and len(siblings) == 1, f"{mid}: unclear owner")
        other, = siblings
        value = other["adopted"]
        # The nine before the field name is unranked. Only the following
        # distributive phrase is interpreted as a capacity.
        if record["document"]["source_id"] == "P108581":
            require(line == 25 and mid == "measure34" and other["id"] == "measure33"
                    and value is None and other["expression"]["rule"] == "unresolved"
                    and [(t["number"], t["unit"]) for t in other["expression"]["terms"]] == [("9", None)]
                    and ix[other["subject_ref"]]["native_term_id"] == "atf:%7Bgesz%7Dgaba-tab"
                    and ix[m["subject_ref"]]["type_id"] == "barley", "changed field basis")
        else:
            require(value and value["dimension"] == "count" and value["standard_ref"] is None
                    and "native_standard" not in value and ix[other["subject_ref"]]["type_id"] == "personnel"
                    and ix[m["subject_ref"]]["type_id"] == "flour", "competing rate scope")
    for claim in record["qualifications"]:
        for target in claim["targets"]:
            if target["record_id"] == mid:
                require("alternatives" not in claim and (claim is q or claim["support"] == "well_supported"),
                        f"{mid}: competing reading")
            if target == dict(record_id=eid, field="/measurements"):
                require("alternatives" not in claim and claim["support"] == "well_supported",
                        f"{mid}: disputed entry measurements")
    for rel in record["relations"]:
        if eid in [rel.get("subject_id"), rel.get("object_id"), *rel.get("scope_refs", [])]:
            label = str(rel.get("native_label")) + " " + str(rel.get("value"))
            require(all(k not in label for k in ["metrological_standard", "gur_lugal", step["term"]]),
                    f"{mid}: existing standard")
    key = "rel_standard_" + mid
    require(key not in ix, f"{mid}: relation ID in use")
    return dict(id=key, type="unclassified", subject_id=eid, native_label="metrological_standard",
                evidence=[step["heading"]], value=dict(code=step["code"], native_term=step["term"]))


def repair(record, plan, original):
    require(len(plan) == 1, "one reviewed standard per account")
    step, = plan
    ix = local_index(record)
    literals, _ = _witness(record["document"], original)
    require(_pin(record, step) == step["pin"] and "q_held_standard" not in ix
            and "reason_held_standard" not in ix, "changed standard evidence or scope")
    _context(record, ix, literals, step)
    require(len({row[0] for row in step["rows"]}) == len(step["rows"]), "duplicate entry")
    relations = [_scope(record, ix, step, row) for row in step["rows"]]
    reason = dict(id="reason_held_standard", text=step["reason"], evidence_refs=list(step["evidence"]),
                  premise_refs=[k for k, phrase in step["assessments"]] + [row[1] for row in step["rows"]])
    claim = dict(id="q_held_standard", support="well_supported", reasoning_ref=reason["id"],
                 impact=["meaning", "evidence_dependence", "permitted_use"],
                 targets=[dict(record_id=r["id"], field=f)
                          for r in relations for f in ("/subject_id", "/value")])
    if step["mark"]:
        claim["reading_marks"] = [dict(evidence_ref=step["heading"], condition=step["mark"])]
    if step.get("supplied"):
        refs = step["supplied"]
        require(not step["mark"] and len(refs) == len(relations)
                and all(ix[row[1]]["evidence"] == [ref] and literals[ref].startswith("[")
                        and literals[ref].endswith(" gur]") for row, ref in zip(step["rows"], refs)),
                "changed restored gur readings")
        claim["reading_marks"] = [dict(evidence_ref=k, condition="restored") for k in refs]
    record["relations"].extend(relations)
    record["reasoning"].append(reason)
    record["qualifications"].append(claim)
    return [dict(id=r["id"], entry=r["subject_id"], measurement=row[1], assessment=claim["id"])
            for r, row in zip(relations, step["rows"], strict=True)]
