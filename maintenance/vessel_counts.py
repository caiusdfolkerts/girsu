"""Retain the written dug in the designation of counted dida vessels.

A generic count has no native unit identifying the vessel. The adjacent dug
belongs to the product designation here, including on the two rate subjects.
"""
import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("vessel_counts", key="item")


def binding(ix, step):
    return digest(encode([[ix[step[k]] for k in ("item", "measure", "ref")],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(ix, lines, literals, step, owners):
    key, mid, ref = step["item"], step["measure"], step["ref"]
    item, m, host = ix[key], ix[mid], ix[step["entry"]]
    n, pos = step["at"]
    old = step["literal"]
    end = pos + 1 + len(old.split())
    words = line_tokens(lines[n - 1])
    require(binding(ix, step) == step["pin"] and owners.get(key) == [(host["id"], mid)]
            and item in host["items"] and host["kind"] in {"detail", "total"}
            and item["type_id"] == "unclassified" and item["designation"] == [ref]
            and item["native_term_id"] == native_term_id([ref], literals)
            and all("dug" not in str(a["value"]) for a in item.get("attributes", {}).values()),
            f"{key}: changed vessel subject")
    require(n > 0 and pos >= 1 and old in {"dida", "dida#", "dida du", "dida saga",
                                          "dida du#", "dida saga#"}
            and ix[ref]["spans"] == [dict(line=n, token_start=pos + 1, token_end=end)]
            and literals[ref] == old and words[pos:end] == ["dug", *old.split()]
            and any(p["line"] == n and p["token_start"] <= pos and p["token_end"] >= end
                    for k in m["evidence"] for p in ix[k]["spans"]),
            f"{key}: changed vessel wording")
    ex = m.get("expression") or {}
    require(m["function"] in {"amount", "rate"} and m["adopted"] and "derivation" not in m
            and ex.get("rule") in {"entity_count", "native_vector"} and len(ex["terms"]) == 1,
            f"{key}: unresolved or compound measure")
    value = m["adopted"]
    if m["function"] == "rate":
        pop = ix[value["population_ref"]]
        require(pop in host["items"] and pop["type_id"] == "personnel"
                and value["denominator"] == dict(components={"count": "1"}, dimension="count",
                                                  standard_ref=None),
                f"{key}: changed worker basis")
        value = value["numerator"]
    term, = ex["terms"]
    start = pos - (2 if host["kind"] == "total" else 1)
    digits = words[start:pos]
    if host["kind"] == "total":
        require(words[:pos] == ["szunigin", "1(u)", "5(disz)"] and m["function"] == "amount",
                f"{key}: changed written control")
        number = "15"
    else:
        require(re.fullmatch(r"[1-9]\((disz|asz)\)", digits[0]), f"{key}: changed count")
        number = digits[0][0]
    require(term["op"] == "add" and not term.get("deleted") and term["unit"] == "count"
            and not term.get("unit_evidence") and term["number"] == number
            and len(term["evidence"]) == 1 and ix[term["evidence"][0]]["spans"] ==
            [dict(line=n, token_start=start, token_end=pos)]
            and value == dict(components={"count": number}, dimension="count", standard_ref=None),
            f"{key}: expected one immediately preceding generic count")
    return item, n, pos, end, "dug " + old


def repair(record, plan, original):
    ix = local_index(record)
    literals, lines = _witness(record["document"], original)
    owners = {}
    for entry in record["entries"]:
        for m in entry.get("measurements") or []:
            owners.setdefault(m["subject_ref"], []).append((entry["id"], m["id"]))
    require(plan and len({step["item"] for step in plan}) == len(plan)
            and len({tuple(step["at"]) for step in plan}) == len(plan),
            "missing or overlapping vessel counts")
    pending = [_check(ix, lines, literals, step, owners) for step in plan]
    keys = {step[k] for step in plan for k in ("item", "measure", "entry")}
    for q in record["qualifications"]:
        if any(t["record_id"] in keys for t in q["targets"]):
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    "disputed vessel posting")
    require(not any(keys.intersection(rel["members"]) for rel in record["relations"]
                    if rel["type"] == "repeated_representation"), "paired vessel posting")
    editor = RecordBuilder._for_edit(record, original, namespace="vessel")
    changes = []
    for item, n, pos, end, label in pending:
        ref = editor.anchor(n, pos, end)
        changes.append(dict(id=item["id"], prior=item["designation"], result=[ref]))
        item.update(designation=[ref], native_term_id=native_term_id([ref], {ref: label}))
    return changes
