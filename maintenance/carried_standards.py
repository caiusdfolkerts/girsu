"""Reattach a reviewed heading to the exact adopted standard it governs.

An existing item, quantity, or explicit account scope connects the heading to
the reading. Each ledger decision retains the native or registered identity.
"""
from fractions import Fraction

from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id, written_coefficient


def decisions():
    return decisions_for("carried_standards", key="claim")


def _points(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            if "character_start" not in sp for pos in range(sp["token_start"], sp["token_end"])}


def binding(doc, index, step):
    q = index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    refs = set(reason["evidence_refs"])
    refs.update(mark["evidence_ref"] for mark in q.get("reading_marks", []))
    readings = []
    for key, eid, *_ in step["rows"]:
        m = index[key]
        owner = index[eid]
        readings.append([m, index[m["subject_ref"]], owner["id"], owner["kind"]])
        refs.update(m["evidence"])
        for t in m["expression"]["terms"]:
            refs.update(t["evidence"])
        v = m["adopted"]
        refs.update(v.get("numerator", v).get("native_standard", {}).get("evidence", []))
    control = index.get(step["control"])
    return digest(encode([doc["source_id"], doc["source_version"], q, reason, control, step["rows"],
                          readings, [index[k] for k in sorted(refs)]]))


def _check(record, index, lines, literals, q, cited, control, row):
    key, eid, n, a, j, label = row
    e, m = index[eid], index[key]
    item = index[m["subject_ref"]]
    rate = m["function"] == "rate"
    value, expr = m["adopted"], m["expression"]
    require(e in record["entries"] and m in e["measurements"] and (rate or m["function"] == "amount")
            and value and expr and expr["rule"] == "native_vector" and "derivation" not in m,
            f"{key}: changed quantity owner or interpretation")
    v = value["numerator"] if rate else value
    path = "/adopted/numerator" if rate else "/adopted"
    terms = expr["terms"]
    coords = _points(index, [ref for t in terms for ref in t["evidence"]])
    measured = _points(index, m["evidence"])
    require(expression_components(expr) == v["components"] and coords <= measured
            and {source_line for source_line, _ in coords} == {n} and n > a >= 1
            and all(not t.get("deleted") and written_coefficient(
                " ".join(literals[ref] for ref in t["evidence"]), t["unit"]) == Fraction(t["number"])
                for t in terms), f"{key}: changed written operands")
    head = line_tokens(lines[a - 1])
    require(j >= 0 and (a, j) in cited and head[j] == label, f"{key}: missing cited standard")
    if control:
        require(dict(record_id=control["id"], field="/scope_refs" if "scope_refs" in control else "/state")
                in q["targets"] and item["type_id"] == "barley" and not rate,
                f"{key}: missing account assessment")
        if "scope_refs" in control:
            require(control["native_label"] == "metrological_standard" and eid in control["scope_refs"]
                    and control["value"] == {"code": "gur_lugal", "native_term": " ".join(head[j - 1:j + 1])}
                    and {(a, j - 1), (a, j)} <= _points(index, control["evidence"]),
                    f"{key}: unbound panel")
        else:
            require(control["state"] == "complete" and coords <= cited
                    and key in [control["target_measurement_ref"], *control["member_measurement_ids"]],
                    f"{key}: outside the cited account")
    else:
        require(any((t["record_id"] == item["id"] and t["field"] == "/type_id")
                    or (t["record_id"] == key and t["field"] in {
                        "/function", "/expression", "/adopted/components/gur"}) for t in q["targets"]),
                f"{key}: missing assessment")
    native = v.get("native_standard")
    if native:
        refs = native["evidence"]
        require(v["standard_ref"] is None and (a, j) in _points(index, refs)
                and _points(index, refs) <= cited and native_term_id(refs, literals) == native["native_term_id"],
                f"{key}: changed native designation")
        path += "/native_standard"
    else:
        require(v["standard_ref"] == "gur_lugal" and j >= 1 and head[j - 1] in {"gur", "gur]"}
                and {(a, j - 1), (a, j)} <= measured & cited and label == "lugal"
                and (head[j - 1] == "gur" or (control and "scope_refs" in control
                     and "restored gur" in index[q["reasoning_ref"]]["text"])),
                f"{key}: missing royal gur")
        path += "/standard_ref"
    result = [path]
    if label == "na4-mah-ta":
        den = value["denominator"]
        require(rate and a + 1 == n and head == [label] and (n, 0) in cited and coords <= cited
                and line_tokens(lines[n - 1])[0] == "gu2-na" and native["native_term_id"] == "atf:na4-mah-ta"
                and den == dict(components={"gu2": "1"}, dimension="mass", standard_ref=None,
                                native_standard=native) and v["dimension"] == "mass"
                and set(v["components"]) == {"ma-na", "gin2"} and value["population_ref"] is None,
                f"{key}: changed mass-per-mass basis")
        result.append("/adopted/denominator/native_standard")
    else:
        require(label == "lugal" and v["dimension"] == "capacity"
                and (not native or native["native_term_id"] in {"atf:lugal", "atf:gur%20lugal"}),
                f"{key}: unsupported royal heading")
        kind = item["type_id"]
        material = {"barley": "sze", "bread": "ninda", "flour": "nig2-ar3-ra", "unclassified": "ku6"}
        require(kind in material and any(source_line == a and i < j and head[i] == material[kind] for source_line, i in cited)
                and (kind != "unclassified" or item["native_term_id"] == "atf:ku6-bi"),
                f"{key}: changed heading material")
    related = {key, expr["id"], item["id"], *(t["id"] for t in terms)}
    for prev in record["qualifications"]:
        for t in prev["targets"]:
            require(t != dict(record_id=eid, field="/measurements"), f"{key}: existing entry assessment")
            if t["record_id"] not in related:
                continue
            field = t["field"]
            require(prev["support"] == "well_supported" and "alternatives" not in prev
                    and (t["record_id"] != key or all(
                        not ((p + "/").startswith(field + "/") or (field + "/").startswith(p + "/"))
                        for p in result)), f"{key}: prior scope or unresolved dependency")
    return [dict(record_id=key, field=p) for p in result]


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    keys = [row[0] for step in plan for row in step["rows"]]
    require(plan and len(keys) == len(set(keys)) and len({s["claim"] for s in plan}) == len(plan),
            "missing or repeated standard")
    claims = []
    for step in plan:
        key = step["claim"]
        q = index[key]
        qid = "q_standard_scope_" + key
        impact = "evidence_dependence" if "evidence_dependence" in q["impact"] else "meaning"
        require(qid not in index and q in record["qualifications"] and step["rows"]
                and q["support"] == "well_supported" and "null_reason" not in q
                and "alternatives" not in q and impact in q["impact"]
                and binding(record["document"], index, step) == step["pin"],
                f"{key}: changed standard assessment")
        cited = _points(index, index[q["reasoning_ref"]]["evidence_refs"])
        control = index[step["control"]] if step["control"] else None
        targets = [t for row in step["rows"] for t in _check(
            record, index, lines, literals, q, cited, control, row)]
        claims.append(dict(id=qid, targets=targets, support="well_supported",
                           impact=[impact], reasoning_ref=q["reasoning_ref"]))
        if q.get("reading_marks"):
            mark, = q["reading_marks"]
            require(control and control["value"]["native_term"] == "gur] lugal"
                    and mark["condition"] == "restored" and all(
                        (a, j - 1) in _points(index, [mark["evidence_ref"]]) for _, _, _, a, j, _ in step["rows"]),
                    f"{key}: changed restoration")
            claims[-1]["reading_marks"] = [mark.copy()]
    record["qualifications"].extend(claims)
    return [dict(id=q["id"], premise=step["claim"], targets=q["targets"])
            for step, q in zip(plan, claims, strict=True)]
