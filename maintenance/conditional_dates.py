"""Condition calendar links on the corresponding temporal interpretation."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index, written_coefficient


def decisions():
    return decisions_for("conditional_dates", key="claim")


def binding(record, index, step):
    q = index[step["claim"]]
    note = index[q["reasoning_ref"]]
    date = index[step["date"]]
    m = index[step["measure"]]
    hosts = [e for e in record["entries"] if any(date_link["ref"] in step["dates"]
                                               for date_link in e.get("dates") or ())]
    refs = set(date["evidence"] + note["evidence_refs"] + m["evidence"])
    refs.update(r for z in m["expression"]["terms"] for r in z["evidence"])
    return digest(encode([record["document"]["source_id"], record["document"]["source_version"],
                          q, note, date, m, hosts, [index[v] for v in sorted(refs)], step["dates"]]))


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    require(plan and len({s["claim"] for s in plan}) == len(plan), "repeated temporal claim")
    pending = []
    for step in plan:
        q, date, m = (ix[step[k]] for k in ("claim", "date", "measure"))
        dates = step["dates"]
        shared = len(dates) == 2
        role_held = record["document"]["source_id"] == "P100899"
        links = [date_link for e in record["entries"] for date_link in e.get("dates") or () if date_link["ref"] in dates]
        require(q["support"] == "ambiguous" and q["null_reason"] == "unresolved"
                and date["kind"] == "calendar" and date["day"] is None
                and dates[0] == date["id"] and date in record["document"]["dates"]
                and len(dates) in (1, 2) and len(links) == (16 if shared else 1)
                and all(date_link["role"] == (None if role_held else "reference_date")
                        and date_link["evidence"] == m["evidence"] for date_link in links)
                and not any(t["record_id"] in set(dates) | {m["id"]} | {date_link["id"] for date_link in links}
                            for other in record["qualifications"] if other != q for t in other["targets"])
                and step["pin"] == binding(record, ix, step), "changed interpretation or link scope")
        if shared:
            require(record["document"]["source_id"] == "P128559"
                    and ix[dates[1]]["kind"] == "duration"
                    and ix[dates[1]]["measurement_ref"] == m["id"] and m["function"] == "duration",
                    "different shared caption")
            for entry in record["entries"]:
                pair = [date_link for date_link in entry.get("dates") or () if date_link["ref"] in dates]
                require(len(pair) == 2 and {date_link["ref"] for date_link in pair} == set(dates)
                        and all(encode(record).count(encode(date_link["id"]).rstrip()) == 1 for date_link in pair),
                        "changed shared temporal attachment")
        else:
            require(m["function"] is None, "changed alternative function")
        term, = m["expression"]["terms"]
        n = int(term["number"])
        require(m["adopted"] is None and term["unit"] == "u4" and term["op"] == "add"
                and written_coefficient(" ".join(text[r] for r in term["evidence"]), "u4") == n
                and m["evidence"][0] in date["evidence"], "changed numeral or witness")
        day = dict(record_id=date["id"], field="/day")
        value = dict(record_id=m["id"], field="/adopted")
        function = dict(record_id=m["id"], field="/function")
        targets = [day, value] if shared else [day, value, function]
        if role_held:
            targets.append(dict(record_id=links[0]["id"], field="/role"))
        require(set((t["record_id"], t["field"]) for t in q["targets"]) ==
                {(t["record_id"], t["field"]) for t in targets},
                "unexpected competing target")
        cases = q["alternatives"]
        require(not cases["exhaustive"] and len(cases["options"]) == 2, "changed possibility set")
        days = []
        for option in cases["options"]:
            vals = {x["target"]["field"]: x["value"] for x in option["assignments"]}
            is_day = vals.get("/day") == n
            amount = dict(components=dict(u4=str(n)), dimension="time", standard_ref=None)
            require(all(x["target"] in q["targets"] for x in option["assignments"])
                    and vals.get("/day") == (n if is_day else None)
                    and vals.get("/adopted") == (None if is_day else amount)
                    and (not role_held or vals["/role"] == ("reference_date" if is_day else None))
                    and (shared or vals.get("/function") == (None if is_day else "duration")),
                    "changed day and duration pair")
            days.append(is_day)
        require(set(days) == {True, False}, "missing temporal choice")
        pending.append((q, links, days))
    editor = RecordBuilder._for_edit(record, original, namespace="calendar_choice")
    edits = []
    for step, (q, links, days) in zip(plan, pending, strict=True):
        for option in q["alternatives"]["options"]:
            assigned = [a["target"] for a in option["assignments"]]
            for target in q["targets"]:
                if target not in assigned:
                    option["assignments"].append(dict(target=target.copy(), value=None))
        retired = []
        if len(step["dates"]) == 2:
            for entry in record["entries"]:
                for link in list(entry["dates"]):
                    if link["ref"] == step["dates"][1]:
                        retired.append(link["id"])
                        entry["dates"].remove(link)
            links = [date_link for date_link in links if date_link["id"] not in retired]
        for link in links:
            for field in ("role", "ref"):
                target = dict(record_id=link["id"], field="/" + field)
                if target in q["targets"]:
                    continue
                q["targets"].append(target)
                for option, is_day in zip(q["alternatives"]["options"], days, strict=True):
                    value = link[field] if is_day else None
                    if not is_day and retired:
                        value = "reference_date" if field == "role" else step["dates"][1]
                    option["assignments"].append(dict(target=target.copy(), value=value))
            link.update(role=None, ref=None)
        carrier = editor.qualify(
            [dict(record_id=k, field="/kind") for k in step["dates"]]
            + ([dict(record_id=step["measure"], field="/function")] if len(step["dates"]) == 2 else []),
            "ambiguous", ["meaning", "permitted_use"],
            "The calendar form carries a possible day reading only. The alternative time quantity "
            "belongs to the duration reading. The same u4 expression gives neither two independent "
            "dates nor a separate daily rate.",
            ix[q["reasoning_ref"]]["evidence_refs"].copy())
        edits.append(dict(id=q["id"], carrier=carrier, links=[date_link["id"] for date_link in links], retired=retired))
    return edits
