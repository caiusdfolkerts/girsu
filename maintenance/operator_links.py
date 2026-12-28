"""Keep a separately written la2 in the evidence of the operand it negates."""
import re

from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, written_coefficient

_NUM = re.compile(r"\d+(?:/\d+)?\((?:u|gesz2|gesz'u|szar2|szar'u|asz|disz|dis|barig|ban2|sila3|gur|gin2|iku|esze3|bur3)(?:@t|@c|@v)?\)(?:-sze3|-ta|-kam|-am3)?#?")
_RECIP = re.compile(r"igi-\d+\((?:u|disz|asz)\)-gal2(?:-bi)?#?")


def decisions():
    return decisions_for("operator_links", key="term")


def _points(index, refs):
    return [(s["line"], pos) for ref in refs for s in index[ref]["spans"]
            for pos in range(s["token_start"], s["token_end"])]


def _reading(index, words, measure, prior, right):
    left_points = _points(index, prior["evidence"])
    right_points = _points(index, right["evidence"])
    line, position = right_points[0]
    offset = position - 1
    if offset < 1 or left_points[-1] != (line, offset - 1):
        return
    row = words[line]
    if row[offset] != "la2" or not _NUM.fullmatch(row[offset - 1]):
        return
    if not (_NUM.fullmatch(row[position]) or _RECIP.fullmatch(row[position])):
        return
    if any("character_start" in span for term in (prior, right)
           for ref in term["evidence"] for span in index[ref]["spans"]):
        return
    if any(n != line for n, pos in left_points + right_points):
        return
    if right_points != [(line, k) for k in range(position, right_points[-1][1] + 1)]:
        return
    if left_points != [(line, k) for k in range(left_points[0][1], offset)]:
        return
    if any(re.search(r"[?\[\]<>!]", row[k]) for n, k in left_points + right_points):
        return
    if any(word.count("[") != word.count("]") for word in row[:left_points[0][1]]):
        return
    if prior.get("deleted") or right.get("deleted") or prior["op"] != "add":
        return
    for term, pts in ((prior, left_points), (right, right_points)):
        literal = " ".join(row[k] for _, k in pts)
        if term["number"] is None or str(written_coefficient(literal, term["unit"])) != term["number"]:
            return
    if str(written_coefficient(" ".join(row[offset:right_points[-1][1] + 1]),
                               right["unit"])) != right["number"]:
        return
    measured = _points(index, measure["evidence"])
    if (line, offset) not in measured:
        if (line, offset - 1) not in measured or (line, position) not in measured:
            return
    return line, offset


def candidates(record, original):
    doc = record["document"]
    _, lines = _witness(doc, original)
    words = {n: line_tokens(line) for n, line in enumerate(lines, 1)}
    index = local_index(record)
    held = {t["record_id"] for q in record["qualifications"]
            if q["support"] in {"ambiguous", "unresolved"} or "alternatives" in q
            for t in q["targets"]}
    for entry in record["entries"]:
        for measure in entry.get("measurements") or ():
            expression = measure.get("expression") or {}
            terms = expression.get("terms", ())
            for prior, right in zip(terms, terms[1:]):
                if right["op"] != "subtract" or measure.get("derivation"):
                    continue
                if held.intersection((entry["id"], measure["id"], expression["id"],
                                      prior["id"], right["id"])):
                    continue
                if not measure.get("adopted") or expression_components(expression) is None:
                    continue
                position = _reading(index, words, measure, prior, right)
                if position is None:
                    continue
                line, offset = position
                if any((line, offset) in _points(index, term["evidence"]) for term in terms):
                    continue
                yield dict(term=right["id"], measurement=measure["id"], line=line, offset=offset,
                           pin=digest(encode([entry["id"], measure, list(words[line])])))


def repair(record, plan, original):
    """Preserve both operands, signed vectors, dependencies and all prior references."""
    require(plan and len(plan) == len({step["term"] for step in plan}), "duplicate operator decisions")
    indexed = {step["term"]: step for step in candidates(record, original)}
    require(all(indexed.get(step["term"]) == step for step in plan), "changed operator or scope")
    index = local_index(record)
    editor = RecordBuilder._for_edit(record, original, namespace="operator")
    edits = []
    for step in plan:
        measure = index[step["measurement"]]
        term = index[step["term"]]
        n, pos = step["line"], step["offset"]
        prior = list(term["evidence"])
        stop = _points(index, prior)[-1][1] + 1
        marker = editor.anchor(n, pos, stop)
        term["evidence"] = [marker]
        add = (n, pos) not in _points(index, measure["evidence"])
        if add:
            measure["evidence"].append(editor.anchor(n, pos, pos + 1))
        edits.append(dict(id=term["id"], measurement=measure["id"], prior=prior,
                          evidence=marker, line=n, measurement_added=add,
                          measurement_ref=measure["evidence"][-1] if add else None))
    return edits
