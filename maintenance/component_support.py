"""Carry an assessed coefficient's dependence to its evaluated native component.

Each plan names existing positive /number assessments. No new interpretation
of the reading, adjacent digits, denomination or calculation is made here.
"""
import re
from fractions import Fraction

from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, written_coefficient


def decisions():
    return decisions_for("component_support", key="qualification")


def _positions(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            if "character_start" not in sp for pos in range(sp["token_start"], sp["token_end"])}


def _marked(tokens, i):
    # A query or damage on -ta, -kam or a separate unit is not a
    # marked coefficient. Include an interior sign of a balanced supply.
    match = re.fullmatch(r"(\[?)\d+(?:/\d+)?\([^()]+\)([!?\]#]*)(?:-.*)?", tokens[i])
    if not match:
        return False
    if any(c in match[2] for c in "?!#"):
        return True
    left = "".join(tokens[:i]) + match[1]
    right = tokens[i][match.start(2):] + "".join(tokens[i + 1:])
    return (left.rfind("[") > left.rfind("]") and "]" in right
            and ("[" not in right or right.index("]") < right.index("[")))


def _signs(index, lines, term, reason):
    positions = _positions(index, term["evidence"]) & _positions(index, reason["evidence_refs"])
    result = []
    for n, i in sorted(positions):
        tokens = line_tokens(lines[n - 1])
        if _marked(tokens, i):
            result.append([n, i, tokens[i]])
    return result


def _contributes(literal, raw, term):
    words = literal.split()
    if raw not in words:
        return False
    words.remove(raw)
    return written_coefficient(" ".join(words), term["unit"]) != Fraction(term["number"])


def binding(doc, index, step):
    q = index[step["qualification"]]
    reason = index[q["reasoning_ref"]]
    refs = set(reason["evidence_refs"]) | {m["evidence_ref"] for m in q.get("reading_marks", [])}
    objects = []
    for part in step["components"]:
        measurement = index[part["measurement"]]
        objects.append([measurement["function"], measurement["adopted"], measurement["expression"]])
        for term in measurement["expression"]["terms"]:
            refs.update(term["evidence"])
    return digest(encode([doc["source_id"], doc["source_version"], q, reason, step["components"],
                          objects, [index[ref] for ref in sorted(refs)]]))


def _target(record, index, lines, literals, part, q):
    key, path = part["measurement"], part["field"]
    m = index[key]
    require(any(m in (e.get("measurements") or []) for e in record["entries"])
            and m.get("expression") and m.get("adopted") and "derivation" not in m,
            f"{key}: expected a written adopted value")
    expr = m["expression"]
    rate = m["function"] == "rate"
    value = m["adopted"]["numerator"] if rate else m["adopted"]
    base = "/adopted/numerator/components/" if rate else "/adopted/components/"
    require(expr["rule"] in {"native_vector", "entity_count"} and path.startswith(base)
            and expression_components(expr) == value["components"],
            f"{key}: wrong axis or changed expression")
    unit = path[len(base):].replace("~1", "/").replace("~0", "~")
    require(unit in value["components"] and path == base + unit.replace("~", "~0").replace("/", "~1")
            and not any(t["record_id"] == key and
                        (t["field"] == path or path.startswith(t["field"] + "/")) for t in q["targets"]),
            f"{key}: absent or already qualified component")
    ids = {key, expr["id"], *(term["id"] for term in expr["terms"])}
    for claim in record["qualifications"]:
        if claim["support"] != "well_supported" or "alternatives" in claim:
            # A separately withheld dimension does not qualify or
            # suppress the native coefficient. Never supply that axis.
            require(all(t["record_id"] not in ids
                        or (t["record_id"] == key and t["field"] == "/adopted/dimension"
                            and not rate and value["dimension"] is None and "alternatives" not in claim)
                        for t in claim["targets"]),
                    f"{key}: disputed or conditional measurement")
    operands = part["operands"]
    require(operands and len({a["term"] for a in operands}) == len(operands),
            f"{key}: missing or repeated operand")
    for operand in operands:
        term = index[operand["term"]]
        require(term in expr["terms"] and not term.get("deleted") and term["op"] in {"add", "subtract"}
                and ("count" if expr["rule"] == "entity_count" else term["unit"]) == unit
                and dict(record_id=term["id"], field="/number") in q["targets"],
                f"{key}: detached coefficient")
        literal = " ".join(literals[a] for a in term["evidence"])
        require(term["number"] and Fraction(term["number"]) > 0
                and written_coefficient(literal, term["unit"]) == Fraction(term["number"])
                and operand["signs"] and operand["signs"] == _signs(
                    index, lines, term, index[q["reasoning_ref"]])
                and all(_contributes(literal, raw, term) for _, _, raw in operand["signs"]),
                f"{key}: changed reading or missing evidence")
    return dict(record_id=key, field=path)


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    require(plan and len({p["qualification"] for p in plan}) == len(plan),
            "empty or duplicate qualification")
    edits = []
    for step in plan:
        key = step["qualification"]
        q = index[key]
        require(q in record["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q and "null_reason" not in q and step["components"]
                and binding(record["document"], index, step) == step["pin"],
                f"{key}: changed operand assessment")
        targets = [_target(record, index, lines, literals, part, q) for part in step["components"]]
        require(len(targets) == len({(t["record_id"], t["field"]) for t in targets}),
                f"{key}: duplicate component")
        edits.append(dict(id=key, field="/targets", appended=targets))
    for edit in edits:
        index[edit["id"]]["targets"].extend(edit["appended"])
    return edits
