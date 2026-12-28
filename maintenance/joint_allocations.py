"""Expose the joint basis of reviewed two-party postings, without dividing them.

Each decision pins an existing assessment of the shared quantity. The
conjunction checks its location, never establishes an allocation on its own.
"""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("joint_allocations", key="entry")


def _positions(index, refs):
    return {(sp["line"], pos) for key in refs for sp in index[key]["spans"]
            for pos in range(sp["token_start"], sp["token_end"])}


def binding(doc, index, step):
    row = index[step["entry"]]
    claims = [index[k] for k in step["claims"]]
    objects = [*claims, *(index[q["reasoning_ref"]] for q in claims),
               *(index[index[k]["ref"]] for k in step["links"])]
    refs = {ref for obj in objects for ref in obj.get("evidence_refs", obj.get("evidence", []))}
    for key in step["links"]:
        refs.update(index[key]["evidence"])
    for m in row["measurements"]:
        refs.update(m["evidence"])
        for term in m["expression"]["terms"]:
            refs.update(term["evidence"])
    return digest(encode([doc["source_id"], doc["source_version"],
                          {k: v for k, v in step.items() if k != "pin"},
                          objects, [index[k] for k in sorted(refs)],
                          row["measurements"], row.get("group_members"),
                          [index[k] for k in step["links"]]]))


def _check(record, index, lines, step):
    key, role = step["entry"], step["role"]
    row = index[key]
    require(row in record["entries"] and row["kind"] in {"detail", "group"}
            and "allocation_basis" not in row and "membership" not in row
            and role in {"beneficiary", "recipient"} and step["claims"]
            and step["pin"] == binding(record["document"], index, step),
            f"{key}: changed posting or assessment")
    links = [p for p in row["participants"] if p["role"] in {"beneficiary", "recipient"}]
    require(len(links) == 2 and [p["id"] for p in links] == step["links"]
            and all(p["role"] == role and p["ref"] for p in links),
            f"{key}: expected one pair in the same role")
    actors = [index[p["ref"]] for p in links]
    parties = {o["id"] for o in actors}
    require(len(parties) == 2 and all(o in record["mentions"] and o["literal"]
            and o["part_id"] == row["part_id"] for o in actors)
            and all(_positions(index, p["evidence"]) & _positions(index, o["evidence"])
                    for p, o in zip(links, actors, strict=True))
            and ("group_members" not in row or set(row["group_members"]) == parties),
            f"{key}: changed party or group")
    first, second = sorted((_positions(index, o["evidence"]) for o in actors), key=min)
    n, pos = step["conjunction"]
    require(max(first) < (n, pos) < min(second) and n >= 1 and pos >= 0
            and line_tokens(lines[n - 1])[pos] == "u3", f"{key}: detached conjunction")
    claims = [index[k] for k in step["claims"]]
    require(all(q in record["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q for q in claims), f"{key}: disputed reading")
    reasons = [index[q["reasoning_ref"]] for q in claims]
    refs = list(dict.fromkeys(ref for y in reasons for ref in y["evidence_refs"]))
    support = _positions(index, refs)
    require((first | second | {(n, pos)}) <= support and step["assessment"]
            and step["assessment"] == reasons[0]["text"], f"{key}: detached assessment")
    amounts = [m for m in row["measurements"] if m["function"] == "amount"]
    require(amounts and [m["id"] for m in amounts] == step["amounts"]
            and all("derivation" not in m and (m["function"] in {"amount", "duration"}
                    or (m["function"] is None and m["adopted"] is None
                        and {t["unit"] for t in m["expression"]["terms"]} == {"u4"}
                        and any(q["support"] == "unresolved" and "alternatives" not in q
                                and dict(record_id=m["id"], field="/function") in q["targets"]
                                for q in record["qualifications"])))
                    for m in row["measurements"]), f"{key}: different measurement basis")
    items = {it["id"] for it in row["items"]}
    for m in amounts:
        terms = m["expression"]["terms"]
        require(m["subject_ref"] in items and terms and all(
            (t["number"] is not None or m["adopted"] is None) and not t.get("deleted")
            and _positions(index, t["evidence"]) <= support for t in terms),
            f"{key}: detached written quantity")
        if m["adopted"] is None:
            holds = [q for q in record["qualifications"]
                     if dict(record_id=m["id"], field="/adopted") in q["targets"]
                     and q["support"] != "well_supported"]
            require(len(holds) == 1 and any(
                dict(record_id=t["id"], field=path) in holds[0]["targets"]
                for t in terms for path in ("/unit", "/number") if t[path[1:]] is None),
                f"{key}: expected a missing number or unit only")
    protected = {key, *step["links"], *step["amounts"], *parties}
    for rel in record["relations"]:
        if rel["type"] == "repeated_representation":
            require(protected.isdisjoint(rel["members"]), f"{key}: repeated representation")
    for q in record["qualifications"]:
        for target in q["targets"]:
            obj, path = target["record_id"], target["field"]
            if obj not in protected or path in {"/search_form", "/adopted/dimension"}:
                continue
            require((q["support"] == "well_supported" and "alternatives" not in q)
                    or (obj in parties and path == "/kind" and index[obj]["kind"] is None
                        and q.get("null_reason") == "unresolved" and "alternatives" not in q)
                    or (obj in step["amounts"] and path == "/adopted"
                        and index[obj]["adopted"] is None
                        and q.get("null_reason") in {"unreadable", "not_written", "unresolved"}
                        and "alternatives" not in q),
                    f"{key}: contested allocation")
    qid = "q_joint_" + key
    require(qid not in index, f"{key}: occupied claim ID")
    # Retain one explanatory authority wherever the shared reason cites the
    # pair and quantity. A supplemental assessment requires both premises.
    rid, extra = reasons[0]["id"], None
    if len(reasons) > 1:
        rid = "reason_joint_" + key
        require(rid not in index and len(reasons) == 2 and step["reason"].strip(),
                f"{key}: changed joint premises")
        extra = dict(id=rid, evidence_refs=refs, premise_refs=[y["id"] for y in reasons],
                     text=step["reason"])
    return row, dict(id=qid, targets=[dict(record_id=key, field="/allocation_basis")],
                     support="well_supported", reasoning_ref=rid,
                     impact=["meaning", "evidence_dependence", "permitted_use"]), extra


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({p["entry"] for p in plan}), "empty or duplicate posting")
    ready = [_check(record, index, lines, step) for step in plan]
    edits = []
    for row, claim, reason in ready:
        row["allocation_basis"] = "joint"
        record["qualifications"].append(claim)
        if reason:
            record["reasoning"].append(reason)
        edits.append(dict(id=row["id"], field="/allocation_basis", prior_present=False,
                          result="joint", qualification=claim["id"], added_reason=reason and reason["id"]))
    return edits
