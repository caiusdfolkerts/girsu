"""Bind assessed native valuation clauses to their individual posting bases."""
from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("value_pairs", key="value", group="rows")


def binding(record, rows):
    return digest(encode([record, rows]))


_AXES = {
    "sze-bi": [("silver", "mass"), ("barley", "capacity")],
    "ku3-bi": [("barley", "capacity"), ("silver", "mass")],
    "gu4-bi": [("unclassified", "mass"), ("unclassified", "count")],
}


def _verify(record, ix, literal, lines, step):
    base, value, rid = step["base"], step["value"], step["relation"]
    label = step["label"]
    require(label in _AXES and base != value and ix[base]["part_id"] == ix[value]["part_id"]
            and step["reason"].strip(), "different account or unknown valuation")
    ids = step["amounts"]
    ns = step["lines"]
    require(len(ids) == len(ns) == 2 and ids[0] != ids[1] and ns[0] <= ns[1],
            "invalid posting pair")
    anchor = step["anchor"]
    span, = ix[anchor]["spans"]
    pos = span["token_start"]
    phrase = literal[anchor].split()
    require(phrase[0] == label and span == dict(line=ns[1], token_start=pos, token_end=pos + len(phrase))
            and line_tokens(lines[ns[1] - 1])[pos:pos + len(phrase)] == phrase, "changed valuation word")
    refs = step["evidence"]
    require(all(k in literal for k in refs) and len(set(refs)) == len(refs)
            and all(any(ix[k]["spans"] == [dict(line=n, token_start=0,
                    token_end=len(line_tokens(lines[n - 1])))] for k in refs) for n in ns),
            "missing full posting evidence")
    for j, key in enumerate(ids):
        m, host = ix[key], ix[(base, value)[j]]
        require(host in record["entries"] and m in host["measurements"]
                and m["function"] == "amount" and m["adopted"] and m["expression"]
                and "derivation" not in m
                and expression_components(m["expression"]) == m["adopted"]["components"]
                and (ix[m["subject_ref"]]["type_id"], m["adopted"]["dimension"]) == _AXES[label][j],
                "different posting, value or axis")
        points = [(p["line"], p["token_start"]) for term in m["expression"]["terms"]
                  for ref in term["evidence"] for p in ix[ref]["spans"]]
        require({n for n, _ in points} == {ns[j]} and
                (min(points) >= (ns[1], pos) if j else max(points) < (ns[1], pos)),
                "wrong side of valuation word")
    if label == "gu4-bi":
        require(set(ix[ids[1]]["adopted"]["components"]) == {"atf:gu4-bi"}
                and any("siki" in literal[k].split() for k in refs), "expected wool assessment")
    require(step["claims"] and all(ix[k] in record["qualifications"]
            and ix[k]["support"] == "well_supported" and "alternatives" not in ix[k]
            for k in step["claims"]) and any(set(ns) <= {
                p["line"] for ref in ix[ix[k]["reasoning_ref"]]["evidence_refs"]
                for p in ix[ref]["spans"]} for k in step["claims"]), "changed valuation assessment")
    for q in record["qualifications"]:
        for target in q["targets"]:
            key = target["record_id"]
            require(not (key == rid and target["field"] == "/scope_refs")
                    and (key not in ids or q["support"] == "well_supported"),
                    "prior scope assessment or disputed amount")
    peers = [r for r in record["relations"] if r.get("subject_id") == value
             and label in (r.get("native_label") or "").split()]
    # A separately assessed cross-section recap can coexist with the local
    # value reference. Its own scope, including any hold, must survive.
    if step.get("recap"):
        z = ix[step["recap"]]
        require(z in peers and z.get("scope_refs") and base not in z["scope_refs"]
                and z["native_label"] != label and any(q["support"] == "ambiguous"
                and dict(record_id=z["id"], field="/scope_refs") in q["targets"]
                for q in record["qualifications"]), "changed separate recap")
        peers.remove(z)
    if rid in ix:
        z = ix[rid]
        require(peers == [z] and z["type"] == "unclassified" and "scope_refs" not in z
                and z["value"]["code"] == "unclassified" and len(z["evidence"]) == 1
                and z["value"]["native_term"] == literal[z["evidence"][0]]
                and z["evidence"][0] in refs + [anchor], "changed native caption")
    else:
        require(not peers and rid == "value_of_" + value, "valuation already linked")


def repair(record, plan, original):
    rows = plan["rows"]
    require(rows and plan["pin"] == binding(record, rows)
            and all(len({s[k] for s in rows}) == len(rows) for k in ("value", "base", "relation")),
            "changed or repeated valuation")
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    for step in rows:
        _verify(record, ix, literal, lines, step)
    editor = RecordBuilder._for_edit(record, original, namespace="value_pair")
    changes = []
    for step in rows:
        rid, base, value = step["relation"], step["base"], step["value"]
        if rid in ix:
            ix[rid]["scope_refs"] = [base]
        else:
            label = literal[step["anchor"]]
            record["relations"].append(dict(id=rid, type="unclassified", subject_id=value,
                native_label=label, evidence=[step["anchor"]], scope_refs=[base],
                value=dict(code="unclassified", native_term=label)))
        qid = editor.qualify([dict(record_id=rid, field="/scope_refs")], "well_supported",
            ["meaning", "evidence_dependence", "permitted_use"], step["reason"], step["evidence"],
            premise_refs=step["amounts"] + step["claims"])
        changes.append(dict(id=rid, base=base, value=value, assessment=qid))
    return changes
