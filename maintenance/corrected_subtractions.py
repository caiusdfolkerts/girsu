"""Bind the subtraction sign beside a corrected or supplied reading."""

from .accounts import expression_components
from .author import RecordBuilder
from .operator_links import _points
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, written_coefficient


def decisions():
    return decisions_for("corrected_subtractions", key="term")


def _target(key, field):
    return dict(record_id=key, field=field)


def repair(record, plan, original):
    require(len(plan) == 1, "expected one reviewed subtraction")
    step, = plan
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    n, pos = step["line"], step["offset"]
    words = line_tokens(lines[n - 1])
    measure = index[step["measurement"]]
    expression = measure.get("expression") or {}
    terms = expression.get("terms", [])
    require(len(terms) >= 2 and measure["function"] == "amount" and not measure.get("derivation")
            and measure.get("adopted") and expression_components(expression) == measure["adopted"]["components"]
            and all(t["op"] == "add" and not t.get("deleted") for t in terms[:-1]),
            "changed or unavailable written amount")
    term = terms[-1]
    require(term["id"] == step["term"] and term["op"] == "subtract" and not term.get("deleted")
            and len(term["evidence"]) == 1 and 0 < pos < len(words) - 1
            and (n, pos) in _points(index, measure["evidence"])
            and all((n, pos) not in _points(index, t["evidence"]) for t in terms),
            "changed or already bound subtraction")
    operand, = term["evidence"]
    require(index[operand]["spans"] == [dict(line=n, token_start=pos + 1, token_end=pos + 2)]
            and str(written_coefficient(" ".join(words[pos:pos + 2]), term["unit"])) == term["number"]
            and term["number"] is not None, "changed or split operand")
    scoped = {term["id"], expression["id"], measure["id"]}
    require(not any((q["support"] != "well_supported" or "alternatives" in q or t["field"] == "/op")
                    for q in record["qualifications"] for t in q["targets"] if t["record_id"] in scoped),
            "disputed or previously assessed subtraction")
    basis = index[step["basis"]]
    reason = index[basis["reasoning_ref"]]
    amount = _target(measure["id"], "/adopted")
    number = _target(term["id"], "/number")
    op = _target(term["id"], "/op")
    require(basis["support"] == "well_supported" and "alternatives" not in basis
            and len(measure["evidence"]) == 1 and measure["evidence"][0] in reason["evidence_refs"],
            "changed local support")
    refs = step["context"]
    signs = " ".join(words[pos:pos + 2])
    if signs == "la2! 1(disz)!":
        require(" ".join(words) == "2(gesz'u) 3(gesz2) la2! 1(disz)! nigin2 {gesz}ma-nu"
                and pos == 2 and measure["adopted"]["components"] == {"atf:nigin2": "1379"}
                and len(refs) == 1 and refs[0] in reason["evidence_refs"]
                and index[refs[0]]["spans"] == [dict(line=n + 1, token_start=0, token_end=7)]
                and text[refs[0]] == "zi-ga-bi 3(szar2) 5(gesz'u) la2 1(u) sa gi"
                and any(mark["condition"] == "editorial_correction"
                        and index[mark["evidence_ref"]]["spans"] ==
                        [dict(line=n, token_start=pos, token_end=pos + 2)]
                        for mark in basis.get("reading_marks", ()))
                and not any(t in (amount, number) for q in record["qualifications"] for t in q["targets"]),
                "changed corrected pair or valuation context")
    elif signs == "la2! igi-6(disz)-gal2":
        require(" ".join(words) == "szunigin 2(disz) ma-na 3(disz) gin2 la2! igi-6(disz)-gal2"
                and pos == 5 and measure["adopted"]["components"] == {"ma-na": "2", "gin2": "17/6"}
                and basis["targets"] == [amount] and not basis.get("reading_marks")
                and len(refs) == 3 and len({index[v]["spans"][0]["line"] for v in refs}) == 3
                and all(index[v]["spans"][0]["line"] < n
                        and text[v].endswith(" gin2 la2 igi-6(disz)-gal2") for v in refs),
                "changed silver recap or subtraction parallels")
    else:
        require(signs == "la2 <1(disz@t)>" and words[pos - 1] == "3(u)" and not refs
                and measure["adopted"]["components"] == {"count": "29"}
                and number in basis["targets"] and amount in basis["targets"]
                and dict(condition="editorial_correction", evidence_ref=operand) in basis.get("reading_marks", ()),
                "expected independently supported supplied one")
    editor = RecordBuilder._for_edit(record, original, namespace="subtraction")
    anchor = editor.anchor(n, pos, pos + 1)
    term["evidence"].insert(0, anchor)
    event = dict(id=term["id"], measurement=measure["id"], evidence=anchor, prior=[operand])
    if words[pos] == "la2!":
        marks = [dict(condition="editorial_correction", evidence_ref=anchor)]
        if signs == "la2! 1(disz)!":
            marks.append(dict(condition="editorial_correction", evidence_ref=operand))
            event["assessment"] = editor.qualify(
                [op, number, amount], "well_supported", ["evidence_dependence"],
                "The edition corrects both la2 and the following one. Subtracting one from 1,380 "
                "gives 1,379 nigin2. The following zi-ga-bi figure repeats the subtraction at ten "
                "times the scale, with ten taken from 13,800. This parallel supports the edited "
                "reading without relying on the calculation comment or reconciling later balances.",
                [*measure["evidence"], anchor, operand, *refs], reading_marks=marks)
        else:
            basis["targets"].append(op)
            basis["reading_marks"] = marks
            if "evidence_dependence" not in basis["impact"]:
                basis["impact"].append("evidence_dependence")
            reason["evidence_refs"].extend([anchor, *refs])
            reason["text"] += (
                " The correction falls on la2. Three earlier gin2 amounts use the same subtraction "
                "of one sixth, supporting the operation in the recap without assuming that it "
                "equals a sum of the surviving entries.")
            event["extended"] = basis["id"]
    return [event]
