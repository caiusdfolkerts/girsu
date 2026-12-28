"""Recognize reviewed one-day labour equivalents on existing worker-day vectors.

Only the measurement function changes. The unit, dimension, numeric values,
roster, period, partial memberships and any separate day or rate stay intact.
"""

from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("worker_days", key="measurement", group="rows")


# Omitted local denomination with a separately assessed contextual reading.
_ABBREVIATIONS = {
    "P114378": {28, 29, 30, 31, 32, 39},
    "P124736": {*range(49, 53), *range(60, 83), *range(85, 88), *range(90, 94),
                *range(95, 99), *range(102, 107), 109, 111, 112, 114},
    "P127824": {11, 19, 37, 55},
    "P317780": {54},
}


def binding(record, index, plan):
    keys = [step["measurement"] for step in plan["rows"]]
    selected = [[index[k], index[index[k]["subject_ref"]]] for k in keys]
    claims = [[q, index[q["reasoning_ref"]]] for q in record["qualifications"]
              if any(t["record_id"] in keys for t in q["targets"])]
    members = [e["membership"] for e in record["entries"] if e.get("membership")]
    return digest(encode([record["document"]["source_id"], selected, claims, members,
                          {k: v for k, v in plan.items() if k != "pin"}]))


def repair(record, plan, original):
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    sid = record["document"]["source_id"]
    keys = [s["measurement"] for s in plan["rows"]]
    affected = set(keys)
    require(keys and len(affected) == len(keys) and plan["reason"].strip()
            and plan["pin"] == binding(record, index, plan), "Changed labour panel")
    hosts = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    for e in record["entries"]:
        if membership := e.get("membership"):
            scope = {membership["target_measurement_ref"], *(membership["member_measurement_ids"] or [])}
            if scope & affected:
                require(scope <= affected and membership["state"] in {"complete", "partial"},
                        "Incomplete or disputed labour panel")
        for m in e.get("measurements") or ():
            require(not m.get("derivation"), "Preserve calculation context separately")
    for q in record["qualifications"]:
        for t in q["targets"]:
            if t["record_id"] in affected:
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and t["field"] != "/function", "Disputed or previously classified function")
        for option in q.get("alternatives", {}).get("options", []):
            require(all(a["target"]["record_id"] not in affected for a in option["assignments"]),
                    "Alternative labour value")
    refs, premises = [], []
    repeated = False
    for step in plan["rows"]:
        key, basis = step["measurement"], step["basis"]
        m, q = index[key], index[basis]
        item, v, expr = index[m["subject_ref"]], m["adopted"], m["expression"]
        require(key in hosts and item in (hosts[key].get("items") or [])
                and item["type_id"] in {"service", "personnel"}
                and m["function"] == "amount" and v and v["dimension"] in {"time", "relative_work"}
                and set(v["components"]) == {"worker-day"} and expr and expr["rule"] == "native_vector"
                and all(term["unit"] == "worker-day" and not term.get("deleted")
                        for term in expr["terms"])
                and expression_components(expr) == v["components"]
                and q in record["qualifications"] and q["support"] == "well_supported"
                and dict(record_id=key, field="/adopted") in q["targets"],
                f"{key}: changed labour equivalent or missing independent reading")
        ns = sorted({s["line"] for ref in m["evidence"] for s in index[ref]["spans"]})
        require(ns == step["lines"] and ns and all(s["line"] in ns for term in expr["terms"]
                for ref in term["evidence"] for s in index[ref]["spans"])
                and [" ".join(line_tokens(lines[n - 1])) for n in ns] == step["wording"],
                f"{key}: different posting or coefficient")
        phrase = " ".join(text[k] for k in m["evidence"]).translate(str.maketrans("", "", "[]<>?!#"))
        if " u4 1(disz)-sze3 " in " " + phrase + " ":
            repeated = True
        else:
            require(ns[0] in _ABBREVIATIONS.get(sid, set()), f"{key}: unreviewed contextual unit")
        refs.extend(m["evidence"])
        premises.append(basis)
    require(repeated, "Missing written one-day basis")
    editor = RecordBuilder._for_edit(record, original, namespace="worker_days")
    targets = [dict(record_id=k, field="/function") for k in keys]
    qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                         plan["reason"], list(dict.fromkeys(refs)), premise_refs=list(dict.fromkeys(premises)))
    for k in keys:
        index[k]["function"] = "relative_work"
    return [dict(id=k, prior="amount", result="relative_work", assessment=qid) for k in keys]
