"""Select the written day or month head of an independently measured period."""

import re
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id, written_coefficient


def decisions():
    return decisions_for("period_words", key="item")


def _selection(step, item, measure, index, literal, lines):
    key, ref = item["id"], step["anchor"]
    require(item["designation"] == [ref] and item["type_id"] == step["type"]
            and item["type_id"] in {"service", "unclassified"} and not item.get("attributes")
            and item["native_term_id"] == native_term_id([ref], literal)
            and literal[ref] == step["literal"] and len(index[ref]["spans"]) == 1,
            f"{key}: changed period designation")
    span, = index[ref]["spans"]
    n, start, end = span["line"], span["token_start"], span["token_end"]
    words = line_tokens(lines[n - 1])[start:end]
    require("character_start" not in span and n == step["line"] and len(words) >= 2
            and words[0] == step["head"] and words[0] in ("u4", "[u4", "u4#", "iti"),
            f"{key}: expected one written period head")
    unit = "month" if words[0] == "iti" else "u4"
    tail = " ".join(words[1:])
    plain = re.sub(r"[\[\]#]", "", tail)
    require(re.fullmatch(r"(?:[1-9]\d*\((?:gesz2|u|disz)\) )*[1-9]\d*\((?:gesz2|u|disz)\)(?:-sze3|-a|-am3)?", plain)
            and str(written_coefficient(tail, unit)) == step["number"],
            f"{key}: expected just the period coefficient")
    expression = measure.get("expression") or {}
    require(measure["function"] == "duration" and expression.get("rule") == "native_vector"
            and len(expression["terms"]) == 1 and measure["adopted"] ==
            dict(components={unit: step["number"]}, dimension="time", standard_ref=None),
            f"{key}: changed duration")
    term, = expression["terms"]
    require(term["number"] == step["number"] and term["unit"] == unit and term["op"] == "add"
            and not term.get("deleted") and term["evidence"] == [step["operand"]]
            and len(index[step["operand"]]["spans"]) == 1,
            f"{key}: changed operand")
    operand, = index[step["operand"]]["spans"]
    require((operand["line"], operand["token_start"], operand["token_end"]) == (n, start + 1, end)
            and str(written_coefficient(literal[step["operand"]], unit)) == term["number"],
            f"{key}: different occurrence of the coefficient")
    return n, start, {key, measure["id"], term["id"], expression["id"]}


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    index = local_index(record)
    held = {t["record_id"] for q in record["qualifications"]
            if q["support"] != "well_supported" or "alternatives" in q for t in q["targets"]}
    hosts = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or []}
    require(plan and len({step["item"] for step in plan}) == len(plan),
            "missing or repeated period item")
    pending = []
    for step in plan:
        key, mid = step["item"], step["measure"]
        item, measure = index[key], index[mid]
        require(mid in hosts and item in (hosts[mid].get("items") or [])
                and [k for k in hosts if index[k]["subject_ref"] == key] == [mid],
                f"{key}: expected a single local duration")
        n, start, refs = _selection(step, item, measure, index, literal, lines)
        dates = [d for d in record["document"]["dates"] if d.get("measurement_ref") == mid]
        require(len(dates) == 1 and dates[0]["kind"] == "duration"
                and dates[0]["id"] == step["date"]
                and not (held & (refs | {step["date"], hosts[mid]["id"]})),
                f"{key}: unresolved or changed period")
        pending.append((item, n, start, step["head"]))
    editor = RecordBuilder._for_edit(record, original, namespace="periodword")
    changes = []
    for item, n, start, head in pending:
        ref = editor.anchor(n, start, start + 1)
        changes.append(dict(id=item["id"], prior=item["designation"], result=[ref]))
        item.update(designation=[ref], native_term_id=native_term_id([ref], {ref: head}))
    return changes
