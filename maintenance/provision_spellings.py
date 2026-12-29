"""Review individual marked names against ordered provision lists.

Each reading has its own comparison lines. Only local evidence supports
the posting links. The same spelling never joins bearers across texts.
"""

from copy import deepcopy

from .author import RecordBuilder
from .key_conditions import _conditioned
from .registry import comparison_witnesses as _sources
from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, line_tokens, local_index, source_lines


def decisions():
    return decisions_for("provision_spellings", key="claim", group="readings")


def binding(record, index, plan):
    # Limit the pin to the selected claims so independent revisions compose.
    claims = [index[s["claim"]] for s in plan["readings"]]
    names = {s["mention"] for s in plan["readings"]}
    links = [p for e in record["entries"] for p in e.get("participants") or []
             if p.get("ref") in names]
    objects = [index[t["record_id"]] for q in claims for t in q["targets"]]
    notes = [index[q["reasoning_ref"]] for q in claims]
    refs = {e for n in notes for e in n["evidence_refs"]}
    for obj in objects + links:
        refs.update(obj.get("evidence") or obj.get("designation") or [])
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], claims, objects, links,
                          notes, [index[k] for k in sorted(refs)],
                          {k: v for k, v in plan.items() if k != "pin"}]))


def _panel(lines, panel):
    # Panel lines are physical, ordered and may cross a surface break.
    numbers, line, token, checksum = panel
    require(len(numbers) >= 2 and sorted(set(numbers)) == numbers
            and 0 < numbers[0] <= line <= numbers[-1] <= len(lines)
            and line in numbers, "invalid provision panel")
    words = [line_tokens(lines[n - 1]) for n in numbers]
    row = words[numbers.index(line)]
    require(all(words) and digest(encode(words)) == checksum and 0 <= token < len(row),
            "different provision context")
    spans = [dict(line=n, token_start=0, token_end=len(tokens))
             for n, tokens in zip(numbers, words, strict=True)]
    return row[token], dict(line=line, token_start=token, token_end=token + 1), spans


def _comparisons(record, step):
    used = {record["document"]["source_id"]}
    used.update(d["source_id"] for d in record.get("supporting_sources", []))
    peers = []
    matches = 0
    for sid, version, panel in step["peers"]:
        raw = _sources().get((sid, version["sha256"]))
        require(sid not in used and raw and digest(raw) == version["sha256"]
                and len(raw) == version["bytes"] and version["encoding"] == "utf-8"
                and raw.split(maxsplit=1)[0] == ("&" + sid).encode(),
                "invalid provision comparison")
        used.add(sid)
        word, _, spans = _panel(source_lines(raw), panel)
        if word == step["key"]:
            matches += 1
        else:
            require(step["decision"] == "hold" and sid == "P145477"
                    and word == "da-ri2-a" and step["key"] == "ad-da-ri2",
                    "different comparison spelling")
        peers.append((sid, version, spans, raw))
    require(matches and len(peers) - matches == int(step["decision"] == "hold"),
            "missing positive or contrasting evidence")
    return peers


