"""Restrict conversion at the oil component while keeping the open dimension.

The earlier assessment explicitly withholds physical conversion. That limit
is supportable even where no physical reading has been selected.
"""
from fractions import Fraction
import re

from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id, written_coefficient


def decisions():
    return decisions_for("oil_limits", key="claim")


def _points(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            if "character_start" not in sp for pos in range(sp["token_start"], sp["token_end"])}


def binding(doc, index, step):
    q = index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    refs = set(reason["evidence_refs"])
    readings = []
    for mid, _, _, _ in step["rows"]:
        m = index[mid]
        item = index[m["subject_ref"]]
        readings.append([m, item])
        refs.update(item["designation"] or [])
        refs.update(m["evidence"])
        for t in m["expression"]["terms"]:
            refs.update(t["evidence"])
            refs.update(t.get("unit_evidence", []))
    return digest(encode([doc["source_id"], doc["source_version"], q, reason, step["rows"],
                          readings, [index[k] for k in sorted(refs)]]))


def _check(record, index, literals, lines, q, row):
    key, unit, n, j = row
    m = index[key]
    item = index[m["subject_ref"]]
    v, expr = m["adopted"], m["expression"]
    require(dict(record_id=key, field="/adopted/dimension") in q["targets"]
            and unit in {"gin2", "atf:gin2"} and m["function"] == "amount" and "derivation" not in m
            and v and v["dimension"] is None and not v["standard_ref"] and "native_standard" not in v
            and expr and expr["rule"] == "native_vector" and len(expr["terms"]) == 1
            and expression_components(expr) == v["components"] and set(v["components"]) == {unit}
            and item["type_id"] == "oil" and item["designation"]
            and any(m in (e.get("measurements") or []) and item in (e.get("items") or [])
                    for e in record["entries"]), f"{key}: changed oil amount or physical axis")
    term, = expr["terms"]
    tokens = line_tokens(lines[n - 1])
    require(n >= 1 and j >= 1 and j + 1 < len(tokens)
            and tokens[j] == "gin2" and tokens[j + 1] in {"i3", "i3-gesz", "i3-udu"}
            and item["native_term_id"] == "atf:" + tokens[j + 1]
            and (n, j + 1) in _points(index, item["designation"])
            and re.fullmatch(r"[1-9][0-9]*\((?:disz|u)\)", tokens[j - 1])
            and term["unit"] == unit and term["op"] == "add" and not term.get("deleted")
            and written_coefficient(tokens[j - 1], unit) == Fraction(term["number"]) > 0
            and (n, j - 1) in _points(index, term["evidence"])
            and {(n, j - 1), (n, j)} <= _points(index, m["evidence"])
            and {(n, j - 1), (n, j)} <= _points(index, index[q["reasoning_ref"]]["evidence_refs"]),
            f"{key}: missing cited gin2 oil phrase")
    if unit == "atf:gin2":
        refs = term.get("unit_evidence", [])
        require((n, j) in _points(index, refs) and native_term_id(refs, literals) == unit,
                f"{key}: detached native denomination")
    for prior in record["qualifications"]:
        for target in prior["targets"]:
            k, field = target["record_id"], target["field"]
            if k == key and (field in {"/adopted", "/adopted/components"}
                             or field.startswith("/adopted/components/")):
                require(False, f"{key}: existing component scope")
            if prior is not q and k in {key, expr["id"], term["id"], item["id"]}:
                require("alternatives" not in prior and prior["support"] == "well_supported",
                        f"{key}: secondary hold")
    return dict(record_id=key, field="/adopted/components/" + unit)


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    keys = [row[0] for step in plan for row in step["rows"]]
    require(plan and len(keys) == len(set(keys)) and len({s["claim"] for s in plan}) == len(plan),
            "missing or repeated oil basis")
    claims = []
    for step in plan:
        key = step["claim"]
        q = index[key]
        qid = "q_oil_limit_" + key
        reason = index[q["reasoning_ref"]]
        require(qid not in index and q in record["qualifications"] and step["rows"]
                and q["support"] == "unresolved" and q.get("null_reason") == "unresolved"
                and "alternatives" not in q and "permitted_use" in q["impact"]
                and all(t["field"] == "/adopted/dimension" for t in q["targets"])
                and "conver" in reason["text"].lower()
                and binding(record["document"], index, step) == step["pin"],
                f"{key}: changed physical hold or conversion limit")
        targets = [_check(record, index, literals, lines, q, row) for row in step["rows"]]
        claims.append(dict(id=qid, targets=targets, support="well_supported",
                           impact=["permitted_use"], reasoning_ref=q["reasoning_ref"]))
    record["qualifications"].extend(claims)
    return [dict(id=q["id"], premise=step["claim"], targets=q["targets"])
            for step, q in zip(plan, claims, strict=True)]
