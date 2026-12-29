"""Expose explicit deceased status on the locally assessed personnel occurrence."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("group_status", key="person")


def _check(record, step, ix, text, lines):
    n, i = step["line"], step["offset"]
    words = line_tokens(lines[n - 1])
    require(words == step["words"] and words[i] in {"usz2", "ba-usz2"}, "changed wording")
    term = words[i]
    group, entry, item, claim = (ix[step[k]] for k in ("person", "entry", "item", "claim"))
    ev, = group["evidence"]
    start = i if step["caption"] is None else i - 1
    require(group in record["mentions"] and group["kind"] == "collective"
            and group["literal"] == text[ev] == words[start]
            and ix[ev]["spans"] == [dict(line=n, token_start=start, token_end=start + 1)]
            and entry in record["entries"] and group["part_id"] == entry["part_id"]
            and item in entry["items"] and item["type_id"] == "personnel"
            and item["designation"] == [ev]
            and any(p["ref"] == group["id"] and p["role"] == "associated_person"
                    for p in entry["participants"])
            and not any(z["type"] == "person_status" and z["subject_id"] == group["id"]
                        for z in record["relations"]), "changed or existing collective status")
    host = entry["evidence"][0]
    require(any(s["line"] == n and s["token_start"] <= start and s["token_end"] > i
                for s in ix[host]["spans"]), "changed posting span")
    refs = [host, ev]
    target = dict(record_id=item["id"], field="/attributes/status/value")
    if step["caption"]:
        caption = ix[step["caption"]]
        mark, = caption["evidence"]
        require(caption in record["relations"] and caption["type"] == "unclassified"
                and caption["subject_id"] == entry["id"]
                and caption["native_label"] == text[mark], "changed native caption")
        refs.append(mark)
        target = (dict(record_id=item["id"], field="/type_id") if term == "usz2"
                  else dict(record_id=caption["id"], field="/value"))
    note = ix[claim["reasoning_ref"]]
    require(claim in record["qualifications"] and claim["support"] == "well_supported"
            and claim["targets"] == [target] and host in note["evidence_refs"], "changed assessment")
    if term == "usz2":
        require(words == ["[...]", "geme2", "usz2"] and text[mark] == "geme2 usz2"
                and "dead-women" in note["text"] and not entry.get("measurements")
                and entry["action"]["type"] == "reference", "changed uncounted women")
        require(ix[mark]["spans"] == [dict(line=n, token_start=1, token_end=3)], "changed caption span")
    else:
        status = item["attributes"]["status"]
        cue, = status["evidence"]
        require(status["value"] == "atf:ba-usz2" and text[cue] == term
                and ix[cue]["spans"] == [dict(line=n, token_start=i, token_end=i + 1)]
                and "deceased" in note["text"] and (text[mark] == term if step["caption"] else cue == ev),
                "changed assessed workforce")
    return refs, note["id"]


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(plan and all(s["prior"] == digest(encode(record)) for s in plan),
            "changed collective predecessor")
    require(digest(encode(plan)) == {
        "P315511": "45dafeef4deda67a4a56ed153ee919d5f8c8447d147afed87914e5ff0ee18379",
        "P102386": "5dfa29210494db28e40c0db4ddb932c275e92e0e2f89b2172856938a34ec4916",
        "P134311": "f3dbfb0e267cabc4616ce5d4e8faebac3a9b96d8193e1c0f5dbce27c15d28bf5",
    }.get(sid), "changed status decision")
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    checks = [_check(record, s, ix, text, lines) for s in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="groupstatus")
    edits = []
    for s, (refs, premise) in zip(plan, checks):
        i = s["offset"]
        cue = editor.anchor(s["line"], i, i + 1)
        key = editor.add("relations", dict(type="person_status", subject_id=s["person"],
                         scope_refs=[s["entry"]], evidence=[cue],
                         value=dict(code="deceased", native_term=s["words"][i])), "rel")
        targets = [dict(record_id=key, field=f) for f in ("/subject_id", "/value", "/scope_refs")]
        q = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           s["reason"], list(dict.fromkeys([*refs, cue])), premise_refs=[premise])
        edits.append(dict(id=key, assessment=q, person=s["person"], entry=s["entry"]))
    return edits
