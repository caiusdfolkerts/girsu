"""Preserve conditional applications as candidates on the reviewed predecessors."""
from copy import deepcopy
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("conditional_scope", key="key")


def _check(record, step, ix, literal, lines):
    sid = record["document"]["source_id"]
    key, mode = step["key"], step["mode"]
    obj = ix[key]
    words = step["words"]
    ev = [k for k, _ in step["evidence"]]
    require(step["reason"].strip() and all(line_tokens(lines[i - 1]) == tokens for i, tokens in words)
            and all(literal[k] == v for k, v in step["evidence"])
            and [ix[k]["spans"][0]["line"] for k in ev] == [i for i, _ in words],
            f"{sid}/{key}: changed wording or evidence")
    if mode == "partition":
        require(sid == "P136167" and key == "rel6"
                and obj["subject_id"] == "entry9" and obj["scope_refs"] == ["entry11", "entry12"]
                and step["entry"] == "entry14" and step["peers"] == ["rel7", "rel8"]
                and step["panel"] == ["rel5", "rel10"] and step["boundary"] == "rel11",
                f"{key}: changed partitive frame")
        for edge, subject, scope, kind in [(key, "entry9", ["entry11", "entry12", "entry14"], "silver"),
                                         ("rel7", "entry8", ["entry13"], "barley"),
                                         ("rel8", "entry10", ["entry15"], "goat")]:
            a = ix[edge]
            require(a in record["relations"] and a["subject_id"] == subject
                    and a["native_label"] == literal["ev67"] == "sza3-bi-ta"
                    and a["evidence"] == ["ev67"] and ix[subject]["kind"] == "total"
                    and a["scope_refs"] == (scope[:2] if edge == key else scope)
                    and all(ix[k]["items"][0]["type_id"] == kind for k in [subject, *scope]),
                    f"{edge}: changed commodity partition")
        require(all(ix[k]["scope_refs"] == ["entry13", "entry14", "entry15"] for k in step["panel"])
                and ix["rel11"]["scope_refs"] == ["entry19"] and ix["rel11"]["evidence"] == ["ev85"]
                and ix["entry14"]["evidence"] == ["ev61"] and literal["ev61"] == "[...] ku3-babbar"
                and ix["measure12"]["adopted"] is None and ix["q8"]["support"] == "unresolved"
                and not any(a["record_id"] in [key, "rel7", "rel8"] for q in record["qualifications"]
                            for a in q["targets"]), f"{key}: changed continuation or competing assessment")
        return
    require([obj[f] for f in step["fields"]] == step["values"],
            f"{sid}/{key}: changed adopted value")
    claim = step.get("claim")
    if claim:
        q = ix[claim]
        note = ix[q["reasoning_ref"]]
        require(q in record["qualifications"] and q["support"] == "ambiguous"
                and not q.get("alternatives") and not q.get("null_reason")
                and q["targets"] == step["old_targets"] and note["text"] == step["prior_note"]
                and note["evidence_refs"] == step["old_evidence"] and set(note["evidence_refs"]) <= set(ev),
                f"{key}: changed conditional assessment")
    require(not any(a["record_id"] == key and q["id"] != claim
                    for q in record["qualifications"] for a in q["targets"])
            and not any(a["target"]["record_id"] == key for q in record["qualifications"]
                        for o in q.get("alternatives", {}).get("options", []) for a in o["assignments"]),
            f"{key}: competing assessment")
    if mode == "heading":
        require(sid == "P111609" and key == "rel4" and obj in record["relations"]
                and obj["type"] == "unclassified" and obj["subject_id"] == step["entry"] == "entry3"
                and obj["native_label"] == literal["ev11"] == "al sar" and obj["evidence"] == ["ev11"]
                and ix["entry3"]["group_members"] == ["entry1", "entry2"]
                and ix["entry4"]["items"] is None and ix["entry4"]["measurements"] is None
                and ix["entry4"]["evidence"] == ["ev12"] and ix["q1"]["support"] == "unresolved",
                f"{key}: changed damaged opening")
    elif mode in ("party", "fragment"):
        host = ix[step["entry"]]
        require(host in record["entries"] and obj in host["participants"]
                and obj["evidence"] == [dict(P110899="ev50", P128646="ev178", P389974="ev6")[sid]],
                f"{key}: changed local party")
        if sid == "P110899":
            require(key == "link23" and step["fields"] == ["role"] and obj["ref"] == "m14"
                    and obj["role"] == "intermediary" and host["evidence"] == ["ev50"]
                    and literal["ev50"] == "[giri3?] szu-i3-li2 [...]"
                    and literal["ev85"] == "giri3 szu-i3-li2" and claim == "q16",
                    f"{key}: changed queried intermediary")
        elif sid == "P128646":
            require(key == "link20" and step["fields"] == ["ref", "role"] and claim == "q29"
                    and host["participants"] == [ix["link15"], obj] and obj["ref"] == "m20"
                    and obj["role"] == "associated_person" and ix["link15"]["ref"] == "m15"
                    and host["evidence"] == ["ev63"] and literal["ev178"] == "lu2-uru11{ki}"
                    and lines[46].strip() == "@reverse" and lines[47].strip() == "@column 1",
                    f"{key}: changed boundary name")
        else:
            require(sid == "P389974" and mode == "fragment" and key == "link3"
                    and step["fields"] == ["ref", "role"] and obj["ref"] == "m2" and obj["role"] == "source"
                    and ix["m2"]["kind"] is None and ix["m2"]["literal"] == literal["ev6"] == "[...] x-ta"
                    and ix["link4"] in host["participants"] and ix["link4"]["role"] == "source"
                    and ix["link4"]["ref"] == "m3" and ix["link4"]["evidence"] == ["ev7"]
                    and literal["ev7"] == "[...]-ta" and literal["ev5"] == "[...]-mu szu ba-ti"
                    and lines[9].strip() == "@reverse" and ix["q7"]["reasoning_ref"] == "reason7"
                    and ix["reason7"]["text"] == step["prior_note"],
                    f"{key}: changed source fragments")
    elif mode == "family":
        rel = ix[step["relation"]]
        parent = ix[step["parent"]]
        require(sid == "P110605" and key in ("e21", "e177") and obj in record["entries"]
                and obj["kind"] == "group" and step["fields"] == ["group_members"]
                and parent in record["mentions"] and parent["id"] in obj["group_members"]
                and rel in record["relations"] and rel["subject_id"] == key
                and rel["native_label"] == literal[ev[-1]] == "dumu " + parent["literal"] + "-me"
                and rel["evidence"] == [ev[-1]]
                and literal[ev[-2] if key == "e177" else "ev57"] == "dumu-ni-me",
                f"{key}: changed competing family captions")
        require(all(any(z["line"] in {i for i, _ in words} for k in ix[m]["evidence"] for z in ix[k]["spans"])
                    for m in obj["group_members"]), f"{key}: changed family panel")
    else:
        require(mode == "membership" and sid in ("P205539", "P205555")
                and step["fields"] == ["state", "member_measurement_ids"] and obj["state"] == "complete"
                and [ix[k]["evidence"][0] for k in obj["member_measurement_ids"]] == ev[:-1]
                and ix[obj["target_measurement_ref"]]["evidence"] == [ev[-1]]
                and ix[obj["target_measurement_ref"]]["adopted"] is not None
                and any(ix[k]["adopted"] is None for k in obj["member_measurement_ids"])
                and (("[1/2(disz) sila3]" in literal[ev[0]] and sid == "P205539")
                     or ("udu" not in literal[ev[1]] and sid == "P205555")),
                f"{key}: changed conditional rate class")


