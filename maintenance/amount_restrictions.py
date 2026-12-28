"""Expose assessed restrictions on combining written amounts at the values.

The original assessment enumerates measurements by /function. Reuse its
reason for permitted use alone. No new membership or overlap pair is inferred.
"""
from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("amount_restrictions", key="claim")


def binding(doc, index, step):
    claim = index[step["claim"]]
    reason = index[claim["reasoning_ref"]]
    objects = []
    for t in claim["targets"]:
        m = index[t["record_id"]]
        objects.append([m["id"], m["function"], m["adopted"], m.get("expression")])
    return digest(encode([doc["source_id"], doc["source_version"], claim, reason,
                          [index[k] for k in reason["evidence_refs"]], objects,
                          step["marker"], step["amounts"]]))


def _check(record, index, lines, step):
    key = step["claim"]
    q = index[key]
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and "permitted_use" in q["impact"] and "null_reason" not in q
            and "alternatives" not in q and all(t["field"] == "/function" for t in q["targets"]),
            f"{key}: expected an assessed numerical restriction")
    reason = index[q["reasoning_ref"]]
    require(step["assessment"] == reason["text"] and step["assessment"].strip()
            and step["pin"] == binding(record["document"], index, step),
            f"{key}: changed basis or assessment")
    anchor, n, pos, token = step["marker"]
    require(anchor in reason["evidence_refs"] and n >= 1 and pos >= 0
            and any(s["line"] == n and "character_start" not in s
                    and s["token_start"] <= pos < s["token_end"] for s in index[anchor]["spans"])
            and line_tokens(lines[n - 1])[pos] == token
            and token.translate(str.maketrans("", "", "[]<>#!?")) in {
                "szunigin", "szu-nigin2", "szunigin2", "szu-nigin", "sze-bi", "zi-ga",
                "sza3-bi-ta", "sza3-ba", "la2-ia3", "diri"},
            f"{key}: expected the cited account marker")
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    ids = [t["record_id"] for t in q["targets"]]
    require(len(ids) == len(set(ids)) and set(ids) <= owners.keys(),
            f"{key}: duplicate or detached measurement")
    amounts = [k for k in ids if index[k]["function"] == "amount" and index[k]["adopted"]
               and index[k].get("expression") and "derivation" not in index[k]]
    require(amounts == step["amounts"] and len(amounts) > 1
            and len({owners[k]["part_id"] for k in amounts}) == 1
            and len({owners[k]["id"] for k in amounts}) > 1,
            f"{key}: changed amount panel")
    for k in amounts:
        m = index[k]
        require(expression_components(m["expression"]) == m["adopted"]["components"]
                and any(not term.get("deleted") and term["evidence"]
                        for term in m["expression"]["terms"]), f"{k}: changed written value")
    keys = set(amounts)
    for prior in record["qualifications"]:
        for target in prior["targets"]:
            if target["record_id"] not in keys:
                continue
            field = target["field"]
            if field in {"/function", "/adopted", "/adopted/components"} or field.startswith("/adopted/components/"):
                require(prior["support"] == "well_supported" and "alternatives" not in prior,
                        f"{key}: disputed numerical function or magnitude")
                require(field == "/function" or prior["reasoning_ref"] != reason["id"],
                        f"{key}: restriction already exposed")
    qid = "q_amount_scope_" + key
    require(qid not in index, f"{key}: occupied claim ID")
    return dict(id=qid, support="well_supported", reasoning_ref=reason["id"],
                impact=["permitted_use"], targets=[dict(record_id=k, field="/adopted/components")
                                                  for k in amounts])


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({p["claim"] for p in plan}),
            "empty or duplicate restriction")
    claims = [_check(record, index, lines, step) for step in plan]
    record["qualifications"].extend(claims)
    return [dict(id=q["id"], premise=p["claim"], measurements=p["amounts"])
            for p, q in zip(plan, claims, strict=True)]
