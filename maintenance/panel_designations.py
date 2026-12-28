"""Attach explicitly repeated nominal heads to the written postings they close."""

import re
from .local_designations import _scope, _tokens
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("panel_designations", key="item")


def _operands(index, m):
    return {p for t in m["expression"]["terms"] if not t.get("deleted")
            for p in _tokens(index, t["evidence"])}


def binding(record, index, step):
    keys = [step["measure"], step["item"], *step.get("first", [])]
    reasons = [[q, index[q["reasoning_ref"]]] for q in record["qualifications"]
               if any(t["record_id"] in keys and t["field"] == "/type_id" for t in q["targets"])]
    return digest(encode([record["document"]["source_version"], [index[k] for k in keys],
                          reasons, {k: v for k, v in step.items() if k != "pin"}]))


def _doubled(index, step, words, n, j, item, m, owners):
    first, earlier = (index[k] for k in step["first"])
    word = words[j]
    i = words.index(word)
    old = item["designation"]
    require(i < j and words.count(word) == 2 and old == first["designation"]
            and item["native_term_id"] == first["native_term_id"] == "atf:" + word
            and set(_tokens(index, old)) == {(n, i)}
            and owners[first["id"]] and len(owners[first["id"]]) == 1
            and owners[first["id"]][0][1] == earlier["id"]
            and earlier["subject_ref"] == first["id"] and earlier["function"] == "amount"
            and max(_operands(index, earlier)) == (n, i - 1)
            and min(_operands(index, m)) > (n, i), "Changed shared opening anchor")
    if word == "ninda":
        require(item["type_id"] == first["type_id"] == "bread"
                and words[i - 2:i] == ["2(disz)", "sila3"] and "sza3-iri" in words[i:j]
                and words[j - 2:j + 2] == ["5(disz)", "sila3", "ninda", "kaskal-sze3"]
                and earlier["adopted"]["components"] == {"sila3": "2"}
                and m["adopted"]["components"] == {"sila3": "5"}, "Changed bread clauses")
        return "The second ninda belongs to the five-sila travel provision after sza3-iri."
    require(word == "GAN2" and item["type_id"] == first["type_id"] == "land",
            "Changed land clauses")
    for obj, pos, label in ((first, i, "bar"), (item, j, "ki")):
        status = obj["attributes"]["status"]
        require(words[pos + 1:pos + 2] == [label] and status["value"] == "atf:" + label
                and set(_tokens(index, status["evidence"])) == {(n, pos + 1)},
                "Changed bar and ki pairing")
    return "The second GAN2 immediately precedes ki. The earlier one accompanies bar."


def repair(record, plan, original):
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    items, owners, occupied = _scope(record, index)
    require(plan and len(plan) == len({s["item"] for s in plan}), "Missing or repeated item selection")
    positions = {(s["line"], s["at"]) for s in plan}
    pending = []
    for step in plan:
        key, mid = step["item"], step["measure"]
        n, j = step["line"], step["at"]
        item, m = index[key], index[mid]
        entry, path = items[key]
        require(0 < n <= len(lines) and j > 0 and binding(record, index, step) == step["pin"]
                and owners[key] == [(entry["id"], mid)] and m["function"] == "amount"
                and "derivation" not in m and m["expression"]["rule"] == "native_vector",
                f"{key}: changed posting")
        words = line_tokens(lines[n - 1])
        operands = _operands(index, m)
        require(" ".join(words) == step["wording"] and j < len(words)
                and {a for a, _ in operands} == {n} and max(operands) == (n, j - 1)
                and (n, j) in _tokens(index, m["evidence"]) and (n, j) in _tokens(index, entry["evidence"])
                and not occupied[n, j], f"{key}: missing or occupied local designation")
        word = words[j]
        touched = {key, mid, entry["id"], *step.get("first", [])}
        require(all(touched.isdisjoint(r.get("members") or []) for r in record["relations"]
                    if r["type"] == "repeated_representation"), f"{key}: repeated representation")
        subject = []
        for q in record["qualifications"]:
            for t in q["targets"]:
                if t["record_id"] == key or t == dict(record_id=mid, field="/subject_ref"):
                    require(q["support"] == "well_supported" and "alternatives" not in q
                            and t["field"] in ("/type_id", "/subject_ref"), f"{key}: contested subject")
                    if t["field"] == "/type_id":
                        subject.append(q)
        if "first" in step:
            why = _doubled(index, step, words, n, j, item, m, owners)
        else:
            require(item["designation"] is None and item["native_term_id"] is None
                    and word == "GAN2" and item["type_id"] == "land" and subject
                    and re.fullmatch(r"[0-9/]+\((?:bur3|esze3|iku)\)", words[j - 1])
                    and all((n, k) in positions for k, w in enumerate(words) if w == word),
                    f"{key}: changed land sequence")
            why = "The area coefficient sequence ends in its own written GAN2."
        occupied[n, j].add(key)
        spans = [dict(line=n, token_start=j, token_end=j + 1)]
        ref = next((e["id"] for e in record["document"]["evidence"] if e["spans"] == spans), None)
        if ref is None:
            ref = "panel_word_" + key
            require(ref not in index, f"{key}: evidence ID collision")
        pending.append((item, path, ref, spans, word, f"L{n} {mid}. {why}"))
    edits = []
    for item, path, ref, spans, word, why in pending:
        if ref not in index:
            record["document"]["evidence"].append(dict(id=ref, spans=spans))
            text[ref] = word
        edits.append(dict(id=item["id"], path=path, prior=item["designation"], result=[ref], reason=why))
        item.update(designation=[ref], native_term_id=native_term_id([ref], text))
    return edits
