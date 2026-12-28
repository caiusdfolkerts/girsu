"""Type already scoped partitive balances without supplying arithmetic operands."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("partitive_balances", key="balance")


def binding(r, p):
    ix = local_index(r)
    keys = [p["base"], p["balance"], p["link"], *p["refs"], *p["grounds"]]
    keys.extend(ix[k]["reasoning_ref"] for k in p["grounds"])
    return digest(encode([r["document"]["source_id"], r["document"]["source_version"],
                          [ix[k] for k in keys], {k: v for k, v in p.items() if k != "binding"}]))


def _check(r, p, ix, lines, entries, literals):
    a, b = p["base"], p["balance"]
    link, refs, cue = ix[p["link"]], p["refs"], p["cue"]
    require(a != b and {a, b} <= entries and ix[b]["kind"] == "balance"
            and ix[a]["kind"] in {"total", "subtotal", "detail", "balance"}
            and ix[a]["part_id"] == ix[b]["part_id"] and p["text"].strip()
            and binding(r, p) == p["binding"], f"{b}: changed endpoints")
    require(link in r["relations"] and link["type"] == "unclassified"
            and "sza3-bi-ta" in link["native_label"].split()
            and {a, b} <= {link.get("subject_id"), *(link.get("scope_refs") or ())}
            and set(link["evidence"]) <= set(refs) <= literals.keys()
            and "sza3-bi-ta" in line_tokens(lines[cue - 1])
            and any(sp["line"] == cue for k in link["evidence"] for sp in ix[k]["spans"]),
            f"{b}: missing partitive connection")
    require(p["grounds"] and all(ix[k] in r["qualifications"] and ix[k]["support"] == "well_supported"
            for k in p["grounds"]), f"{b}: changed assessment")
    for e, n in zip((ix[a], ix[b]), p["lines"], strict=True):
        m, = e["measurements"]
        require(m["function"] == "amount" and (m["adopted"] is None or
                m["adopted"]["dimension"] == "capacity")
                and ix[m["subject_ref"]]["type_id"] == p["material"]
                and set(m["evidence"]) <= set(refs)
                and min(z["line"] for t in m["expression"]["terms"] for k in t["evidence"]
                        for z in ix[k]["spans"]) == n, f"{b}: changed magnitude or class")
    start, end = p["lines"]
    require(start <= cue < end and p["marker"] in {"la2-ia3", "diri"}
            and line_tokens(lines[end - 1])[0] == p["marker"]
            and any(p["marker"] in literals[k].split() and ix[k]["spans"][0]["line"] == end
                    for k in refs), f"{b}: changed balance marker")
    if ix[a]["kind"] == "balance":
        require(start + 1 == cue and line_tokens(lines[start - 1])[0] == "la2-ia3",
                f"{b}: missing immediate carry")


def repair(record, plan, original):
    ix = local_index(record)
    literals, lines = _witness(record["document"], original)
    entries = {e["id"] for e in record["entries"]}
    covered = {z["subject_id"] for z in record["relations"] if z["type"] == "balance_of"}
    keys = {p["balance"] for p in plan}
    require(plan and len(keys) == len(plan) and not keys & covered, "competing balances")
    require(not any(prefix + k in ix for k in keys for prefix in ("part_bal_", "q_bal_", "why_bal_")),
            "occupied balance ID")
    for p in plan:
        _check(record, p, ix, lines, entries, literals)
    edits = []
    for p in plan:
        a, b = p["base"], p["balance"]
        rid, qid, why = "part_bal_" + b, "q_bal_" + b, "why_bal_" + b
        targets = [dict(record_id=rid, field=f) for f in ("/subject_id", "/object_id")]
        for k in (a, b):
            m, = ix[k]["measurements"]
            targets.append(dict(record_id=m["id"], field="/adopted" if m["adopted"] else "/expression"))
        record["relations"].append(dict(id=rid, type="balance_of", subject_id=b,
            object_id=a, evidence=list(p["refs"])))
        record["qualifications"].append(dict(id=qid, targets=targets, support="well_supported",
            impact=["meaning", "permitted_use"], reasoning_ref=why))
        record["reasoning"].append(dict(id=why, text=p["text"], evidence_refs=list(p["refs"]),
            premise_refs=[ix[k]["reasoning_ref"] for k in p["grounds"]]))
        edits.append(dict(id=b, base=a, added=[rid, qid, why]))
    return edits
