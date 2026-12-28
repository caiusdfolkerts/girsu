"""Separate lost grades, intact beer descriptors and bare product/unit labels."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("quality_limits", key=0)


_GARMENTS = {"tug2 [...]", "tug2 nig2#-[lam2 ...]", "tug2 sag [...]",
             "tug2 nig2-[lam2 ...]", "tug2 nig2-[lam2 ...] tug2 [...]"}
_PRODUCTS = {"imgaga3 gur", "imgaga3# [gur]", "munu4 gur", "szim gur"}
_LOSSES = {"x", "x x", "x-x-x-x", "[...]"}
_BEER = {"kasz saga gur": "saga", "kasz du gur": "du"}


def _reading(head, words, axis):
    if words in _GARMENTS:
        return ("The broken tug2 line preserves no identifiable grade. The surviving garment "
                "wording stays in the designation. No N-kam/us2 rank can be carried across "
                "from a neighboring row.")
    if words in _BEER:
        return (f"The intact {_BEER[words]} between kasz and the unit gur identifies the beer "
                "quality. The loss at the start affects the amount independently.")
    if head in {"kasz", "kasz#"}:
        return ("The line breaks after the beer noun. Neither a lexical quality nor a class "
                "numeral survives here. Keep the quantity and its own assessment separate.")
    return (f"The signs after {head.removesuffix(' x')} give no readable {axis}. "
            "Preserve the object designation and the quantity independently.")


def _check(record, index, evidence, lines, step):
    key, axis, n, start, words, head, claim, action, pin = step
    item = index[key]
    field = "/attributes/" + axis
    attr = item["attributes"][axis]
    ref, = attr["evidence"]
    name, = item["designation"]
    tokens = line_tokens(lines[n - 1])
    end = start + len(words.split())
    require(axis in {"quality", "grade"} and n > 0 and start > 0 and end == len(tokens)
            and words == evidence[ref] and head == evidence[name]
            and index[ref]["spans"] == [dict(line=n, token_start=start, token_end=end)]
            and item["native_term_id"] == native_term_id([name], evidence)
            and attr["value"] == native_term_id([ref], evidence),
            f"{key}: changed wording or anchor")
    target = dict(record_id=key, field=field)
    claims = []
    for q in record["qualifications"]:
        options = [a["target"] for option in q.get("alternatives", {}).get("options", [])
                   for a in option["assignments"]]
        for t in q["targets"] + options:
            if t["record_id"] == key and (t["field"] in ("", "/attributes", field)
                                          or t["field"].startswith(field + "/")):
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and t["field"] in (field, field + "/value"),
                        f"{key}: contested descriptor")
                claims.append(q["id"])
    require(claims == ([claim] if claim else []), f"{key}: competing assessment")
    q = index[claim] if claim else None
    reason = index[q["reasoning_ref"]] if q else None
    if q:
        require(not reason["premise_refs"] and not reason.get("supporting_evidence_refs")
                and not q.get("reading_marks") and not q.get("null_reason")
                and sum(z["reasoning_ref"] == reason["id"] for z in record["qualifications"]) == 1
                and all(reason["id"] not in z["premise_refs"] for z in record["reasoning"]),
                f"{key}: shared reasoning")
        if len(q["targets"]) > 1:
            require(action == "hold" and target in q["targets"], f"{key}: shared assessment")
    sid = record["document"]["source_id"]
    require(digest(encode([sid, step[:-1], tokens, item, index[name], q, reason])) == pin,
            f"{key}: changed review")
    anchors = []
    if action == "omit":
        require(axis == "quality" and len(item["attributes"]) == 1 and (
            (sid == "P316487" and words in _PRODUCTS and words.split()[0] == head
             and item["type_id"] == "unclassified") or
            (sid == "P135596" and words == head and words in {"x [...]", "[...]"}
             and item["type_id"] is None and name == ref and not claim)),
            f"{key}: unexpected omission")
    elif action == "isolate":
        require(sid == "P316487" and words in _BEER and head == "kasz" and axis == "quality"
                and item["type_id"] == "beer" and claim and tokens[0] in ("[...]", "[n]"),
                f"{key}: unexpected beer quality")
        anchors = [(n, start + 1, start + 2)]
    else:
        require(action == "hold" and (
            (words in _LOSSES and head != words) or
            (sid == "P123193" and axis == "grade" and words == head and words in _GARMENTS) or
            (sid == "P316487" and axis == "quality" and words == "kasz [...]" and head == "kasz")),
            f"{key}: surviving descriptor")
        if words not in _LOSSES:
            anchors = [(n, j, j + 1) for j in range(start, end) if tokens[j] in ("[...]", "...]")]
            require(anchors, f"{key}: no gap")
    return item, q, reason, target, anchors


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    require(len({step[0] for step in plan}) == len(plan) > 0, "missing or duplicate item review")
    checked = [_check(record, index, evidence, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="quality_limit")
    events = []
    for step, (item, q, reason, target, anchors) in zip(plan, checked, strict=True):
        key, axis, _, _, words, head, claim, action, _ = step
        attr = item["attributes"][axis]
        event = dict(item=key, action=action, prior=attr["value"], assessment=claim)
        if action == "omit":
            del item["attributes"]
            if q:
                record["qualifications"].remove(q)
                record["reasoning"].remove(reason)
        else:
            if anchors:
                attr["evidence"] = [editor.anchor(*p) for p in anchors]
            hold = action == "hold"
            attr["value"] = None if hold else editor.native_unit(attr["evidence"])
            text = _reading(head, words, axis)
            if q and len(q["targets"]) > 1:
                q["targets"].remove(target)
                q = reason = None
            target = dict(target, field=target["field"] + "/value")
            refs = list(dict.fromkeys([*(reason["evidence_refs"] if reason else []),
                                       *item["designation"], *attr["evidence"]]))
            if q:
                q["targets"] = [target]
                if hold:
                    q.update(support="unresolved", null_reason="unreadable")
                reason.update(text=text, evidence_refs=refs)
            else:
                event["assessment"] = editor.qualify([target], "unresolved", ["meaning", "permitted_use"],
                                                     text, refs, null_reason="unreadable")
        events.append(event)
    return events
