"""Recover a reviewed basis at a rate's denominator.

The local assessment on the rate function names its denominator. A separate
cited comparator can license an elided distributive or a shared silver basis.
"""
from fractions import Fraction
from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, written_coefficient


def decisions():
    return decisions_for("rate_denominators", key="claim")


def _points(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            if "character_start" not in sp for pos in range(sp["token_start"], sp["token_end"])}


def binding(doc, index, step):
    q = index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    refs = set(reason["evidence_refs"])
    readings = []
    for key, *_ in step["rows"]:
        m = index[key]
        readings.append(m)
        pop = m["adopted"]["population_ref"]
        if pop:
            obj = index[pop]
            readings.append([pop, obj.get("type_id"), obj.get("kind"), obj.get("designation")])
        refs.update(m["evidence"])
        for t in m["expression"]["terms"]:
            refs.update(t["evidence"])
    return digest(encode([doc["source_id"], doc["source_version"], q, reason, step["rows"],
                          readings, [index[k] for k in sorted(refs)]]))


def _plain(token):
    return token.translate(str.maketrans("", "", "[]#!?<>*"))


def _check(index, owners, lines, literals, q, cited, row):
    key, unit, n, a, j, marker = row
    m = index[key]
    v, expr = m["adopted"], m["expression"]
    require(key in owners and m["function"] == "rate" and v and expr and "derivation" not in m
            and dict(record_id=key, field="/function") in q["targets"]
            and expression_components(expr) == v["numerator"]["components"],
            f"{key}: changed rate")
    axes = {"bur3": "area", "sar": "area", "atf:ninda": "length",
            "gin2": "mass", "count": "count", "atf:dusu": "count",
            "atf:gurdub": "count", "u4": "time"}
    den = v["denominator"]
    require(unit in axes and den["dimension"] == axes[unit] and den["components"] == {unit: "1"}
            and not den["standard_ref"] and "native_standard" not in den,
            f"{key}: changed basis")
    terms = expr["terms"]
    coords = _points(index, [ref for t in terms for ref in t["evidence"]])
    require(n >= 1 and coords and {source_line for source_line, _ in coords} == {n}
            and coords <= cited and coords <= _points(index, m["evidence"])
            and all(not t.get("deleted") and written_coefficient(
                " ".join(literals[ref] for ref in t["evidence"]), t["unit"]) == Fraction(t["number"])
                for t in terms), f"{key}: missing cited rate operand")
    words = line_tokens(lines[a - 1])
    require(a >= 1 and j >= 0 and (a, j) in cited and words[j] == marker,
            f"{key}: missing cited comparator")
    pop = v["population_ref"]
    item = index.get(pop, {})
    if unit == "gin2":
        require(j >= 2 and words[j - 2:j + 1] == ["ku3", "1(disz)", "gin2-a"]
                and {(a, j - 1), (a, j - 2)} <= cited and item.get("type_id") == "silver",
                f"{key}: missing silver basis")
    elif unit == "u4":
        require(j >= 1 and words[j - 1:j + 3] == ["u4", "1(disz)-kam", "u4", "8(disz)-sze3"]
                and {(a, j - 1), (a, j + 1), (a, j + 2)} <= cited and item.get("kind") == "group",
                f"{key}: distinguish day from assignment period")
    else:
        require(pop and (_plain(marker).endswith("-ta") or _plain(marker) == "ta"),
                f"{key}: missing distributive")
        local = {_plain(line_tokens(lines[n - 1])[i]) for source_line, i in cited if source_line == n}
        if unit in {"sar", "bur3"}:
            require(item.get("type_id") == "land" and ("GAN2" if unit == "bur3" else "sar") in local,
                    f"{key}: missing area basis")
        elif unit != "count":
            require(unit[4:] in local, f"{key}: missing local denomination")
        else:
            require(item.get("type_id") in {"personnel", "textile", "sheep", "goat", "lamb", "ox", "unclassified"}
                    and item in (owners[key].get("items") or [])
                    and (any(b["subject_ref"] == pop and b["function"] == "amount"
                             and any(source_line == n for source_line, i in _points(index, b["evidence"]))
                             for b in owners[key]["measurements"])
                         or any(source_line == n for source_line, i in _points(index, item.get("designation") or ()) & cited)),
                    f"{key}: unbound population")
    return dict(record_id=key, field="/adopted/denominator/components/" + unit)


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    keys = [row[0] for step in plan for row in step["rows"]]
    require(plan and len(keys) == len(set(keys)) and len({s["claim"] for s in plan}) == len(plan),
            "missing or repeated rate basis")
    claims = []
    for step in plan:
        key = step["claim"]
        q = index[key]
        qid = "q_rate_basis_" + key
        impact = "meaning" if "meaning" in q["impact"] else "evidence_dependence"
        require(qid not in index and q in record["qualifications"] and step["rows"]
                and q["support"] == "well_supported" and "null_reason" not in q
                and "alternatives" not in q and impact in q["impact"]
                and binding(record["document"], index, step) == step["pin"],
                f"{key}: changed rate interpretation")
        cited = _points(index, index[q["reasoning_ref"]]["evidence_refs"])
        targets = [_check(index, owners, lines, literals, q, cited, row) for row in step["rows"]]
        claims.append(dict(id=qid, targets=targets, support="well_supported",
                           impact=[impact], reasoning_ref=q["reasoning_ref"]))
    for prev in record["qualifications"]:
        for t in prev["targets"]:
            if t["record_id"] not in keys:
                continue
            field = t["field"]
            require(field != "/adopted" and not field.startswith("/adopted/denominator")
                    and "alternatives" not in prev
                    and (prev["support"] == "well_supported" or field == "/adopted/numerator/dimension"),
                    "existing or conditional rate basis")
    record["qualifications"].extend(claims)
    return [dict(id=q["id"], premise=step["claim"], targets=q["targets"])
            for step, q in zip(plan, claims, strict=True)]
