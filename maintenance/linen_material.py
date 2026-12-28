"""Index the explicit gada material on assessed counts of linen articles."""
from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("linen_material", key="item")


def binding(ix, step):
    q = ix[step["claim"]]
    return digest(encode([ix[step["item"]], ix[step["measure"]], q, ix[q["reasoning_ref"]],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, ix, literal, lines, step):
    item, m, entry, q = (ix[step[k]] for k in ("item", "measure", "entry", "claim"))
    key, n, j = item["id"], step["line"], step["position"]
    note = ix[q["reasoning_ref"]]
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and "alternatives" not in q and "linen" in note["text"].lower()
            and (dict(record_id=key, field="/type_id") in q["targets"]
                 or any(sp["line"] == n for k in note["evidence_refs"] for sp in ix[k]["spans"]))
            and step["pin"] == binding(ix, step), f"{key}: changed linen assessment")
    require(entry in record["entries"] and item in entry["items"]
            and [v for v in entry["measurements"] if v["subject_ref"] == key] == [m]
            and m["function"] == "amount" and "derivation" not in m
            and m["adopted"] and m["adopted"]["dimension"] == "count"
            and set(m["adopted"]["components"]) == {"count"}
            and m["expression"]["rule"] == "entity_count"
            and expression_components(m["expression"]) == m["adopted"]["components"]
            and any(s["line"] == n and s["token_end"] == j for term in m["expression"]["terms"]
                    if not term.get("deleted") for k in term["evidence"] for s in ix[k]["spans"]),
            f"{key}: expected one independent article count")
    refs = item["designation"]
    require(item["type_id"] == "textile" and "material" not in item.get("attributes", {})
            and len(refs) == 1 and item["native_term_id"] == native_term_id(refs, literal)
            and 1 <= n <= len(lines) and 0 < j < len(step["words"])
            and line_tokens(lines[n - 1]) == step["words"] and step["words"][j] == "gada"
            and not set("[]#!?<>").intersection(literal[refs[0]])
            and ix[refs[0]]["spans"] == [dict(line=n, token_start=j,
                                               token_end=j + len(literal[refs[0]].split()))],
            f"{key}: changed or combined designation")
    for prior in record["qualifications"]:
        for target in prior["targets"]:
            if target["record_id"] == key:
                require(prior["support"] == "well_supported" and "alternatives" not in prior
                        and target["field"] != "/attributes", f"{key}: disputed or dependent article")


def repair(record, plan, original):
    ix = local_index(record)
    literal, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({p["item"] for p in plan}), "empty or duplicate linen plan")
    for step in plan:
        _check(record, ix, literal, lines, step)
    editor = RecordBuilder._for_edit(record, original, namespace="linen")
    edits = []
    for step in plan:
        n, j = step["line"], step["position"]
        item = ix[step["item"]]
        ref = editor.anchor(n, j, j + 1)
        item.setdefault("attributes", {})["material"] = dict(value="atf:gada", evidence=[ref])
        edits.append(dict(id=item["id"], field="material", added=[] if ref in ix else [ref],
                          premise=step["claim"]))
    return edits
