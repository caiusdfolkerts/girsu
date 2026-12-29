"""Bind a term to its separate written unit without changing its value."""

import re

from .accounts import UNITS, expression_components
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, written_coefficient


_NUMBER = re.compile(r"\d+(?:/\d+)?\((?:u|gesz2|gesz'u|szar2|szar'u|asz|disz|dis)\)")
_SMALL = re.compile(r"\d+(?:/\d+)?\((?:ban2|barig|sila3)\)")
_UNITS = {"sila3", "gur", "ma-na", "gu2", "gin2"}


def decisions():
    return decisions_for("unit_citations", key=0)


def _tokens(index, refs):
    return {(sp["line"], pos) for ref in refs or () for sp in index[ref]["spans"]
            if "character_start" not in sp for pos in range(sp["token_start"], sp["token_end"])}


def _postposed(words, line, end, designation, terms, index):
    """In a leading gur amount, skip only its smaller terms and named commodity."""
    if words.count("gur") != 1 or any(t["unit"] not in {"barig", "ban2", "sila3"} for t in terms):
        return None
    pos = words.index("gur")
    smaller = set()
    for other in terms:
        for n, k in _tokens(index, other["evidence"]):
            if n == line and (_SMALL.fullmatch(words[k]) or _NUMBER.fullmatch(words[k])):
                smaller.add(k)
                if other["unit"] == "sila3" and words[k + 1:k + 2] == ["sila3"]:
                    smaller.add(k + 1)
    for k in range(end, pos):
        if k not in smaller and ((line, k) not in designation or re.search(r"[()<>?!#\[\]]", words[k])):
            return None
    return pos if pos > end else None


def _positions(entry, measure, index, lines, held):
    expr = measure.get("expression") or {}
    quantity = measure.get("adopted")
    if (measure.get("function") != "amount" or not quantity or measure.get("derivation")
            or expr.get("rule") != "native_vector"):
        return
    terms = expr["terms"]
    subject = measure["subject_ref"]
    if (held.intersection([entry["id"], measure["id"], subject, expr["id"], *(t["id"] for t in terms)])
            or any(t["op"] != "add" or t.get("deleted") or t["number"] is None for t in terms)
            or expression_components(expr) != quantity["components"]):
        return
    posting = _tokens(index, entry["evidence"])
    measured = _tokens(index, measure["evidence"])
    designation = _tokens(index, index.get(subject, {}).get("designation"))
    occupied = _tokens(index, [ref for term in terms for ref in term["evidence"]])
    for term in terms:
        unit = term["unit"]
        if (unit not in _UNITS or UNITS[unit] != quantity["dimension"] or "unit_evidence" in term
                or len(term["evidence"]) != 1 or sum(t["unit"] == unit for t in terms) != 1):
            continue
        spans = index[term["evidence"][0]]["spans"]
        if len(spans) != 1 or "character_start" in spans[0]:
            continue
        span, = spans
        n, start, end = span["line"], span["token_start"], span["token_end"]
        words = lines[n]
        coefficient = words[start:end]
        if (not all(_NUMBER.fullmatch(w) for w in coefficient)
                or not _tokens(index, term["evidence"]) <= measured):
            continue
        if words[end:end + 1] == [unit]:
            pos = end
        elif unit == "gur" and term is terms[0] and start == 0:
            pos = _postposed(words, n, end, designation, terms[1:], index)
        else:
            continue
        if (pos is None or (n, pos) not in posting or (n, pos) in designation or (n, pos) in occupied
                or any(re.search(r"[\[\]<>]", w) for w in words[:pos + 1])):
            continue
        if all(str(written_coefficient(" ".join(seq), unit)) == term["number"]
               for seq in (coefficient, [*coefficient, unit])):
            yield [term["id"], measure["id"], n, pos, (n, pos) not in measured]


def candidates(record, original):
    _, source = _witness(record["document"], original)
    lines = {n: line_tokens(line) for n, line in enumerate(source, 1)}
    index = local_index(record)
    held = {t["record_id"] for q in record["qualifications"]
            if q["support"] != "well_supported" or "alternatives" in q for t in q["targets"]}
    for entry in record["entries"]:
        for measure in entry.get("measurements") or ():
            yield from _positions(entry, measure, index, lines, held)


def repair(record, plan, original):
    require(plan and plan == list(candidates(record, original)), "changed unit citation or scope")
    index = local_index(record)
    editor = RecordBuilder._for_edit(record, original, namespace="unit_sign")
    edits = []
    for term, measure, n, pos, extend in plan:
        ref = editor.anchor(n, pos, pos + 1)
        index[term]["evidence"].append(ref)
        if extend:
            index[measure]["evidence"].append(ref)
        edits.append(dict(id=term, measurement=measure, evidence=ref, added_to_measurement=extend))
    return edits
