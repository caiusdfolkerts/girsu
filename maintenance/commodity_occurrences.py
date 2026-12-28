"""Rebind six written recap designations to their own amount and rate clauses."""
from . import designations
from .storage import decisions_for, require
from .validator import _witness, local_index, native_term_id

_WORDS = {"sze-numun-bi": ("sze", "barley"), "sze-bi": ("sze", "barley"),
          "siki-bi": ("siki", "unclassified"), "siki-<ta>": ("siki-<ta>", "unclassified"),
          "gig": ("gig", "unclassified")}


def decisions():
    return decisions_for("commodity_occurrences", key="id")


def _positions(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            for pos in range(sp["token_start"], sp["token_end"])}


def repair(record, plan, original):
    index = local_index(record)
    literals, _ = _witness(record["document"], original)
    selected = {}
    occupied = {p for e in record["entries"] for it in e.get("items") or []
                for p in _positions(index, it["designation"] or [])}
    for step in plan:
        key, owner, mid = step["id"], step["entry"], step["measure"]
        item, entry, measure = index[key], index[owner], index[mid]
        old, clause = step["old"], step["clause"]
        new = step["literal"]
        n, pos = step["at"]
        require(key not in selected and entry in record["entries"] and item in entry["items"]
                and item["type_id"] == step["type"] and item["designation"] == [old]
                and item["native_term_id"] == native_term_id([old], literals)
                and literals[old] == step["prior"] and _WORDS.get(new) == (step["prior"], step["type"])
                and _positions(index, [old]).isdisjoint(_positions(index, [clause])),
                f"{key}: changed prior designation")
        require(entry["evidence"] == [clause] and entry["kind"] in {"total", "subtotal"}
                and literals[clause] == step["words"] and step["words"].split()[pos] == new
                and index[clause]["spans"] == [dict(line=n, token_start=0,
                                                     token_end=len(step["words"].split()))]
                and (n, pos) not in occupied and step["words"].split().count(new) == 1,
                f"{key}: changed written recap")
        rel = index[step["caption"]]
        require(rel["type"] == "unclassified" and rel["subject_id"] == owner
                and (n, pos) in _positions(index, rel["evidence"])
                and new in rel["native_label"].split(), f"{key}: missing caption")
        require(measure in entry["measurements"] and measure["subject_ref"] == key
                and measure["function"] == step["function"]
                and [(e["id"], m["id"]) for e in record["entries"] for m in e.get("measurements") or []
                     if m["subject_ref"] == key] == [(owner, mid)], f"{key}: changed subject")
        terms = measure["expression"]["terms"]
        operands = {p for t in terms for p in _positions(index, t["evidence"])}
        require(operands and {line for line, _ in operands} == {n}
                and ((pos == 0 and min(operands) == (n, 1))
                     or (new == "gig" and min(operands) == (n, pos + 1))
                     or (new == "siki-<ta>" and max(operands) == (n, pos - 2)
                         and step["words"].split()[pos - 1] == "ma-na")),
                f"{key}: changed operands")
        protected = {key, owner, mid, rel["id"], measure["expression"]["id"], *(t["id"] for t in terms)}
        require(all(not protected.intersection(z.get("members") or [])
                    for z in record["relations"] if z["type"] == "repeated_representation")
                and all(q["support"] == "well_supported" and "alternatives" not in q
                        for q in record["qualifications"]
                        if any(t["record_id"] in protected for t in q["targets"])),
                f"{key}: linked or disputed assignment")
        occupied.add((n, pos))
        selected[key] = dict(id=key, literal=new,
                             spans=[dict(line=n, token_start=pos, token_end=pos + 1)],
                             reason=step["reason"])
    require(selected, "empty commodity decision")
    return designations.apply(record, selected, original)
