"""Keep a wholly supplied entity class in its reviewed candidate reading."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, resolve_target


def decisions():
    return decisions_for("restored_kinds", key="mention")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, ix, literals, lines, step):
    key, qid = step["mention"], step["assessment"]
    m, q = ix[key], ix[qid]
    note = ix[q["reasoning_ref"]]
    require(m in record["mentions"] and m["kind"] == step["kind"]
            and m["kind"] in {"person", "place", "institution", "deity", "unnamed_role_holder"}
            and m["search_form"] is None and len(m["evidence"]) == 1
            and q in record["qualifications"] and q["support"] == "ambiguous"
            and q.get("null_reason") in {"unresolved", "unreadable"}
            and q.get("alternatives", {}).get("exhaustive") is False
            and step["basis"].strip() and note in record["reasoning"]
            and not any(note["id"] in z["premise_refs"] for z in record["reasoning"])
            and sum(z["reasoning_ref"] == note["id"] for z in record["qualifications"]) == 1,
            f"{key}: different classification or assessment")
    ref, = m["evidence"]
    span, = ix[ref]["spans"]
    n, start, stop, supplied = step["supply"]
    words = line_tokens(lines[n - 1])
    offset = span["token_start"] - start
    left = sum(len(word) + 1 for word in words[start:start + offset]) + span.get("character_start", 0)
    require(n == span["line"] and 0 <= start <= span["token_start"] < span["token_end"] <= stop <= len(words)
            and supplied == " ".join(words[start:stop]) and supplied.count("[") == supplied.count("]") == 1
            and m["literal"] == literals[ref] == supplied[left:left + len(m["literal"])]
            and supplied.index("[") <= left < left + len(m["literal"]) <= supplied.index("]") + 1
            and any(s["line"] == n and s["token_start"] <= span["token_start"]
                    and s["token_end"] >= span["token_end"]
                    for ev in note["evidence_refs"] for s in ix[ev]["spans"]),
            f"{key}: class has surviving evidence or a different restoration")
    search = dict(record_id=key, field="/search_form")
    options = q["alternatives"]["options"]
    # No live endpoint, second use in another option, or competing class decision.
    other = [z for z in record["qualifications"] if z != q and encode(key).strip() in encode(z)]
    require(encode(record).count(encode(key).strip()) == 1 + encode(q).count(encode(key).strip()) + len(other)
            and all(z["targets"] == [search] and z["support"] == "unresolved"
                    and "alternatives" not in z for z in other)
            and (search in q["targets"] or len(other) == 1)
            and all(t["record_id"] != key or t == search for t in q["targets"])
            and all(resolve_target(ix, t) is None for t in q["targets"])
            and 1 <= len(options) <= 2, f"{key}: other evidence or different dependency")
    for pos, option in enumerate(options):
        assignments = option["assignments"]
        require({(a["target"]["record_id"], a["target"]["field"]) for a in assignments}
                == {(t["record_id"], t["field"]) for t in q["targets"]},
                f"{key}: changed option scope")
        if pos:
            require(len(assignments) == 1 and assignments[0]["value"] is None
                    and assignments[0]["target"]["field"] == "/object_id",
                    f"{key}: expected explicit null parent")
        else:
            require(any((a["target"] == search and a["value"]) or a["value"] == key
                        for a in assignments), f"{key}: proposal no longer names this occurrence")
    require(step["pin"] == binding(record, step), f"{key}: different source or decision")


def repair(record, plan, original):
    literals, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and all(len({p[k] for p in plan}) == len(plan) for k in ("mention", "assessment")),
            "missing or duplicated classification")
    for step in plan:
        _check(record, ix, literals, lines, step)
    edits = []
    for step in plan:
        key, qid = step["mention"], step["assessment"]
        q = ix[qid]
        target = dict(record_id=key, field="/kind")
        ix[key]["kind"] = None
        q["targets"].append(target)
        for pos, option in enumerate(q["alternatives"]["options"]):
            option["assignments"].append(dict(target=target.copy(), value=None if pos else step["kind"]))
        ix[q["reasoning_ref"]]["text"] += " " + step["basis"]
        edits.append(dict(assessment=qid, mention=key, prior=step["kind"]))
    return edits
