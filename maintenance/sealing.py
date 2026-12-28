"""One reported seal application per adjudicated body clause.

A named documentary party need not be the person who applied the seal.
Neither a bare marker nor an owner in an attached legend implies this act.
"""

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("sealing", key="line")


_VERBS = {"ib2-ra", "i3-ib2-ra", "ib2#-ra", "ib2-ra#"}
_MARKERS = {"kiszib3", "kiszib3#"}
_DONE = "source_asserts_completed"


def _target(key, path):
    return dict(record_id=key, field="/" + path)


def _clause(lines, step):
    start, end = step["start"], step["line"]
    require(1 <= start <= end <= len(lines) and end - start <= 2, "check seal clause limits")
    rows = {}
    for i in range(start, end + 1):
        line = lines[i - 1].strip()
        if line == "@reverse":
            continue
        tokens = line_tokens(line)
        require(tokens and line[0].isdigit(), "check continuity of seal clause")
        rows[i] = tokens
    require(start in rows and end in rows and rows[start][0] in _MARKERS
            and rows[end][-1] in _VERBS and len(rows[start]) > 1
            and [" ".join(words) for words in rows.values()] == step["words"],
            "check wording of named sealing clause")
    return rows


def _check(record, index, step, rows):
    head, line = step["start"], step["line"]
    name = index[step["mention"]]
    part = index[name["part_id"]]
    require(part["kind"] in {"tablet", "envelope"}
            and name["kind"] in {"person", "unnamed_role_holder"}
            and any(span["start"] <= head and line < span["end"]
                    for span in part["line_ranges"]), "check documentary party and witness")
    key, = name["evidence"]
    require(index[key]["spans"] == [dict(line=head, token_start=1, token_end=2)]
            and name["literal"] == rows[head][1] and name["literal"] not in _VERBS,
            "check occurrence after seal marker")
    pairs = [(e, p) for e in record["entries"] for p in e.get("participants", [])
             if p["ref"] == name["id"]]
    require(pairs and [[e["id"], p["id"], p["role"], p.get("native_label")]
                       for e, p in pairs] == step["links"]
            and len({e["id"] for e, p in pairs}) == len(pairs),
            "check documentary party scope")
    for e, p in pairs:
        require(e["part_id"] == name["part_id"]
                and (p["role"] == "document_party"
                     or (p["role"] == "unclassified" and p["native_label"].startswith("kiszib3"))
                     or (p["role"] == "referenced_document_party" and rows[line][-1] == "i3-ib2-ra"))
                and any(z["line"] == head for ev in p["evidence"] for z in index[ev]["spans"]),
                "check current seal attribution")
    actions = []
    for e in record["entries"]:
        a = e.get("action")
        if a and a["type"] == "other" and any(
                z["line"] == line for key in a["evidence"] for z in index[key]["spans"]):
            actions.append(e["id"])
    host = step["host"]
    require(actions == ([host] if host and step["prior"]["type"] == "other" else []),
            "check for an existing sealing act")
    if host:
        e = index[host]
        a = e["action"]
        require(e["part_id"] == name["part_id"] and not e.get("measurements")
                and a == step["prior"] and a["type"] in {"other", "reference"}
                and a["state"] in {"stated", _DONE}
                and any(z["line"] == line for ev in a["evidence"] for z in index[ev]["spans"])
                and (a["type"] != "other" or "ib2" in a["native_label"]),
                "check stage and separate sealing statement")
    links = {p["id"] for e, p in pairs}
    for q in record["qualifications"]:
        for target in q["targets"]:
            key, field = target["record_id"], target["field"]
            if (key in links or (host and key == step["prior"]["id"])
                    or (field == "/participants" and any(e["id"] == key for e, p in pairs))):
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and field != "/native_label", "retain unresolved documentary readings")
    if step["date"]:
        date = index[step["date"]]
        require(date["kind"] == "calendar"
                and any(e["part_id"] == name["part_id"] and any(
                    d["role"] == "document_date" and d["ref"] == date["id"]
                    for d in e.get("dates", [])) for e in record["entries"]),
                "check existing documentary dating")
    return pairs


