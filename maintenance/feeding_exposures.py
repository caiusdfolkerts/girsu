"""Restrict a written feed basis and its matching rate population together."""
from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("feeding_exposures", key="reason")


def _points(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            if "character_start" not in sp for pos in range(sp["token_start"], sp["token_end"])}


def binding(doc, index, step):
    reason = index[step["reason"]]
    data = [[index[q], index[m], index[r], index[index[m]["subject_ref"]]]
            for q, m, r, _ in step["rows"]]
    return digest(encode([doc["source_id"], doc["source_version"], reason,
                          [index[k] for k in reason["evidence_refs"]], step["rows"], data]))


def _check(record, index, lines, step):
    key, rows = step["reason"], step["rows"]
    reason = index[key]
    require(rows and all(len({row[i] for row in rows}) == len(rows) for i in range(3))
            and reason["text"] == step["assessment"] and step["assessment"].strip()
            and step["pin"] == binding(record["document"], index, step),
            f"{key}: changed exposure assessment")
    cited = _points(index, reason["evidence_refs"])
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    targets = []
    for qid, mid, rid, n in rows:
        q, m, rate = index[qid], index[mid], index[rid]
        pop = m["subject_ref"]
        entry = owners[mid]
        require(q in record["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q and "permitted_use" in q["impact"]
                and q["reasoning_ref"] == key and len(q["targets"]) == 1
                and q["targets"][0]["record_id"] == mid
                and q["targets"][0]["field"] in {"/subject_ref", "/function"},
                f"{mid}: missing basis")
        require(pop and owners[rid] is entry and index[pop] in entry["items"]
                and index[pop]["type_id"] in {"sheep", "goat", "lamb", "ox"}
                and m["function"] == "amount" and m["adopted"] and "derivation" not in m
                and m["expression"]["rule"] == "entity_count" and m["adopted"]["dimension"] == "count"
                and expression_components(m["expression"]) == m["adopted"]["components"]
                and rate["function"] == "rate" and rate["adopted"] and "derivation" not in rate,
                f"{mid}: changed feed panel")
        v = rate["adopted"]
        require(v["population_ref"] == pop and v["denominator"] == dict(
                    dimension="count", components={"count": "1"}, standard_ref=None)
                and v["numerator"]["dimension"] == "capacity"
                and set(v["numerator"]["components"]) in ({"sila3"}, {"ban2"})
                and expression_components(rate["expression"]) == v["numerator"]["components"],
                f"{rid}: changed allowance or population")
        def terms(amount):
            return _points(index, [ref for t in amount["expression"]["terms"]
                                   if not t.get("deleted") for ref in t["evidence"]])
        first, name, second = terms(m), _points(index, index[pop]["designation"]), terms(rate)
        tokens = line_tokens(lines[n - 1])
        require(first and name and second and max(first) < min(name) and max(name) < min(second)
                and {a for a, _ in first | name | second} == {n}
                and (first | name) <= cited and second <= _points(index, rate["evidence"])
                and any(tokens[i].translate(str.maketrans("", "", "[]#!?<>")) in
                        {"udu", "ab2", "gu4", "sila4", "masz2"} for _, i in name),
                f"{mid}: detached written basis")
        targets.extend([dict(record_id=mid, field="/adopted/components/count"),
                        dict(record_id=rid, field="/adopted/population_ref")])
    ids = {t["record_id"] for t in targets}
    for q in record["qualifications"]:
        if q["support"] != "well_supported" or "alternatives" in q:
            require(all(t["record_id"] not in ids for t in q["targets"]),
                    f"{key}: disputed amount or rate")
    claim = "q_feed_basis_" + key
    require(claim not in index, f"{key}: occupied claim ID")
    return dict(id=claim, targets=targets, reasoning_ref=key,
                support="well_supported", impact=["permitted_use"])


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({p["reason"] for p in plan}), "empty or duplicate restriction")
    checked = [_check(record, index, lines, step) for step in plan]
    record["qualifications"].extend(checked)
    return [dict(id=q["id"], premise=step["rows"][0][0], premises=[row[0] for row in step["rows"]])
            for q, step in zip(checked, plan, strict=True)]
