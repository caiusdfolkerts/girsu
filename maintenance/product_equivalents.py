"""Surface an existing joint restriction at all written amounts it discusses."""
from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("product_equivalents", key="claim")


def _sites(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            for pos in range(sp["token_start"], sp["token_end"])}


def binding(doc, index, step):
    source = index[step["claim"]]
    note = index[source["reasoning_ref"]]
    measures = [index[k] for k in step["amounts"]]
    refs = set(note["evidence_refs"])
    for m in measures:
        for term in m["expression"]["terms"]:
            refs.update(term["evidence"])
    return digest(encode([doc["source_id"], doc["source_version"], source, note,
                          [index[t["record_id"]] for t in source["targets"]],
                          [index[x] for x in sorted(refs)], measures,
                          [index[m["subject_ref"]] for m in measures]]))


def _check(record, index, lines, step):
    key, ids = step["claim"], step["amounts"]
    qid = "q_product_use_" + key
    q = index[key]
    require(qid not in index and q in record["qualifications"]
            and q["support"] == "well_supported" and not {"alternatives", "null_reason"} & q.keys()
            and {"evidence_dependence", "permitted_use"} & set(q["impact"]),
            f"{key}: changed or repeated assessment")
    reason = index[q["reasoning_ref"]]
    sites = _sites(index, reason["evidence_refs"])
    text = reason["text"].lower()
    parts = {}
    for entry in record["entries"]:
        for m in entry.get("measurements") or ():
            if m["function"] != "amount" or not m.get("expression"):
                continue
            terms = [t for t in m["expression"]["terms"] if not t.get("deleted")]
            points = _sites(index, [ref for t in terms for ref in t["evidence"]])
            if points & sites:
                require(points <= sites and m["adopted"] and "derivation" not in m
                        and expression_components(m["expression"]) == m["adopted"]["components"],
                        f"{key}: incomplete or changed operands")
                parts[m["id"]] = points
    require(len(ids) >= 2 and set(ids) == parts.keys()
            and all(max(parts[a]) < min(parts[b]) for a, b in zip(ids, ids[1:]))
            and binding(record["document"], index, step) == step["pin"],
            f"{key}: changed written amounts, premise or source")
    measures = [index[i] for i in ids]
    items = [index[m["subject_ref"]] for m in measures]
    axes = [(i["type_id"], m["adopted"]["dimension"]) for i, m in zip(items, measures)]
    if "nonadditive disposition" in text:
        marker = "sza3-bi-ta"
        require(len(ids) == 2 and axes[0] == axes[1] and axes[0][1] == "capacity"
                and measures[0]["adopted"]["components"] == measures[1]["adopted"]["components"]
                and items[0]["native_term_id"] == items[1]["native_term_id"].removesuffix("%23"),
                f"{key}: different stock or disposition")
    elif "ku3-bi" in text:
        marker = "ku3-bi"
        require(any(term in text for term in ("countervalue", "counterpart", "valuation pair"))
                and axes[-1] == ("silver", "mass")
                and all(a in {("ox", "count"), ("unclassified", "count"), ("unclassified", "mass")}
                        for a in axes[:-1]), f"{key}: wrong valuation")
    else:
        marker = "sze-bi"
        require("equivalent" in text and axes[-1] == ("barley", "capacity")
                and all(a != "barley" and d in {"capacity", "count"} for a, d in axes[:-1]),
                f"{key}: expected a product and grain assessment")
    require(marker in text and any(max(parts[ids[-2]]) < (n, j) < min(parts[ids[-1]])
                                   and line_tokens(lines[n - 1])[j] == marker for n, j in sites),
            f"{key}: missing intervening caption")
    for prior in record["qualifications"]:
        for target in prior["targets"]:
            if target["record_id"] not in parts:
                continue
            field = target["field"]
            require(prior["support"] == "well_supported" and "alternatives" not in prior
                    and not ((field == "/adopted" or field.startswith("/adopted/components"))
                             and prior["reasoning_ref"] == reason["id"]),
                    f"{key}: disputed or previously qualified amount")
    return dict(id=qid, support="well_supported", reasoning_ref=reason["id"],
                impact=["permitted_use"],
                targets=[dict(record_id=k, field="/adopted/components") for k in ids])


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    amounts = [m for step in plan for m in step["amounts"]]
    require(plan and len({step["claim"] for step in plan}) == len(plan)
            and len(amounts) == len(set(amounts)), "missing or repeated product assessment")
    claims = [_check(record, index, lines, step) for step in plan]
    record["qualifications"].extend(claims)
    return [dict(id=q["id"], premise=p["claim"], amounts=p["amounts"])
            for p, q in zip(plan, claims, strict=True)]
