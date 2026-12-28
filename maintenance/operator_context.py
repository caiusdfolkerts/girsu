"""Bind a standalone sign while retaining all existing operand evidence."""
import re

from .author import RecordBuilder
from .operator_links import _points
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, written_coefficient


def decisions():
    return decisions_for("operator_context", key="term")


_NUMBER = re.compile(r"(?:\d+(?:/\d+)?\([^()]+\)(?:-ta|-sze3|-kam|-am3)?|igi-\d+\([^()]+\)-gal2(?:-bi)?)")
_UNIT = {"gin2", "sila3", "ma-na", "sze", "gur", "u4", "barig", "ban2",
         "bur3", "iku", "esze3", "ninda", "kusz3", "gu2", "sar", "szusi"}


def _numeral(word):
    return _NUMBER.fullmatch(re.sub(r"[#?\[\]!]", "", word))


def _position(index, words, measure, prior, right):
    left_points = _points(index, prior["evidence"])
    right_points = _points(index, right["evidence"])
    if any("character_start" in sp for term in (prior, right)
           for ref in term["evidence"] for sp in index[ref]["spans"]):
        return
    numbers = [(n, i) for n, i in right_points if _numeral(words[n][i])]
    if not numbers:
        return
    n, position = numbers[0]
    offset = position - 1
    row = words[n]
    if offset < 1 or row[offset] not in ("la2", "la2#"):
        return
    if any(mark in row[offset - 1] + row[position] for mark in ("<", ">")):
        return
    leading = " ".join(row[:offset])
    if leading.count("[") != leading.count("]") or leading.count("<") != leading.count(">"):
        return
    if (n, offset) in left_points or (n, offset) in right_points:
        return
    before = [(line, i) for line, i in left_points if line == n and i < offset]
    if not before:
        return
    _, last = before[-1]
    between = row[last + 1:offset]
    if len(between) > 1 or any(word.rstrip("#") not in _UNIT for word in between):
        return
    if not _numeral(row[last]) and row[last] not in ("x", "[x]", "[n]", "[...]"):
        return
    if not right["number"] or prior["op"] != "add" or prior.get("deleted") or right.get("deleted"):
        return
    if any(i < offset and _numeral(words[line][i]) for line, i in right_points if line == n):
        return
    if (n, offset) not in _points(index, measure["evidence"]):
        return
    if any(line != n for line, i in right_points):
        return
    refs = right["evidence"]
    areas = [_points(index, [ref]) for ref in refs]
    if any(area[0] < (n, offset) < area[-1] for area in areas):
        return
    insert = sum(area[-1] < (n, offset) for area in areas)
    if any(area[0] < (n, offset) for area in areas[insert:]):
        return
    if areas[insert][0] != (n, position):
        return
    literal = [" ".join(words[line][i] for line, i in area) for area in areas]
    literal.insert(insert, row[offset])
    if str(written_coefficient(" ".join(literal), right["unit"])) != right["number"]:
        return
    return n, offset, insert


def candidates(record, original):
    doc = record["document"]
    _, lines = _witness(doc, original)
    words = {n: line_tokens(line) for n, line in enumerate(lines, 1)}
    index = local_index(record)
    targets = {t["record_id"] for q in record["qualifications"]
               if "alternatives" in q for t in q["targets"]}
    held_ops = {t["record_id"] for q in record["qualifications"]
                if q["support"] != "well_supported" or "alternatives" in q
                for t in q["targets"] if t["field"] == "/op"}
    for entry in record["entries"]:
        for measure in entry.get("measurements") or ():
            expression = measure.get("expression") or {}
            terms = expression.get("terms", ())
            for prior, right in zip(terms, terms[1:]):
                if right["op"] != "subtract" or measure.get("derivation"):
                    continue
                if right["id"] in held_ops or targets.intersection(
                    (entry["id"], measure["id"], expression["id"], prior["id"], right["id"])
                ):
                    continue
                pos = _position(index, words, measure, prior, right)
                if pos is None:
                    continue
                line, offset, insert = pos
                if any((line, offset) in _points(index, term["evidence"]) for term in terms):
                    continue
                if words[line][offset] == "la2#" and not any(
                    mark["condition"] == "damaged" and
                    (line, offset) in _points(index, [mark["evidence_ref"]])
                    and any(t["record_id"] in (measure["id"], right["id"], expression["id"])
                            for t in q["targets"])
                    for q in record["qualifications"] for mark in q.get("reading_marks", ())
                ):
                    continue
                yield dict(term=right["id"], measurement=measure["id"], line=line, offset=offset,
                           insert=insert, pin=digest(encode([entry["id"], measure, list(words[line])])))


def repair(record, plan, original):
    require(plan and len(plan) == len({step["term"] for step in plan}), "duplicate operator decisions")
    indexed = {step["term"]: step for step in candidates(record, original)}
    require(all(indexed.get(step["term"]) == step for step in plan), "changed operator or scope")
    index = local_index(record)
    editor = RecordBuilder._for_edit(record, original, namespace="operator_context")
    edits = []
    for step in plan:
        term = index[step["term"]]
        n, pos = step["line"], step["offset"]
        marker = editor.anchor(n, pos, pos + 1)
        prior = list(term["evidence"])
        term["evidence"].insert(step["insert"], marker)
        edits.append(dict(id=term["id"], measurement=step["measurement"], prior=prior,
                          evidence=marker, line=n))
    return edits