def _apply(record, step, editor, ix):
    key, mode = step["key"], step["mode"]
    obj = ix[key]
    ev = [k for k, _ in step["evidence"]]
    change = dict(id=key, mode=mode, reason=step["reason"])
    if mode == "partition":
        change["prior"] = deepcopy(obj["scope_refs"])
        obj["scope_refs"].append(step["entry"])
        change["qualification"] = editor.qualify([dict(record_id=key, field="/scope_refs")],
            "well_supported", ["meaning", "evidence_dependence", "permitted_use"], step["reason"], ev)
        return change
    targets = [dict(record_id=key, field="/" + field) for field in step["fields"]]
    assignments = [dict(target=t, value=deepcopy(v)) for t, v in zip(targets, step["values"], strict=True)]
    alternatives = dict(exhaustive=False, options=[dict(id=editor.new_id("option"), assignments=assignments)])
    change["prior"] = {field: deepcopy(obj[field]) for field in step["fields"]}
    for field in step["fields"]:
        obj[field] = "unresolved" if field == "state" else None
    if mode == "fragment":
        change["prior_note"] = ix["reason7"]["text"]
        ix["reason7"]["text"] = step["revised_note"]
    if "claim" in step:
        q = ix[step["claim"]]
        note = ix[q["reasoning_ref"]]
        change.update(claim=deepcopy(q), note=deepcopy(note))
        if mode == "family":
            q["targets"] = [t for t in q["targets"] if t["field"] == "/value"]
            change["qualification"] = editor.qualify(targets, "ambiguous",
                 ["meaning", "evidence_dependence", "permitted_use"], step["reason"], ev,
                 premise_refs=[note["id"]], null_reason="unresolved", alternatives=alternatives)
            return change
        if mode == "party":
            q["targets"] = targets
        q.update(null_reason="unresolved", alternatives=alternatives)
        note["evidence_refs"] = ev
        note["text"] += " " + step["reason"]
    else:
        change["qualification"] = editor.qualify(targets, "unresolved",
             ["meaning", "evidence_dependence", "permitted_use"], step["reason"], ev,
             null_reason="unresolved", alternatives=alternatives)
    return change


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(sid in decisions() and decisions()[sid] == (digest(encode(record)), plan),
            f"{sid}: expected reviewed predecessor and decision list")
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    for step in plan:
        _check(record, step, ix, literal, lines)
    updated = deepcopy(record)
    editor = RecordBuilder._for_edit(updated, original, namespace="conditional_scope")
    ix = local_index(updated)
    edits = [_apply(updated, step, editor, ix) for step in plan]
    editor.refresh()
    record.update(updated)
    return edits
