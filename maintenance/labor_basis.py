"""Keep a reviewed labor reading with its own numeric component.

These decisions never normalize work, equate a period with labor, or
classify a workforce anew. Each assessment targets a measurement or its unique roster subject.
The reasoning cites every accepted operand.
"""
from fractions import Fraction

from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, written_coefficient


def decisions():
    return decisions_for("labor_basis", key="claim")


def _points(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            if "character_start" not in sp for pos in range(sp["token_start"], sp["token_end"])}


def binding(doc, index, step):
    q = index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    refs = set(reason["evidence_refs"])
    readings = []
    for key, unit, route, n, period in step["rows"]:
        if route == "slot":
            readings.append(index[index[key]["subject_ref"]])
        for mid in [key] + ([period] if period else []):
            m = index[mid]
            readings.append(m)
            refs.update(m["evidence"])
            for term in m["expression"]["terms"]:
                refs.update(term["evidence"])
                refs.update(term.get("unit_evidence", ()))
    return digest(encode([doc["source_id"], doc["source_version"], q, reason, step["rows"],
                          readings, [index[k] for k in sorted(refs)]]))


def _words(line):
    return [word.translate(str.maketrans("", "", "[]#!?<>*")) for word in line_tokens(line)]


def _check(index, owners, literals, lines, cited, q, row):
    key, unit, route, n, period = row
    m = index[key]
    v, ex = m["adopted"], m["expression"]
    premise = dict(record_id=key, field="/subject_ref" if route == "assignment" else "/function")
    if route == "slot":
        premise = dict(record_id=m["subject_ref"], field="/type_id")
    require(key in owners and 1 <= n <= len(lines) and ex and v and "derivation" not in m
            and m["function"] in {"amount", "relative_work"}
            and premise in q["targets"]
            and unit in v["components"] and "/" not in unit and "~" not in unit
            and expression_components(ex) == v["components"] and Fraction(v["components"][unit]) > 0,
            f"{key}: changed labor basis or expression")
    words = _words(lines[n - 1])
    here = {i for a, i in cited if a == n}
    operands = [t for t in ex["terms"] if ex["rule"] == "entity_count" or t["unit"] == unit]
    coords = _points(index, [ref for t in operands for ref in t["evidence"]])
    require(coords and {a for a, _ in coords} == {n}
            and coords <= cited and coords <= _points(index, m["evidence"])
            and all(not t.get("deleted") and written_coefficient(
                " ".join(literals[ref] for ref in t["evidence"]), t["unit"]) == Fraction(t["number"])
                for t in operands), f"{key}: missing cited coefficient")
    value = Fraction(v["components"][unit])
    first = min(coords)[1]
    require(bool(period) == (route in {"extent", "assignment"} or route == "day" and unit == "count"),
            f"{key}: changed duration role")
    if period:
        d = index[period]
        require(owners.get(period) is owners[key] and d["function"] == "duration" and d["adopted"]
                and d["expression"] and "derivation" not in d and unit == "count"
                and d["adopted"]["dimension"] == "time"
                and expression_components(d["expression"]) == d["adopted"]["components"]
                and set(d["adopted"]["components"]) in ({"u4"}, {"month"}),
                f"{key}: missing separate duration")
        axis, = d["adopted"]["components"]
        when = _points(index, [ref for t in d["expression"]["terms"] for ref in t["evidence"]])
        require(when and when <= cited and min(when) > max(coords)
                and any(_words(lines[a - 1])[i] == ("u4" if axis == "u4" else "iti")
                        for a, i in cited if a in {b for b, _ in when})
                and (route != "day" or d["adopted"]["components"] == {"u4": "1"}),
                f"{key}: detached duration")
    if route == "day":
        require(m["function"] == "relative_work"
                and any(i > max(coords)[1] and i in here and i + 1 in here
                        and words[i:i + 2] == ["u4", "1(disz)-sze3"] for i in range(len(words)))
                and any(words[i] in {"gurusz", "geme2", "gurusz-bi", "a2", "a2-bi", "a2-tag-a-bi"}
                        for i in here), f"{key}: missing one-day work formula")
    elif route == "slot":
        item = index[m["subject_ref"]]
        owner = owners[key]
        require(q["targets"] == [premise] and "permitted_use" in q["impact"]
                and item["type_id"] == "personnel" and item in owner["items"]
                and owner["kind"] == "detail" and owner["measurements"] == [m]
                and [k for k in owners if index[k]["subject_ref"] == item["id"]] == [key]
                and m["function"] == "amount" and ex["rule"] == "entity_count"
                and v["dimension"] == "count" and unit == "count" and value == 1
                and coords == {(n, 0)} and line_tokens(lines[n - 1])[0] == "1(disz)"
                and (n, 1) in cited & _points(index, owner["evidence"]),
                f"{key}: changed one-person roster posting")
    elif route == "share":
        require(m["function"] == "relative_work" and unit in {"ratio", "atf:a2"} and value < 1
                and first > 0 and first - 1 in here and words[first - 1] == "a2",
                f"{key}: missing independent a2 share")
    elif route == "roster":
        require(m["function"] == "relative_work" and value in {1, Fraction(1, 2), Fraction(1, 3)}
                and unit in {"ratio", "atf:disz", "atf:asz", "atf:asz%40c"}
                and index[m["subject_ref"]]["type_id"] == "personnel"
                and first in {0, 1} and (first == 0 or words[0] == "asz")
                and "(" in words[first] and len(words) > first + 1 and len(q["targets"]) >= 2,
                f"{key}: changed roster coefficient")
    elif route == "workforce":
        require(m["function"] == "relative_work" and unit in {"atf:gurusz", "atf:erin2"}
                and unit[4:] in {words[i] for i in here} and value.denominator > 1,
                f"{key}: changed fractional workforce")
    else:
        require(m["function"] == "amount" and unit == "count" and v["dimension"] == "count"
                and route in {"extent", "assignment", "class", "service"},
                f"{key}: changed personnel basis")
        if route == "class":
            require(value.denominator == 1 and any(i > first and {i, i + 1} <= here
                    and words[i:i + 2] == ["a2", "1/2(disz)"] for i in range(len(words))),
                    f"{key}: missing separate half-work class")
        if route == "service":
            require(index[m["subject_ref"]]["type_id"] == "service"
                    and any(words[i] in {"erin2", "sza3-gu4", "hun-ga2", "dab5-ba", "ug3-IL2"} for i in here),
                    f"{key}: missing assessed service class")
    return dict(record_id=key, field="/adopted/components/" + unit)


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    ids = [row[0] for step in plan for row in step["rows"]]
    require(plan and len(ids) == len(set(ids)) and len({s["claim"] for s in plan}) == len(plan),
            "missing or repeated labor panel")
    claims = []
    guarded = set()
    for step in plan:
        key = step["claim"]
        q = index[key]
        qid = "q_labor_basis_" + key
        impact = "meaning" if "meaning" in q["impact"] else "evidence_dependence"
        require(qid not in index and q in record["qualifications"] and q["support"] == "well_supported"
                and impact in q["impact"] and "alternatives" not in q and "null_reason" not in q
                and step["rows"] and step["pin"] == binding(record["document"], index, step),
                f"{key}: changed labor assessment")
        cited = _points(index, index[q["reasoning_ref"]]["evidence_refs"])
        targets = [_check(index, owners, literals, lines, cited, q, row) for row in step["rows"]]
        for (mid, _, _, _, period), target in zip(step["rows"], targets, strict=True):
            for m in [index[mid]] + ([index[period]] if period else []):
                guarded.update([m["id"], m["expression"]["id"], *(t["id"] for t in m["expression"]["terms"])])
            require(not any(t["record_id"] == mid and (target["field"] == t["field"]
                        or target["field"].startswith(t["field"] + "/"))
                        for prev in record["qualifications"] if prev["reasoning_ref"] == q["reasoning_ref"]
                        for t in prev["targets"]), f"{mid}: labor reading already visible")
        if any(row[2] == "slot" for row in step["rows"]):
            guarded.add(index[step["rows"][0][0]]["subject_ref"])
            impact = "permitted_use"
        claims.append(dict(id=qid, targets=targets, support="well_supported",
                           impact=[impact], reasoning_ref=q["reasoning_ref"]))
    for prior in record["qualifications"]:
        if prior["support"] != "well_supported" or "alternatives" in prior:
            require(all(t["record_id"] not in guarded for t in prior["targets"]),
                    "conditional labor measure or duration")
    record["qualifications"].extend(claims)
    return [dict(id=q["id"], premise=step["claim"], targets=q["targets"])
            for q, step in zip(claims, plan, strict=True)]
