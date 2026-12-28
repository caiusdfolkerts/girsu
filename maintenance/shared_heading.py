"""Preserve P123110's two explicitly assessed headings only over their own runs."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("shared_heading", key="item")


def repair(record, plan, original):
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    claim, note = index["q10"], index["reason10"]
    keys = [f"item{n}" for n in range(1, 7)]
    governed = ["item2", "item3", "item4", "item6"]
    require(record["document"]["source_id"] == "P123110"
            and claim["reasoning_ref"] == note["id"] and claim["support"] == "well_supported"
            and "alternatives" not in claim and claim["targets"] == [
                dict(record_id=k, field="/type_id") for k in governed]
            and note["text"] == plan[0]["basis"] and [step["item"] for step in plan] == keys
            and all(step["basis"] == note["text"] for step in plan), "changed local heading scope")
    basis_lines = {sp["line"] for ev in note["evidence_refs"] for sp in index[ev]["spans"]}
    for step in plan:
        key, n, ref = step["item"], step["line"], step["ref"]
        item = index[key]
        entry = index[step["entry"]]
        measure = index[step["measure"]]
        first = keys.index(key) < 4
        label = "nig2-ar3-ra saga" if first else "kasz du"
        heading = 7 if first else 11
        require(n == keys.index(key) + 7 and n in basis_lines and heading in basis_lines
                and item["type_id"] == ("flour" if first else "beer")
                and "attributes" not in item and item["designation"] == [ref]
                and item["native_term_id"] == native_term_id([ref], text) and text[ref] == label
                and index[ref]["spans"] == [dict(line=heading, token_start=1, token_end=3)]
                and step["words"] == line_tokens(lines[n - 1])
                and entry in record["entries"] and entry["items"] == [item]
                and entry["measurements"] == [measure] and measure["subject_ref"] == key
                and measure["function"] == "amount" and measure["adopted"] == step["quantity"]
                and {sp["line"] for term in measure["expression"]["terms"]
                     for ev in term["evidence"] for sp in index[ev]["spans"]} == {n}
                and not any(q is not claim and any(x["record_id"] == key for x in q["targets"])
                            for q in record["qualifications"]), f"{key}: changed heading or posting")
    editor = RecordBuilder._for_edit(record, original, namespace="foodheading")
    edits = []
    for step in plan:
        key = step["item"]
        span = index[step["ref"]]["spans"][0]
        ev = editor.anchor(span["line"], 2, 3)
        attr = dict(value=editor.native_unit([ev]), evidence=[ev])
        index[key]["attributes"] = dict(quality=attr)
        change = dict(id=key, quality=attr["value"], evidence=ev, added=ev not in index)
        index[ev] = local_index(record)[ev]
        if key in governed:
            claim["targets"].append(dict(record_id=key, field="/attributes/quality/value"))
            change["assessment"] = claim["id"]
        edits.append(change)
    return edits
