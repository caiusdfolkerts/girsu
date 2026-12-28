"""Withhold livestock status where only the animal noun and a gap survive."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


_HEADS = {"gu4", "gu4#", "ab2", "ab2#", "dur3", "dur3#", "ansze", "ansze#",
          "masz2", "ud5", "ud5#?"}
_GAPS = {"[...]", "[x]", "[x x]", "[x (x)]", "[(x)]", "x", "x x x x", "x [...]"}
_LIMIT = ("The selected continuation after each animal noun is unreadable. It supplies "
          "no identifiable status. Keep the native designation, any separate recap wording "
          "and the independent assessment of each count.")


def decisions():
    return decisions_for("livestock_limits", key=0)


def _check(record, index, evidence, lines, step):
    key, n, start, label, claim, pin = step
    item = index[key]
    attr = item["attributes"]["status"]
    name, = item["designation"]
    ref, = attr["evidence"]
    head, tail = label.split(" ", 1)
    end = start + len(label.split())
    tokens = line_tokens(lines[n - 1])
    require(n > 0 and start >= 0 and head in _HEADS and tail in _GAPS
            and evidence[ref] == label and evidence[name] in (head, label)
            and index[ref]["spans"] == [dict(line=n, token_start=start, token_end=end)]
            and index[name]["spans"] == [dict(line=n, token_start=start,
                                              token_end=start + len(evidence[name].split()))]
            and attr["value"] == native_term_id([ref], evidence)
            and item["native_term_id"] == native_term_id([name], evidence)
            and (end == len(tokens) or (record["document"]["source_id"] == "P208475"
                 and tokens[end:] in (["sag", "[...]"], ["sag", "ansze#", "[...]"],
                                      ["sag", "ansze", "[...]"]))),
            f"{key}: changed animal, loss or recap")
    found = []
    for q in record["qualifications"]:
        options = [a["target"] for option in q.get("alternatives", {}).get("options", [])
                   for a in option["assignments"]]
        for t in q["targets"] + options:
            if t["record_id"] != key:
                continue
            field = t["field"]
            if field in ("", "/attributes") or field.startswith("/attributes/status"):
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and field in ("/attributes/status", "/attributes/status/value")
                        and len(q["targets"]) == 2
                        and dict(record_id=key, field="/type_id") in q["targets"],
                        f"{key}: existing interpretation")
                found.append(q["id"])
    require(found == ([claim] if claim else []), f"{key}: competing status assessment")
    q = index[claim] if claim else None
    reason = index[q["reasoning_ref"]] if claim else None
    if claim:
        require(not reason["premise_refs"] and not reason.get("supporting_evidence_refs")
                and not q.get("reading_marks") and not q.get("null_reason")
                and sum(z["reasoning_ref"] == reason["id"] for z in record["qualifications"]) == 1
                and all(reason["id"] not in z["premise_refs"] for z in record["reasoning"]),
                f"{key}: dependent status claim")
    require(pin == digest(encode([record["document"]["source_id"], step[:-1], tokens,
                                  item, index[name], q, reason])), f"{key}: review changed")
    return attr, q, reason, name, head, end


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    require(len({step[0] for step in plan}) == len(plan) > 0, "missing or repeated livestock review")
    checked = [_check(record, index, evidence, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="livestock_limit")
    edits, targets, refs = [], [], []
    for step, (attr, q, reason, name, head, end) in zip(plan, checked, strict=True):
        key, n, start, label, claim, _ = step
        gap = editor.anchor(n, start + 1, end)
        edits.append(dict(item=key, prior=attr["value"], retained=claim, gap=gap))
        if claim:
            q["targets"] = [dict(record_id=key, field="/type_id")]
            reason["text"] = (f"The animal designation {head} supports the recorded coarse class. "
                              "The unreadable continuation gives no further classification.")
        attr.update(value=None, evidence=[gap])
        targets.append(dict(record_id=key, field="/attributes/status/value"))
        refs.extend([name, gap])
    qid = editor.qualify(targets, "unresolved", ["meaning", "permitted_use"], _LIMIT,
                         list(dict.fromkeys(refs)), null_reason="unreadable")
    return [dict(edit, assessment=qid) for edit in edits]
