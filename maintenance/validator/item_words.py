"""Keep a measured amount out of its own item's lexical designation."""

import re

from .common import extract_evidence, line_tokens, source_lines


_NUMERAL = re.compile(r"(?:\d+(?:/\d+)?\([^()]+\))")
_MARKS = str.maketrans("", "", "[]<>#?!")
_UNITS = {"sila3", "gur", "barig", "ban2", "la2"}


def _selection(spans, lines):
    """Map each physical token to the selected character positions."""
    selected = set()
    for span in spans:
        line = span["line"]
        tokens = line_tokens(lines[line - 1])
        for token in range(span["token_start"], span["token_end"]):
            start = span.get("character_start", 0)
            end = span.get("character_end", len(tokens[token]))
            selected.update((line, token, char) for char in range(start, end))
    return selected


def _contains_amount(designation, terms, evidence, lines):
    """Find bare amounts or complete amounts spliced to a separate clause."""
    spans = [span for key in designation for span in evidence[key]["spans"]]
    single_line = len({span["line"] for span in spans}) == 1
    if single_line:
        # A grade or vessel size can legitimately include numerals with a noun.
        text = " ".join(extract_evidence(evidence[key], lines) for key in designation)
        tokens = text.translate(_MARKS).split()
        if not tokens or any(t not in _UNITS and not _NUMERAL.fullmatch(t) for t in tokens):
            return False
    selected = _selection(spans, lines)
    amount_lines = set()
    for term in terms:
        operands = [span for key in term["evidence"] for span in evidence[key]["spans"]]
        if not operands or not _selection(operands, lines) <= selected:
            return False
        amount_lines.update(span["line"] for span in operands)
        literal = " ".join(extract_evidence(evidence[key], lines) for key in term["evidence"])
        if not any(_NUMERAL.fullmatch(token) for token in literal.translate(_MARKS).split()):
            return False
    if single_line:
        return True
    for span in spans:
        if span["line"] not in amount_lines:
            literal = extract_evidence({"spans": [span]}, lines).translate(_MARKS)
            if re.search(r"[a-wy-zA-WY-Z]", _NUMERAL.sub("", literal)):
                return True
    return False


def errors(record, original):
    """Require physical overlap with the whole non-deleted amount of this item."""
    evidence = {anchor["id"]: anchor for anchor in record["document"]["evidence"]}
    lines = source_lines(original)
    for entry in record["entries"]:
        items = {item["id"]: item for item in entry.get("items") or []}
        for measure in entry.get("measurements") or []:
            if measure["function"] != "amount" or measure["subject_ref"] not in items:
                continue
            item = items[measure["subject_ref"]]
            designation = item.get("designation")
            expression = measure.get("expression")
            if not designation or not expression:
                continue
            terms = [term for term in expression["terms"] if not term.get("deleted")]
            if not terms or any(term["number"] is None for term in terms):
                continue
            if _contains_amount(designation, terms, evidence, lines):
                yield f"{item['id']}/designation includes its own amount {measure['id']}"
