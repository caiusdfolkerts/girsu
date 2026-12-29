"""Keep a disputed day and its calendar-only links in one local candidate."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, written_coefficient


def decisions():
    return decisions_for("panel_days", key="claim")


def binding(record, index, step):
    q = index[step["claim"]]
    date = index[step["date"]]
    note = index[q["reasoning_ref"]]
    hosts = [e for e in record["entries"] if any(date_link["ref"] == date["id"] for date_link in e.get("dates") or ())]
    refs = set(date["evidence"] + note["evidence_refs"])
    for e in hosts:
        refs.update(e["evidence"])
        for date_link in e["dates"]:
            refs.update(date_link["evidence"])
    context = []
    if "context" in step:
        obj = index[step["context"]]
        context.append(obj)
        if "reasoning_ref" in obj:
            context.append(index[obj["reasoning_ref"]])
    return digest(encode([record["document"]["source_id"], record["document"]["source_version"],
                          date, q, note, hosts, context, [index[r] for r in sorted(refs)], step["number"]]))


def _check(record, index, lines, step):
    sid = record["document"]["source_id"]
    q = index[step["claim"]]
    date = index[step["date"]]
    day = dict(record_id=date["id"], field="/day")
    n = step["number"]
    links = [date_link for e in record["entries"] for date_link in e.get("dates") or () if date_link["ref"] == date["id"]]
    require(q["support"] in {"ambiguous", "unresolved"} and q["null_reason"] == "unresolved"
            and date["kind"] == "calendar" and date["day"] is None and date in record["document"]["dates"]
            and step["pin"] == binding(record, index, step)
            and links and [date_link["id"] for date_link in links] == step["links"]
            and all(date_link["role"] == ("entry_date" if sid == "P117014" else "reference_date") for date_link in links)
            and all(t["record_id"] not in {date["id"], *step["links"]}
                    for c in record["qualifications"] if c != q and c["id"] != step.get("context")
                    for t in c["targets"]), "changed calendar scope")
    anchor, = date["evidence"]
    span, = index[anchor]["spans"]
    words = line_tokens(lines[span["line"] - 1])[span["token_start"]:span["token_end"]]
    require(words.count("u4") == 1 and words[-1].endswith("-kam")
            and written_coefficient(" ".join(words[words.index("u4") + 1:]), "u4") == n
            and 1 <= n <= 30, "changed temporal number")
    for link in links:
        ref, = link["evidence"]
        covering, = index[ref]["spans"]
        require(covering["line"] == span["line"] and covering["token_start"] <= span["token_start"]
                and covering["token_end"] >= span["token_end"], "detached date reference")
    existing = q.get("alternatives", {})
    options = existing.get("options", [])
    require(not existing.get("exhaustive") and len(options) <= 2
            and all(set(o) == {"id", "assignments"} for o in options), "changed proposal set")
    if sid == "P117014":
        month = dict(record_id=date["id"], field="/month_number")
        other = index[step["context"]]
        require(words == ["iti?", "7(disz)", "u4", "5(disz)-kam"]
                and date["month_number"] is None and q["targets"] == [month, day]
                and [o["assignments"] for o in options] == [[dict(target=month, value=7),
                                                               dict(target=day, value=5)]]
                and other["targets"] == [dict(record_id="date1", field="/year_formula"),
                                         dict(record_id="link3", field="/ref"),
                                         dict(record_id="link4", field="/ref")]
                and other["support"] == "well_supported" and "alternatives" not in other,
                "changed month and day proposal")
    else:
        require(set(date) == {"id", "kind", "day", "evidence"}
                and [o["assignments"] for o in options] in ([], [[dict(target=day, value=n)]],
                     [[dict(target=day, value=n)], [dict(target=day, value=None)]]),
                "different calendar candidate")
        if sid == "P128504":
            m = index[step["context"]]
            require(q["targets"] == [day, dict(record_id=m["id"], field="/function")]
                    and m["function"] is None and not options
                    and m["adopted"] == dict(components={"atf:u4": str(n)}, dimension="time",
                                             standard_ref=None), "changed native time carrier")
        else:
            require(q["targets"] == [day] and "context" not in step, "changed day target")
    return q, date, links, day


def repair(record, plan, original):
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["claim"] for s in plan}), "repeated panel decision")
    checked = [_check(record, ix, lines, s) for s in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="panel_day")
    edits = []
    for step, (q, date, links, day) in zip(plan, checked, strict=True):
        if "alternatives" not in q:
            q["alternatives"] = dict(exhaustive=False, options=[
                dict(id=editor.new_id("option"), assignments=[dict(target=day.copy(), value=step["number"])])])
        if "month_number" in date:
            ix[step["context"]]["targets"].pop()
        for link in links:
            for field in ("role", "ref"):
                target = dict(record_id=link["id"], field="/" + field)
                q["targets"].append(target)
                for option in q["alternatives"]["options"]:
                    adopted = any(a["target"] == day and a["value"] is not None
                                  for a in option["assignments"])
                    option["assignments"].append(dict(target=target.copy(),
                                                       value=link[field] if adopted else None))
            link.update(role=None, ref=None)
        carrier = editor.qualify(
            [dict(record_id=date["id"], field="/kind")], "ambiguous", ["meaning", "permitted_use"],
            "The calendar form carries a possible reading of this temporal expression. "
            "The written context alone does not establish a calendar attachment or assign an elapsed "
            "period to a specific amount. The associated postings keep their independent quantities.",
            list(dict.fromkeys([*ix[q["reasoning_ref"]]["evidence_refs"], *date["evidence"]])))
        edits.append(dict(id=q["id"], carrier=carrier, links=step["links"]))
    return edits
