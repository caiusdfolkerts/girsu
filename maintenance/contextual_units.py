"""Preserve an assessed contextual unit on its own evaluated component.

The premise is a specific reviewed term's /unit assessment. Signs in
another line corroborate that assessment only at its cited coordinates.
"""
from fractions import Fraction

from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, written_coefficient


def decisions():
    return decisions_for("contextual_units", key="claim")


def _points(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            if "character_start" not in sp for pos in range(sp["token_start"], sp["token_end"])}


def _plain(token):
    return token.translate(str.maketrans("", "", "[]#!?<>"))


def binding(doc, index, step):
    q = index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    refs = set(reason["evidence_refs"])
    scopes = []
    for part in step["parts"]:
        m = index[part["measurement"]]
        scopes.append([m["function"], m["expression"], m["adopted"]])
        if any("common_anchor" in operand for operand in part["operands"]):
            refs.update(m["evidence"])
            scopes.append(m["evidence"])
        for term in m["expression"]["terms"]:
            refs.update(term["evidence"])
    return digest(encode([doc["source_id"], doc["source_version"], q, reason, step["parts"],
                          scopes, [index[ref] for ref in sorted(refs)]]))


def _part(record, index, literals, lines, q, part):
    key, unit = part["measurement"], part["unit"]
    m = index[key]
    require(unit in {"gur", "ma-na", "sila3"} and "derivation" not in m
            and any(m in (e.get("measurements") or []) for e in record["entries"])
            and m.get("expression") and m["expression"]["rule"] == "native_vector"
            and m["function"] in {"amount", "rate"} and m["adopted"],
            f"{key}: expected a written native amount or numerator")
    rate = m["function"] == "rate"
    value = m["adopted"]["numerator"] if rate else m["adopted"]
    field = ("/adopted/numerator/components/" if rate else "/adopted/components/") + unit
    require(value["dimension"] == ("mass" if unit == "ma-na" else "capacity")
            and unit in value["components"] and expression_components(m["expression"]) == value["components"]
            and not any(t["record_id"] == key and (t["field"] == field or field.startswith(t["field"] + "/"))
                        for t in q["targets"]), f"{key}: changed or already qualified component")
    reason = index[q["reasoning_ref"]]
    points = _points(index, reason["evidence_refs"])
    operands = part["operands"]
    require(operands and len(operands) == len({o["term"] for o in operands}),
            f"{key}: missing or repeated operand")
    for operand in operands:
        term = index[operand["term"]]
        require(term in m["expression"]["terms"] and not term.get("deleted") and term["unit"] == unit
                and dict(record_id=term["id"], field="/unit") in q["targets"],
                f"{key}: detached unit")
        n, i, token = operand["number"]
        a, j, sign = operand["unit_sign"]
        raw = " ".join(literals[ref] for ref in term["evidence"])
        # A reviewed register can cite its unit heading in the reasoning
        # and repeat that very evidence ID on each enumerated amount.
        if "common_anchor" in operand:
            shared = operand["common_anchor"]
            source = (record["document"]["source_id"], q["id"])
            require(source in {("P108554", "q4"), ("P115753", "q14"),
                               ("P142606", "q329"), ("P317634", "q62")}
                    and not rate and shared in reason["evidence_refs"] and shared in m["evidence"]
                    and (a, j) in _points(index, [shared]) and (n, i) in _points(index, m["evidence"]),
                    f"{key}: changed register or common unit witness")
            number_scope = _points(index, m["evidence"])
            if source[0] == "P142606":
                require((unit == "ma-na" and value["components"][unit] in {"1", "3/2", "2"})
                        or (unit == "sila3" and value["components"] == {"ban2": "1", "sila3": "5"}),
                        f"{key}: outside the stated allowance series")
            if source[0] == "P317634":
                require(unit == "ma-na" and value["components"][unit] in {"1", "3/2", "2", "3"},
                        f"{key}: outside the stated wool series")
        else:
            number_scope = points
        require(a != n and min(a, n) > 0 and min(i, j) >= 0
                and (n, i) in _points(index, term["evidence"]) & number_scope and (a, j) in points
                and line_tokens(lines[n - 1])[i] == token and line_tokens(lines[a - 1])[j] == sign
                and _plain(sign) in {unit, unit + "-ta"} and "(" in token
                and all(_plain(w) != unit and not _plain(w).startswith(unit + "-")
                        for w in line_tokens(lines[n - 1]))
                and written_coefficient(raw, unit) == Fraction(term["number"]) > 0,
                f"{key}: missing contextual evidence")
    protected = {key, m["expression"]["id"], *(t["id"] for t in m["expression"]["terms"])}
    for prior in record["qualifications"]:
        if prior["support"] != "well_supported" or "alternatives" in prior:
            require(all(t["record_id"] not in protected for t in prior["targets"]),
                    f"{key}: disputed or conditional operand")
    return dict(record_id=key, field=field)


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({p["claim"] for p in plan}), "empty or duplicate unit assessments")
    claims = []
    for step in plan:
        key = step["claim"]
        q = index[key]
        qid = "q_context_unit_" + key
        # A reviewed choice of native unit sometimes declares meaning
        # and permitted use only. Carry meaning in those cases. Do not
        # introduce a new evidence-dependence assessment.
        impact = "evidence_dependence" if "evidence_dependence" in q["impact"] else "meaning"
        require(qid not in index and q in record["qualifications"] and q["support"] == "well_supported"
                and (impact == "evidence_dependence" or set(q["impact"]) == {"meaning", "permitted_use"})
                and "null_reason" not in q
                and "alternatives" not in q and step["parts"]
                and binding(record["document"], index, step) == step["pin"],
                f"{key}: changed unit assessment")
        targets = [_part(record, index, literals, lines, q, p) for p in step["parts"]]
        require(len(targets) == len({(t["record_id"], t["field"]) for t in targets}),
                f"{key}: repeated component")
        claims.append(dict(id=qid, targets=targets, support="well_supported",
                           impact=[impact], reasoning_ref=q["reasoning_ref"]))
    record["qualifications"].extend(claims)
    return [dict(id=q["id"], premise=p["claim"], targets=q["targets"])
            for p, q in zip(plan, claims, strict=True)]
