"""Separate an item designation from a separately measured leading count or day coefficient."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("coefficient_words", key="item")


def binding(record, index, step):
    doc = record["document"]
    keys = {step["item"], step["measure"], step.get("count")}
    keys.discard(None)
    if "count" in step:
        keys.add(index[step["count"]]["subject_ref"])
    claims = [q for q in record["qualifications"] if any(t["record_id"] in keys for t in q["targets"])]
    return digest(encode([doc["source_id"], doc["source_version"], [index[k] for k in sorted(keys)],
                          index[step["anchor"]], claims, [index[q["reasoning_ref"]] for q in claims],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    hosts = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or []}
    pending = []
    require(plan and len({step["item"] for step in plan}) == len(plan), "missing or repeated designation")
    for step in plan:
        key, ref, mid = step["item"], step["anchor"], step["measure"]
        item, m = ix[key], ix[mid]
        require(binding(record, ix, step) == step["pin"] and mid in hosts
                and item in (hosts[mid].get("items") or []) and m["subject_ref"] == key
                and [k for k in hosts if ix[k]["subject_ref"] == key] == [mid]
                and item["designation"] == [ref] and item["native_term_id"] == native_term_id([ref], literal)
                and not item.get("attributes") and literal[ref] == step["literal"],
                f"{key}: changed item or measurement")
        span, = ix[ref]["spans"]
        n, a, b = span["line"], span["token_start"], span["token_end"]
        words = line_tokens(lines[n - 1])
        require("character_start" not in span, f"{key}: expected whole tokens")
        if "count" in step:
            count = ix[step["count"]]
            header = ix[count["subject_ref"]]
            term, = count["expression"]["terms"]
            require(m["function"] == "rate" and item["type_id"] == header["type_id"] == "textile"
                    and a == 0 and b == len(words) and words[0] in ("1(disz)", "[1(disz)")
                    and words[1] == "tug2" and count["function"] == "amount"
                    and count["adopted"]["components"] == {"count": "1"}
                    and term["unit"] == "count" and term["number"] == "1"
                    and len(term["evidence"]) == 1 and ix[term["evidence"][0]]["spans"] ==
                    [dict(line=n, token_start=0, token_end=1)]
                    and header in hosts[step["count"]]["items"] and ref in hosts[step["count"]]["evidence"]
                    and any(p["line"] > n for r in m["evidence"] for p in ix[r]["spans"]),
                    f"{key}: missing counted textile heading")
            start, end = 1, b
        else:
            term, = m["expression"]["terms"]
            require(m["function"] == "duration" and item["type_id"] == "unclassified"
                    and m["adopted"]["components"] == {"u4": "1"}
                    and term["number"] == "1" and term["unit"] == "u4" and term["evidence"] == [ref]
                    and b == a + 1 and a > 0 and words[a - 1:b] == ["u4", "1(disz)-sze3"],
                    f"{key}: missing adjacent day unit")
            start, end = a - 1, a
        value = " ".join(words[start:end])
        require(value == step["selection"], f"{key}: changed lexical selection")
        pending.append((item, n, start, end, value))

    editor = RecordBuilder._for_edit(record, original, namespace="coefficient")
    changes = []
    for item, n, start, end, value in pending:
        ref = editor.anchor(n, start, end)
        changes.append(dict(id=item["id"], prior=item["designation"], result=[ref]))
        item.update(designation=[ref], native_term_id=native_term_id([ref], {ref: value}))
    return changes