def _check(record, index, step, literal, lines):
    q = index[step["claim"]]
    note = index[q["reasoning_ref"]]
    m = index[step["mention"]]
    key = step["key"]
    word, span, context = _panel(lines, step["local"])
    conditions = _conditioned(word, key)
    require(m in record["mentions"] and m["kind"] == "person" and len(m["evidence"]) == 1
            and m["literal"] == literal[m["evidence"][0]] == word
            and index[m["evidence"][0]]["spans"] == [span]
            and conditions and conservative_search_form(word) == key,
            "changed name or marked reading")
    target = dict(record_id=m["id"], field="/search_form")
    require(step["decision"] in {"affirm", "adopt", "hold"} and step["reason"].strip()
            and q in record["qualifications"] and q["support"] in {"ambiguous", "unresolved"}
            and q["targets"][0] == target and not q.get("reading_marks")
            and not note["premise_refs"] and not note.get("supporting_evidence_refs")
            and not any(q["id"] in n["premise_refs"] for n in record["reasoning"])
            and not any(c != q and (c["reasoning_ref"] == note["id"]
                        or any(t in c["targets"] for t in q["targets"]))
                        for c in record["qualifications"]), "competing or changed qualification")
    if step["decision"] == "adopt":
        opts = q.get("alternatives", {}).get("options", [])
        require(m["search_form"] is None and q["targets"] == [target]
                and q.get("null_reason") in {"unresolved", "unreadable"}
                and len(opts) == 1 and q["alternatives"]["exhaustive"] is False
                and opts[0]["assignments"] == [dict(target=target, value=key)],
                "not a single matching spelling proposal")
    else:
        require(m["search_form"] == key and q["support"] == "ambiguous"
                and not ({"alternatives", "null_reason"} & q.keys()), "changed active spelling")
    others = q["targets"][1:]
    require(bool(others) == bool(step.get("attachment"))
            and all((t["field"] == "/ref" and index[t["record_id"]].get("ref") == m["id"]
                     and index[t["record_id"]].get("role") == "beneficiary")
                    or (t["field"] == "/entity_refs"
                        and index[t["record_id"]].get("entity_refs") == [m["id"]])
                    or (t == dict(record_id="item2", field="/type_id")
                        and record["document"]["source_id"] == "P145493"
                        and index["item2"]["type_id"] == "beer")
                    for t in others), "changed local attachment")
    return m, q, note, conditions, context, _comparisons(record, step)


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    work = deepcopy(record)
    ix = local_index(work)
    steps = plan["readings"]
    require(steps and len({s["mention"] for s in steps}) == len(steps)
            and len({s["claim"] for s in steps}) == len(steps)
            and binding(work, ix, plan) == plan["pin"], "changed provision review")
    checked = [_check(work, ix, s, literal, lines) for s in steps]
    editor = RecordBuilder._for_edit(work, original, namespace="provision")
    edits = []
    for step, (m, q, note, marks, context, peers) in zip(steps, checked, strict=True):
        target, *other = q["targets"]
        refs = list(dict.fromkeys([*note["evidence_refs"], *m["evidence"], editor.anchors(context)]))
        witnesses = [editor.supporting_anchor(sid, version, spans, original=raw)
                     for sid, version, spans, raw in peers]
        q["targets"] = [target]
        q["reading_marks"] = [dict(condition=c, evidence_ref=m["evidence"][0]) for c in marks]
        note.update(text=step["reason"], evidence_refs=refs, supporting_evidence_refs=witnesses)
        if step["decision"] == "hold":
            m["search_form"] = None
            option = dict(id=editor.new_id("candidate"),
                          assignments=[dict(target=target.copy(), value=step["key"])])
            q.update(null_reason="unresolved", alternatives=dict(exhaustive=False, options=[option]))
        else:
            q.pop("alternatives", None)
            q.pop("null_reason", None)
            q["support"] = "well_supported"
            m["search_form"] = step["key"]
        attachments = []
        if other:
            links = [t for t in other if t["field"] != "/type_id"]
            if len(links) != len(other):
                beer = [t for t in other if t["field"] == "/type_id"]
                attachments.append(editor.qualify(
                    beer, "ambiguous", list(q["impact"]),
                    "The beer reading on line 7 depends on marked kasz#. The written coefficients "
                    "are independent of that reading and of the name on the following line.",
                    list(dict.fromkeys([*ix["item2"]["designation"], *refs]))))
            support = "ambiguous" if step.get("provisional") else "well_supported"
            attachments.append(editor.qualify(links, support, list(q["impact"]),
                                              step["attachment"], list(refs)))
        edits.append(dict(claim=q["id"], mention=m["id"], decision=step["decision"],
                          witnesses=witnesses, attachments=attachments))
    editor.refresh()
    record.update(work)
    return edits
