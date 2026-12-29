"""Treat a local u4 quantity as a possible calendar position or extent."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, written_coefficient


def decisions():
    return decisions_for("day_extents", key="claim")


def binding(record, index, step):
    q = index[step["claim"]]
    note = index[q["reasoning_ref"]]
    host = index[step["entry"]]
    date = index[step["date"]]
    refs = set(date["evidence"] + note["evidence_refs"] + host["evidence"])
    for m in host.get("measurements") or ():
        refs.update(m["evidence"])
    return digest(encode([record["document"]["source_id"], record["document"]["source_version"],
                          host, date, q, note, [index[v] for v in sorted(refs)], step["line"],
                          step["number"], step["subject"]]))


def _check(record, index, lines, step):
    q, host, date, link = (index[step[k]] for k in ("claim", "entry", "date", "link"))
    day = dict(record_id=date["id"], field="/day")
    n, number = step["line"], step["number"]
    require(q["targets"] == [day] and q["support"] in {"ambiguous", "unresolved"}
            and q["null_reason"] == "unresolved" and "reading_marks" not in q
            and date in record["document"]["dates"] and date["kind"] == "calendar"
            and set(date) == {"id", "kind", "day", "evidence"} and date["day"] is None
            and host in record["entries"] and host["kind"] in {"detail", "group", "total"}
            and link in host["dates"] and link["role"] == "reference_date"
            and link["ref"] == date["id"]
            and (link["evidence"] == date["evidence"] or
                 (record["document"]["source_id"] == "P108498" and link["evidence"] == ["ev259"]
                  and date["evidence"] == ["ev260"] and index["ev259"]["spans"]
                  == [dict(line=76, token_start=0, token_end=4)]))
            and [date_link for e in record["entries"] for date_link in e.get("dates") or () if date_link["ref"] == date["id"]] == [link]
            and not any(t["record_id"] in {date["id"], link["id"]}
                        for other in record["qualifications"] if other != q for t in other["targets"])
            and step["pin"] == binding(record, index, step), "changed local timing assessment")
    options = q.get("alternatives", {}).get("options", [])
    require(not q.get("alternatives", {}).get("exhaustive")
            and [o["assignments"] for o in options] in ([], [[dict(target=day, value=number)]],
                 [[dict(target=day, value=number)], [dict(target=day, value=None)]])
            and all(set(o) == {"id", "assignments"} for o in options), "changed day proposal")
    ref, = date["evidence"]
    span, = index[ref]["spans"]
    words = line_tokens(lines[n - 1])
    i = words.index("u4")
    end = span["token_end"]
    require(span["line"] == n and span["token_start"] <= i < end
            and words[i + 1:end] and words[end - 1].endswith("-kam")
            and written_coefficient(" ".join(words[i + 1:end]), "u4") == number
            and 1 <= number <= 30, "changed numeral or ordinal ending")
    if step["subject"] == host["id"]:
        require(host["kind"] == "group" and not host.get("measurements")
                and words[:i] == ["udu", "ba-ur4"], "different shearing event")
    else:
        item, = host["items"]
        amount, = host["measurements"]
        require(item["id"] == amount["subject_ref"] == step["subject"]
                and item["type_id"] in {"flour", "oil", "beer", "sheep"}
                and amount["function"] == "amount" and amount["adopted"]
                and (item["type_id"] != "sheep" or words[:i] == ["udu", "ba-ur4"]),
                "changed amount or timing subject")
    return host, q, link, day, i, end


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len({s["entry"] for s in plan}) == len(plan), "repeated temporal host")
    checked = [_check(record, index, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="extent")
    changes = []
    for step, (host, q, link, day, first, end) in zip(plan, checked, strict=True):
        n, number = step["line"], step["number"]
        ref = editor.anchor(n, first, end)
        term = dict(id=editor.new_id("term"), evidence=[ref], number=str(number), op="add", unit="u4")
        mid = editor.new_id("measure")
        host.setdefault("measurements", []).append(dict(
            id=mid, evidence=[ref], adopted=None, function="duration", subject_ref=step["subject"],
            expression=dict(id=editor.new_id("expr"), rule="native_vector", terms=[term])))
        duration = editor.add("dates", dict(evidence=[ref], kind="duration", measurement_ref=mid), "date")
        targets = [day, dict(record_id=mid, field="/adopted"),
                   dict(record_id=link["id"], field="/role"), dict(record_id=link["id"], field="/ref")]
        original_options = q.get("alternatives", {}).get("options", [])
        keys = [o["id"] for o in original_options]
        while len(keys) < 2:
            keys.append(editor.new_id("option"))
        amount = dict(components=dict(u4=str(number)), dimension="time", standard_ref=None)
        values = [(number, None, link["role"], link["ref"]), (None, amount, "duration", duration)]
        options = [dict(id=key, assignments=[dict(target=t.copy(), value=v)
                    for t, v in zip(targets, row, strict=True)]) for key, row in zip(keys, values, strict=True)]
        q.update(targets=targets, alternatives=dict(exhaustive=False, options=options))
        link.update(role=None, ref=None)
        note = index[q["reasoning_ref"]]
        note["evidence_refs"] = list(dict.fromkeys([*note["evidence_refs"], ref]))
        carrier = editor.qualify(
            [dict(record_id=step["date"], field="/kind"), dict(record_id=duration, field="/kind"),
             dict(record_id=mid, field="/function")], "ambiguous", ["meaning", "permitted_use"],
            f"The u4 expression on line {n} can mark day {number} or a span of {number} days. "
            "The two forms carry the respective possibilities for this posting. Neither interpretation "
            "supplies a daily multiplier or an independently dated event.",
            list(dict.fromkeys([*note["evidence_refs"], *host["evidence"]])))
        changes.append(dict(id=q["id"], carrier=carrier, link=link["id"], day=step["date"],
                            duration=duration, measurement=mid))
    return changes
