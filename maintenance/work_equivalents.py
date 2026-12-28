"""Recognize reviewed labour equivalents while preserving their written axes."""

from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("work_equivalents", key=0, group="rows")


def _lines(m, index):
    return {s["line"] for term in m["expression"]["terms"]
            for ref in term["evidence"] for s in index[ref]["spans"]}


def repair(record, plan, original):
    """The amendment dispatcher binds the exact prior. A day alone proves no equivalence."""
    editor = RecordBuilder._for_edit(record, original, namespace="labour")
    index = local_index(record)
    hosts = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    rows, basis = plan["rows"], plan["basis"]
    keys = {row[0] for row in rows}
    require(rows and len(keys) == len(rows) and basis and plan["text"].strip()
            and all(index[q]["support"] == "well_supported" and "alternatives" not in index[q]
                    for q in basis), "missing labour assessment")
    require(not any(t["record_id"] in keys and (t["field"] == "/function"
                    or q["support"] != "well_supported" or "alternatives" in q)
                    for q in record["qualifications"] for t in q["targets"]),
            "qualified worker reading")
    refs = [ref for q in basis for ref in index[index[q]["reasoning_ref"]]["evidence_refs"]]
    refs.extend(plan["context"])
    cue, phrase = plan["cue"]
    require(phrase.strip() and 1 <= cue <= len(editor.lines)
            and any(s["line"] == cue and (" " + phrase + " ") in
                    (" " + " ".join(line_tokens(editor.lines[cue - 1])[s["token_start"]:s["token_end"]]) + " ")
                    for ref in refs for s in index[ref]["spans"]), "changed labour context")
    require(not any(keys.intersection((e.get("membership") or {}).get("member_measurement_ids", ()))
                    or (e.get("membership") or {}).get("target_measurement_ref") in keys
                    or any(keys.intersection((m.get("derivation") or {}).get("input_measurement_ids", ()))
                           for m in e.get("measurements") or ()) for e in record["entries"]),
            "worker count in arithmetic")
    targets = []
    for key, subject, line, number, day in rows:
        m, item = index[key], index[subject]
        value = m["adopted"]
        require(m["function"] == "amount" and m["subject_ref"] == subject
                and item["type_id"] == "personnel" and not m.get("derivation")
                and m["expression"] and m["expression"]["rule"] == "entity_count"
                and value == dict(dimension="count", components={"count": number}, standard_ref=None)
                and expression_components(m["expression"]) == value["components"]
                and _lines(m, index) == {line}
                and item["native_term_id"] in {"atf:gurusz", "atf:geme2"}
                and item["native_term_id"][4:] in line_tokens(editor.lines[line - 1]),
                f"{key}: changed personnel count")
        refs.extend(m["evidence"] + item["designation"])
        if day:
            d = index[day]
            require(hosts[day] is hosts[key] and d["function"] == "duration"
                    and d["adopted"] == dict(dimension="time", components={"u4": "1"}, standard_ref=None)
                    and d["expression"] and _lines(d, index) == {line},
                    f"{key}: changed one-day basis")
            refs.extend(d["evidence"])
        else:
            require(record["document"]["source_id"] == "P129979" and rows[0][4]
                    and line > rows[0][2], "unreviewed extension beyond explicit day")
        targets.append(dict(record_id=key, field="/function"))
    assessment = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                                plan["text"], list(dict.fromkeys(refs)), premise_refs=basis)
    for key in keys:
        index[key]["function"] = "relative_work"
    return [dict(id=row[0], prior="amount", assessment=assessment) for row in rows]
