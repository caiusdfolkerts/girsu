"""Recover reviewed occurrences within already interpreted administrative captions."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("caption_mentions", key="person")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, s, ix, literal, lines):
    require(s["pin"] == binding(record, s), "changed predecessor or caption decision")
    pid, host, mark, mode = s["person"], s["host"], s["mark"], s["mode"]
    person, obj = ix[pid], ix[host]
    n = s["line"]
    words = line_tokens(lines[n - 1])
    require(person in record["mentions"] and person["kind"] == "person"
            and person["part_id"] == obj["part_id"] and s["name"] == person["literal"]
            and person.get("search_form") and literal[mark] == s["caption"]
            and words == s["words"] and s["reason"].strip(), "different name or context")
    ev, = person["evidence"]
    name, = ix[ev]["spans"]
    cap, = ix[mark]["spans"]
    require(name["line"] == cap["line"] == n and literal[ev] == person["literal"]
            and cap["token_start"] <= name["token_start"] < name["token_end"] <= cap["token_end"]
            and "character_start" not in name and "character_start" not in cap,
            "name outside reviewed caption")
    require(not any(p["ref"] == pid for e in record["entries"] for p in e.get("participants") or [])
            and not any(q["support"] != "well_supported" and t["record_id"] == pid
                        for q in record["qualifications"] for t in q["targets"])
            and all(ix[k]["support"] == "well_supported" for k in s["claims"]),
            "existing participation or contested person")
    anchors = {t["record_id"] for c in s["claims"] for t in ix[c]["targets"]}
    require(mode == "scope" or s["origin"] in anchors, "unassessed caption")
    if mode == "nominal":
        require(obj in record["mentions"] and obj["kind"] in {"place", "institution"}
                and obj["evidence"] == [mark] and obj["literal"] == s["caption"]
                and literal[mark].split() == [s["head"], person["literal"]]
                and (s["head"], obj["kind"]) in {("e2#", "institution"),
                  ("e2-duru5", "institution"), ("ki", "place")}
                and not any({r.get("subject_id"), r.get("object_id")} == {pid, host}
                            for r in record["relations"]), "different named place or house")
        if obj["kind"] == "place":
            require(person["literal"].endswith("-ta") and any(
                place["ref"] == host and place["role"] == "origin"
                for e in record["entries"] for place in e.get("places") or []),
                "different place function")
        else:
            require(any(z.get("object_id") == host and z["type"] in {"unclassified", "affiliation"}
                        for z in record["relations"]), "detached household")
        return
    require(obj in record["entries"] and not any(t["record_id"] == host and t["field"] == "/participants"
                for q in record["qualifications"] for t in q["targets"]), "changed or contested posting")
    origin = ix[s["origin"]]
    if mode == "messenger":
        messenger = ix[origin["ref"]]
        title = ix[s["title"]]
        require(obj.get("measurements") and origin in obj["participants"] and origin["role"] == "beneficiary"
                and origin["evidence"] == [mark] and mark in obj["evidence"]
                and messenger["kind"] == "unnamed_role_holder" and messenger["literal"] == literal[mark]
                and title["type"] == "title" and title["subject_id"] == messenger["id"]
                and title["value"]["code"] == "messenger" and title["scope_refs"] == [host]
                and literal[mark] == "lu2 kin-gi4-a " + person["literal"],
                "different messenger or beneficiary scope")
        return
    require(origin in record["relations"] and origin["type"] == "unclassified"
            and origin["evidence"] == [mark] and origin["native_label"] == literal[mark],
            "changed native caption")
    if mode == "receipt":
        receipt = ix[s["receipt"]]
        require(s["receipt"] in anchors and pid in anchors and obj.get("measurements")
                and ix[origin["subject_id"]]["evidence"] == [mark]
                and literal[mark] == "x " + person["literal"] and person["literal"].endswith("-ta")
                and receipt["subject_id"] == host and receipt["native_label"].endswith(" i3-dab5")
                and obj["action"]["type"] == "receipt" and obj["action"]["state"] == "source_asserts_completed"
                and any(p["role"] == "recipient" for p in obj["participants"])
                and {mark, *receipt["evidence"], *obj["evidence"]} <=
                    set(ix[ix[s["bridge"]]["reasoning_ref"]]["evidence_refs"])
                and s["bridge"] in s["claims"], "changed source and receipt assessment")
        return
    require(origin["subject_id"] == host, "different administrative scope")
    if mode == "scope":
        rel = ix[s["attribute"]]
        require(rel in record["relations"] and rel["subject_id"] == pid and "scope_refs" not in rel
                and rel["value"]["native_term"] in literal[mark].split()
                and all(part["line"] == n for k in rel["evidence"] for part in ix[k]["spans"])
                and ((rel["type"] == "title" and obj["kind"] == "group"
                      and not obj.get("measurements") and obj["evidence"] == [mark])
                     or (rel["type"] == "person_status" and rel["value"]["code"] == "deceased"
                         and rel["evidence"] == [mark] and obj["measurements"]
                         and obj["participants"][0]["ref"] != pid)), "changed title or status")
    else:
        require(obj.get("measurements") and mode in {"caption", "source"}
                and (mode != "source" or (literal[mark] == person["literal"]
                     and literal[mark] == person["search_form"] + "-ta")),
                "different posting or source rubric")


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["person"] for s in plan}), "duplicate caption")
    for s in plan:
        _check(record, s, ix, text, lines)
    editor = RecordBuilder._for_edit(record, original, namespace="captionperson")
    changes = []
    for s in plan:
        pid, host, mode, mark = s["person"], s["host"], s["mode"], s["mark"]
        refs = [mark, *ix[pid]["evidence"], *ix[host]["evidence"]]
        if mode == "nominal":
            key = editor.add("relations", dict(subject_id=pid, object_id=host,
                             type="nominal_association", evidence=[mark]), "rel")
            fields = ["subject_id", "object_id"]
        elif mode == "scope":
            key = s["attribute"]
            ix[key]["scope_refs"] = [host]
            fields = ["scope_refs"]
            refs.extend(ix[key]["evidence"])
        else:
            key = editor.new_id("link")
            role = "source" if mode in {"source", "receipt"} else "associated_person"
            if mode == "receipt":
                refs.extend(ix[s["receipt"]]["evidence"])
            ix[host].setdefault("participants", []).append(
                dict(id=key, ref=pid, role=role, evidence=[mark]))
            fields = ["ref", "role"]
        targets = [dict(record_id=key, field="/" + field) for field in fields]
        conditions = {"reading_marks": ix[s["marks"]]["reading_marks"]} if s.get("marks") else {}
        q = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           s["reason"], list(dict.fromkeys(refs)),
                           premise_refs=[ix[c]["reasoning_ref"] for c in s["claims"]], **conditions)
        changes.append(dict(id=key, assessment=q, host=host, mode=mode, person=pid))
    return changes