def _scope(editor, name, entries, cue, full):
    """Keep the original documentary context and the act on one named occurrence."""
    found = [rel for rel in editor.record["relations"] if rel["type"] == "unclassified"
             and rel["subject_id"] == name["id"] and "kiszib3" in rel["native_label"]
             and rel.get("scope_refs")]
    if found:
        rel, = found
        require(set(rel["scope_refs"]) <= set(entries) and rel["value"]["code"] == "unclassified"
                and not any(q["support"] != "well_supported" for q in editor.record["qualifications"]
                            for t in q["targets"] if t["record_id"] == rel["id"]),
                "check pre-existing native marker")
        rel["scope_refs"].extend(k for k in entries if k not in rel["scope_refs"])
        return rel["id"]
    marker = editor.literal([cue])
    return editor.add("relations", dict(type="unclassified", subject_id=name["id"],
                      scope_refs=entries, native_label=marker, evidence=full,
                      value=dict(code="unclassified", native_term=marker)), "rel")


def _apply(editor, index, step, rows, pairs):
    name = index[step["mention"]]
    start, end = step["start"], step["line"]
    cue = editor.anchor(start, 0, 1)
    verb = editor.anchor(end, len(rows[end]) - 1, len(rows[end]))
    full = [editor.anchor(n, 0, len(tokens)) for n, tokens in rows.items()]
    words = editor.literal([cue, verb])
    targets = []
    for e, p in pairs:
        if p["role"] != "document_party":
            p.pop("native_label", None)
            p["role"] = "document_party"
            targets.append(_target(p["id"], "role"))
    if step["host"]:
        entry = index[step["host"]]
        action = entry["action"]
        if action["type"] == "reference":
            action.update(type="other", native_label=words, evidence=[cue, verb])
        action["state"] = _DONE
    else:
        action = editor.action("other", _DONE, [cue, verb], native_label=words)
        entry = dict(id=editor.new_id("entry"), kind="detail", part_id=name["part_id"],
                     action=action, evidence=full)
        editor.record["entries"].append(entry)
    targets.extend([_target(action["id"], "type"), _target(action["id"], "state")])
    if not any(e is entry for e, _ in pairs):
        party = editor.link(name["id"], "document_party", full)
        entry.setdefault("participants", []).append(party)
        targets.extend([_target(party["id"], "role"), _target(party["id"], "ref")])
    refs = full + [cue, verb]
    if step["date"] and not entry.get("dates"):
        date = index[step["date"]]
        link = editor.link(date["id"], "document_date", date["evidence"])
        entry["dates"] = [link]
        targets.append(_target(link["id"], "ref"))
        refs.extend(date["evidence"])
    ids = list(dict.fromkeys([e["id"] for e, _ in pairs] + [entry["id"]]))
    marker = _scope(editor, name, ids, cue, full)
    targets.extend([_target(marker, "subject_id"), _target(marker, "scope_refs")])
    for key, old, new in step["notes"]:
        note = index[key]
        require(note["text"] == old and new.strip(), "check prior assessment")
        note["text"] = new
        note["evidence_refs"] = list(dict.fromkeys(note["evidence_refs"] + full))
    marks = [dict(condition="damaged", evidence_ref=k) for k in (cue, verb)
             if "#" in editor.literal([k])]
    options = dict(reading_marks=marks) if marks else {}
    assessment = editor.qualify(targets, "well_supported",
                               ["meaning", "evidence_dependence", "permitted_use"],
                               step["text"], list(dict.fromkeys(refs)), **options)
    return dict(id=entry["id"], action=action["id"], prior=step["prior"],
                links=step["links"], line=end, marker=marker, assessment=assessment)


def repair(record, plan, original):
    """Use exact reviewed clauses only. No physical actor or new amount is inferred."""
    editor = RecordBuilder._for_edit(record, original)
    index = local_index(record)
    require(plan and len({s["line"] for s in plan}) == len(plan)
            and len({s["mention"] for s in plan}) == len(plan), "repeated sealing decision")
    work = []
    for step in plan:
        rows = _clause(editor.lines, step)
        work.append((step, rows, _check(record, index, step, rows)))
    return [_apply(editor, index, *args) for args in work]
