"""Preserve local, explicitly adopted shared food classes on their separate items."""
from . import food_qualities
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id

# Only these locally identified claims support a shared descriptor. Each
# elided posting keeps its original designation, quantity and time scope.
_REVIEWED = {
    "P109913": (("item21", "item22", "q22", 28),),
    "P114474": (("item16", "item20", "q1", 33),),
    "P129613": tuple(("item1", f"item{i}", f"q{i + 2}", n)
                     for i, n in enumerate((7, 8, 9, 11), 2)),
    "P133422": tuple(("item1", f"item{i}", "q2", i + 5) for i in range(2, 6)),
    "P318544": (("item9", "item10", "q27", 22),),
}
_LITERAL = {
    "P109913": ("item21", "item27"),
    "P114474": ("item6", "item10", "item13", "item16"),
    "P129613": ("item1",),
    "P133422": ("item1",),
    "P318544": ("item9", "item16"),
}


def decisions():
    return decisions_for("shared_food", key="item", group="literal")


def _where(index, refs):
    return {sp["line"] for k in refs for sp in index[k]["spans"]}


def _shared(record, index, literals, lines, step, sources):
    key, source, claim = step["item"], step["source"], step["claim"]
    item = index[key]
    host = index[step["entry"]]
    measure = index[step["measure"]]
    origin = sources[source]
    label = origin["label"]
    n, j = origin["at"]
    end = j + len(label.split())
    expected = "dida du" if key == "item22" and label == "dug dida du" else label
    refs = item["designation"]
    require(len(refs) == 1 and literals[refs[0]] == expected
            and item["native_term_id"] == native_term_id(refs, literals)
            and item["type_id"] == origin["type"] and "attributes" not in item
            and index[refs[0]]["spans"] == [dict(line=n, token_start=end - len(expected.split()),
                                                token_end=end)], f"{key}: changed shared designation")
    require(host in record["entries"] and item in host["items"] and measure["subject_ref"] == key
            and [m for m in host["measurements"] if m["subject_ref"] == key] == [measure]
            and measure["adopted"] == step["quantity"]
            and line_tokens(lines[step["line"] - 1]) == step["words"]
            and {n for term in measure["expression"]["terms"]
                 for n in _where(index, term["evidence"])} == {step["line"]},
            f"{key}: changed posting or amount")
    if expected == "dida du":
        require(host["id"] == origin["entry"] and measure["function"] == "rate"
                and measure["adopted"]["population_ref"] == source
                and measure["adopted"]["numerator"]["components"] == {"ban2": "2"}
                and measure["adopted"]["denominator"]["components"] == {"count": "1"},
                f"{key}: changed vessel or rate subject")
    else:
        require(host["id"] != origin["entry"] and measure["function"] == "amount"
                and measure["adopted"]["dimension"] == "capacity" and refs == [origin["ref"]],
                f"{key}: changed inherited provision")
    q = index[claim]
    reason = index[q["reasoning_ref"]]
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and "alternatives" not in q and dict(record_id=key, field="/type_id") in q["targets"]
            and reason["text"] == step["basis"] and {n, step["line"]} <= _where(index, reason["evidence_refs"])
            and all(a is q for a in record["qualifications"] if any(t["record_id"] == key
                    for t in a["targets"])), f"{key}: altered or competing scope")
    return item, q


def _held_flour(record, index, literals, lines):
    """The break in P318544 is inside the quantity, before the intact grade."""
    item, measure, q = index["item3"], index["measure3"], index["q5"]
    require(line_tokens(lines[8]) == "4(u) 6(asz) [...] 4(ban2) 5(disz) sila3 nig2-ar3-ra du gur".split()
            and item in index["entry3"]["items"] and item["type_id"] == "flour"
            and item["designation"] == ["ev25"] and "attributes" not in item
            and literals["ev25"] == "nig2-ar3-ra du"
            and item["native_term_id"] == native_term_id(["ev25"], literals)
            and index["ev25"]["spans"] == [dict(line=9, token_start=6, token_end=8)]
            and measure in index["entry3"]["measurements"] and measure["subject_ref"] == "item3"
            and measure["function"] == "amount" and measure["adopted"] is None
            and q["support"] == "unresolved" and "alternatives" not in q
            and q["targets"] == [dict(record_id="term8", field="/number"),
                                  dict(record_id="term8", field="/unit"),
                                  dict(record_id="measure3", field="/adopted")]
            and index["term8"]["number"] is None and index["term8"]["unit"] is None
            and literals["ev22"] == "[...]" and index["term8"]["evidence"] == ["ev22"]
            and not any(t["record_id"] == "item3" for a in record["qualifications"] for t in a["targets"]),
            "P318544: changed break or material")
    return item


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    literal, shared = plan["literal"], plan["shared"]
    require(tuple(s["item"] for s in literal) == _LITERAL.get(sid)
            and tuple((s["source"], s["item"], s["claim"], s["line"]) for s in shared) == _REVIEWED.get(sid),
            "changed or incomplete food scope")
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    origins = {s["item"]: s for s in literal}
    checked = [_shared(record, index, text, lines, s, origins) for s in shared]
    held = _held_flour(record, index, text, lines) if sid == "P318544" else None
    edits = food_qualities.repair(record, literal, original)
    for (item, q), step in zip(checked, shared, strict=True):
        key = item["id"]
        grade = index[step["source"]]["attributes"]["quality"]
        item["attributes"] = dict(quality=dict(value=grade["value"], evidence=list(grade["evidence"])))
        q["targets"].append(dict(record_id=key, field="/attributes/quality/value"))
        edits.append(dict(id=key, quality=grade["value"], evidence=grade["evidence"][0],
                          added=False, assessment=q["id"]))
    if held is not None:
        editor = RecordBuilder._for_edit(record, original, namespace="foodgrade")
        ev = editor.anchor(9, 7, 8)
        held["attributes"] = dict(quality=dict(value=editor.native_unit([ev]), evidence=[ev]))
        qid = editor.qualify([dict(record_id=held["id"], field="/attributes/quality/value")],
                              "well_supported", ["meaning", "evidence_dependence"],
                              "The missing component lies between the high and low ranks. The intact du "
                              "qualifies the written nig2-ar3-ra product independently of that gap.",
                              ["ev25", ev, "ev26"])
        edits.append(dict(id=held["id"], quality="atf:du", evidence=ev, added=ev not in index,
                          assessment=qid, reason=record["qualifications"][-1]["reasoning_ref"]))
    return edits
