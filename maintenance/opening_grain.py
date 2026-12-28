"""Rebind the opening vector to its own sze instead of a later caption."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("opening_grain", key="item")


def _positions(index, refs):
    return {(sp["line"], pos) for ref in refs or () for sp in index[ref]["spans"]
            for pos in range(sp["token_start"], sp["token_end"])}


def repair(record, plan, original):
    doc = record["document"]
    ix = local_index(record)
    words, lines = _witness(doc, original)
    selected, occupied = [], set()
    for e in record["entries"]:
        for it in e.get("items") or ():
            occupied.update(_positions(ix, it["designation"]))
        for m in e.get("measurements") or ():
            for term in (m.get("expression") or {}).get("terms", ()):
                occupied.update(_positions(ix, term["evidence"]))
    require(plan and len(plan) == len({x["item"] for x in plan}), "missing or repeated grain selection")
    paired = {step["measure"] for step in plan}
    for step in plan:
        key, mid, eid = step["item"], step["measure"], step["entry"]
        item, measure, entry = ix[key], ix[mid], ix[eid]
        n, pos, old = step["line"], step["pos"], step["prior"]
        require(0 < n <= len(lines) and lines[n - 1] == step["clause"] and lines[n - 1].startswith("1. "),
                f"{key}: changed opening line")
        tokens = line_tokens(lines[n - 1])
        require(tokens[pos:pos + 2] == ["sze", "gur"] and tokens.count("sze") == 1
                and (n, pos) not in occupied and ((n, pos) in _positions(ix, entry["evidence"])
                or {(n, pos - 1), (n, pos + 1)} <= _positions(ix, entry["evidence"])),
                f"{key}: missing local grain word")
        require(entry in record["entries"] and item in entry["items"]
                and item == dict(id=key, type_id="barley", designation=[old], native_term_id="atf:sze")
                and words[old] == "sze" and ix[old]["spans"] == step["prior_span"]
                and min(z["line"] for z in ix[old]["spans"]) > n
                and measure in entry["measurements"] and measure["subject_ref"] == key
                and measure["function"] == "amount" and measure["adopted"]["dimension"] == "capacity"
                and [m["id"] for e in record["entries"] for m in e.get("measurements") or ()
                     if m["subject_ref"] == key] == [mid], f"{key}: changed amount or subject")
        expression = measure["expression"]
        coords = set().union(*(_positions(ix, t["evidence"]) for t in expression["terms"]))
        require({line for line, _ in coords} == {n} and (n, pos - 1) in coords
                and all(j < pos or j == pos + 1 for _, j in coords)
                and digest(encode([entry["kind"], entry["part_id"], measure])) == step["binding"],
                f"{key}: changed numerical posting")
        focus = {eid, key, mid, expression["id"]} | {t["id"] for t in expression["terms"]}
        for rel in record["relations"]:
            if rel["type"] != "repeated_representation" or not focus.intersection(rel.get("members") or ()):
                continue
            require(set(rel["members"]) == paired and len(paired) == 2 and
                    "documentary_correspondence" not in rel and
                    len({s["clause"] for s in plan}) == 1,
                    f"{key}: incomplete parallel witness")
        for q in record["qualifications"]:
            if any(t["record_id"] in focus for t in q["targets"]):
                require(q["support"] == "well_supported" and "alternatives" not in q,
                        f"{key}: held posting")
        span = [dict(line=n, token_start=pos, token_end=pos + 1)]
        require(not any(ev["spans"] == span for ev in doc["evidence"])
                and "opening_" + key not in ix and step["reason"].strip(),
                f"{key}: unexpected anchor")
        occupied.add((n, pos))
        selected.append((item, step, span))

    changes = []
    for item, step, span in selected:
        key = item["id"]
        ref = "opening_" + key
        doc["evidence"].append(dict(id=ref, spans=span))
        words[ref] = "sze"
        item.update(designation=[ref], native_term_id=native_term_id([ref], words))
        changes.append(dict(id=key, prior=[step["prior"]], result=[ref], reason=step["reason"], added=True))
    return changes
