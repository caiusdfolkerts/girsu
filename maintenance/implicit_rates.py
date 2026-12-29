"""Keep a disputed distributive reading with its single proposed interpretation."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("implicit_rates", key="measure")


def binding(doc, index, step):
    m, q = index[step["measure"]], index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    refs = set(m["evidence"] + reason["evidence_refs"])
    for term in m["expression"]["terms"]:
        refs.update(term["evidence"])
    for mark in q.get("reading_marks", []):
        refs.add(mark["evidence_ref"])
    operands = [index[t["record_id"]] for t in q["targets"] if t["record_id"] != m["id"]]
    return digest(encode([doc["source_id"], doc["source_version"], m, q, reason, operands,
                          [index[k] for k in sorted(refs)], {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, index, lines, step):
    key, qid = step["measure"], step["claim"]
    m, q = index[key], index[qid]
    expr = m["expression"]
    require(m["function"] == "rate" and m["adopted"] is None and expr and expr["terms"]
            and any(m in (e.get("measurements") or []) for e in record["entries"])
            and not any(t["record_id"] == key and t["field"] == "/function"
                        for prior in record["qualifications"] for t in prior["targets"]),
            f"{key}: changed or assessed function")
    branch = q.get("alternatives", {})
    require(q in record["qualifications"] and q["support"] == "ambiguous"
            and q.get("null_reason") == "unresolved" and "meaning" in q["impact"]
            and branch.get("exhaustive") is False and len(branch["options"]) == 1,
            f"{qid}: expected a single open proposal")
    option = branch["options"][0]
    # An unreadable exposure can have a null target without a proposed value.
    assigned = [a["target"] for a in option["assignments"]]
    require(option["id"] == step["option"] and assigned and assigned == q["targets"][:len(assigned)],
            f"{qid}: changed candidate scope")
    refs = index[q["reasoning_ref"]]["evidence_refs"]
    anchors = {s["line"] for ref in refs for s in index[ref]["spans"]}
    ns = {s["line"] for ref in m["evidence"] for s in index[ref]["spans"]}
    require(ns and ns <= anchors and sorted(ns) == [n for n, _ in step["lines"]]
            and all(line_tokens(lines[n - 1]) == words and all("-ta" not in w for w in words)
                    for n, words in step["lines"]), f"{key}: changed distributive evidence")
    terms = expr["terms"]
    values = {(a["target"]["record_id"], a["target"]["field"]): a["value"]
              for a in option["assignments"]}
    words = step["lines"][0][1]
    if step["basis"] == "queried_allowance":
        # The existing proposal specifies the operands only. No complete rate is supplied.
        require(len(terms) == 1 and terms[0]["number"] is terms[0]["unit"] is None
                and values == {(terms[0]["id"], "/number"): "3", (terms[0]["id"], "/unit"): "ban2"}
                and words[-1] in {"3(ban2)?", "[3(ban2)?]"}
                and any(t in {"geme2", "dumu"} for t in words), f"{key}: different allowance")
    else:
        rate = values.get((key, "/adopted"))
        require(rate and rate["population_ref"] in index and rate["numerator"]["dimension"] == "capacity",
                f"{key}: detached rate proposal")
        if step["basis"] == "interval":
            require(rate["denominator"]["components"] == {"u4": "1"}
                    and rate["time_basis_ref"] in index and any("u4" in row for _, row in step["lines"]),
                    f"{key}: missing period")
        elif step["basis"] == "child":
            require(words == ["szunigin", "2(disz)", "1(ban2)", "dumu"]
                    and rate["denominator"]["components"] == {"count": "1"}
                    and rate["numerator"]["components"] == {"ban2": "1"}, f"{key}: changed recap")
        else:
            prefix, bracket, tail = " ".join(words).partition("[")
            require(step["basis"] == "supplied" and len(terms) == 1 and terms[0]["number"] is None
                    and rate["denominator"]["components"] == {"count": "1"}
                    and rate["numerator"]["components"] == {"sila3": values.get((terms[0]["id"], "/number"))}
                    and bracket and "]" in tail and not {"udu", "gu4"}.intersection(prefix.split()),
                    f"{key}: changed supplied clause")
    require(step["pin"] == binding(record["document"], index, step), f"{key}: changed conditional reading")
    return m, q, option


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    index = local_index(record)
    require(plan and all(len({p[key] for p in plan}) == len(plan) for key in ("measure", "claim")),
            "empty or duplicate conditional rate")
    checked = [_check(record, index, lines, step) for step in plan]
    edits = []
    for m, q, option in checked:
        target = dict(record_id=m["id"], field="/function")
        q["targets"].append(target)
        option["assignments"].append(dict(target=target.copy(), value=m["function"]))
        m["function"] = None
        edits.append(dict(measure=m["id"], claim=q["id"], option=option["id"]))
    return edits
