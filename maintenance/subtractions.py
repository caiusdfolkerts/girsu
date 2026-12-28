"""Restore ordered operands where one term encoded the net of an explicit la2.

Each decision pins one current term and its contiguous ATF span. The dispatcher
checks the prior record digest. Both sides use the existing unit, including its
native evidence when present. The operator belongs to the second anchor.
"""

import re

from .accounts import expression_components
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, walk, written_coefficient


_NUMERAL = re.compile(r"\d+(?:/\d+)?\((?:u|gesz2|gesz'u|szar2|szar'u|asz|disz)(?:@t|@c)?\)(?:-sze3)?")


def decisions():
    return decisions_for("subtractions", key=0)


def embedded(literal, unit):
    """Distinguish a subtraction inside a coefficient from a leading operator."""
    tokens = literal.split()
    return any(re.sub(r"[\[\]#?!]", "", token) == "la2"
               and written_coefficient(" ".join(tokens[:i]), unit) is not None
               and written_coefficient(" ".join(tokens[i + 1:]), unit) is not None
               for i, token in enumerate(tokens))


def errors(record, original):
    """A decoded net cannot replace two written operands of one expression."""
    if b"la2" not in original:
        return
    evidence, _ = _witness(record["document"], original)
    for entry in record["entries"]:
        for measure in entry.get("measurements") or ():
            for term in (measure.get("expression") or {}).get("terms", ()):
                if term.get("deleted") or term["number"] is None:
                    continue
                literal = " ".join(evidence[key] for key in term["evidence"])
                if "la2" in literal and embedded(literal, term["unit"]):
                    yield f"{term['id']}: preserve the separate operands of la2"


def _anchor(key, line, start, end):
    return dict(id=key, spans=[dict(line=line, token_start=start, token_end=end)])


def repair(record, plan, original):
    doc = record["document"]
    _, lines = _witness(doc, original)
    index = local_index(record)
    protected = {node["record_id"] for _, node in walk(record) if "record_id" in node}
    for note in record["reasoning"]:
        protected.update(p for p in note["premise_refs"] if isinstance(p, str))
    edits = []
    for key, mid, ref, line, start, minus, end, unit, left, right in plan:
        measure = index[mid]
        expression = measure.get("expression") or {}
        terms = expression.get("terms", [])
        prior = index[key]
        require(prior in terms and prior["evidence"] == [ref] and prior["unit"] == unit
                and all(term["op"] == "add" and not term.get("deleted") for term in terms)
                and not protected.intersection((key, expression["id"]))
                and measure.get("adopted") and not measure.get("derivation"),
                f"{key}: changed or qualified operand")
        require(index[ref] == _anchor(ref, line, start, end)
                and start < minus and minus + 2 == end,
                f"{key}: changed subtraction span")
        tokens = line_tokens(lines[line - 1])
        require(tokens[minus] == "la2" and all(_NUMERAL.fullmatch(token)
                for token in tokens[start:minus] + tokens[minus + 1:end]),
                f"{key}: expected intact numeral signs around la2")
        positive = written_coefficient(" ".join(tokens[start:minus]), unit)
        negative = written_coefficient(" ".join(tokens[minus + 1:end]), unit)
        require(positive is not None and negative is not None and positive > negative > 0
                and (str(positive), str(negative)) == (left, right)
                and str(positive - negative) == prior["number"],
                f"{key}: subtraction disagrees with coefficients")
        first = _anchor("la2_left_" + key, line, start, minus)
        second = _anchor("la2_right_" + key, line, minus, end)
        # Keep the existing term ID for the first operand. All witnesses of
        # the complete expression, including the old combined span, survive.
        pair = [dict(prior, evidence=[first["id"]], number=left),
                dict(prior, id="la2_minus_" + key, evidence=[second["id"]],
                     op="subtract", number=right)]
        require(all(obj["id"] not in index for obj in (first, second, pair[1])),
                f"{key}: duplicate subtraction ID")
        i = terms.index(prior)
        revised = terms[:i] + pair + terms[i + 1:]
        require(expression_components(expression) == measure["adopted"]["components"]
                == expression_components(dict(expression, terms=revised)),
                f"{key}: inconsistent native vector")
        doc["evidence"].extend((first, second))
        expression["terms"] = revised
        edits.append(dict(id=key, measurement=mid, prior=prior, result=pair,
                          anchors=[first, second]))
    return edits
