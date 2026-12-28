"""One shared month over five ranges, and two shearing ordinals of uncertain reference."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("calendar_scope", key="id")


def _ranges(record, original, step, index, text):
    month = index[step["id"]]
    name, anchor = month["month_name"], step["anchor"]
    dates = record["document"]["dates"]
    require(record["document"]["source_id"] == "P132763" and month in dates
            and anchor in month["evidence"] and text[anchor] == "iti " + name == "iti amar-a-a-si"
            and len(dates) == 16 and len(step["ranges"]) == 5, "changed closing month")
    refs, targets = [anchor], []
    for key, evidence, literal in step["ranges"]:
        period = index[key]
        require(period in dates and period["kind"] == "interval" and period["evidence"] == [evidence]
                and text[evidence] == literal and literal in ("u4 1(disz)-kam u4 3(u)-sze3",
                "u4 1(disz)-kam [u4 3(u)-sze3]"), "changed service period")
        hosts = [e for e in record["entries"] if any(link["ref"] == key and
                 link["role"] == "service_period" for link in e.get("dates") or [])]
        require(hosts and all(any(link["ref"] == month["id"] and link["role"] == "document_date"
                for link in e["dates"]) for e in hosts), "missing common date")
        refs.append(evidence)
        for part, day in (("start_ref", 1), ("end_ref", 30)):
            ref = period[part]
            target = dict(record_id=ref, field="/month_name")
            require(index[ref] in dates and index[ref] == dict(id=ref, kind="calendar", day=day,
                    evidence=[evidence], month_name=name) and target not in targets
                    and not any(target in q["targets"] for q in record["qualifications"]),
                    "changed endpoint or qualified month")
            targets.append(target)
    for target in targets:
        index[target["record_id"]]["evidence"].append(anchor)
    editor = RecordBuilder._for_edit(record, original, namespace="ranges")
    claim = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence"],
                           step["text"], refs)
    return [dict(id=month["id"], claim=claim, targets=targets)]


def _shearing(record, step, index, text):
    date, day = index[step["id"]], step["day"]
    q = index[step["claim"]]
    note = index[q["reasoning_ref"]]
    target = dict(record_id=date["id"], field="/day")
    links = [a for e in record["entries"] for a in e.get("dates") or [] if a["ref"] == date["id"]]
    require(date in record["document"]["dates"] and date["kind"] == "calendar"
            and set(date) == {"id", "kind", "day", "evidence"} and day == date["day"] in (1, 7)
            and [text[k] for k in date["evidence"]] == [f"u4 {day}(disz)-kam"]
            and [text[k] for k in note["evidence_refs"]] == [f"udu ba-ur4 u4 {day}(disz)-kam"]
            and q["support"] == "ambiguous" and "null_reason" not in q and "alternatives" not in q
            and [c for c in record["qualifications"] if target in c["targets"]
                 or c["reasoning_ref"] == note["id"]] == [q] and target in q["targets"]
            and step["option"] not in index and digest(encode([q, note, links])) == step["binding"],
            "changed shearing ordinal, ambiguity or scope")
    option = dict(id=step["option"], assignments=[dict(target=dict(target), value=day)])
    if q["targets"] != [target]:
        # Only the day belongs to the option. A held branch clears every
        # target, including any independently applicable document links.
        expected = [dict(record_id=date["id"], field="/kind"), target]
        expected.extend(dict(record_id=z["id"], field="/role") for z in links)
        require(q["targets"] == expected and "q_shearing_day" not in index,
                "changed document scope")
        q["targets"].remove(target)
        q = dict(id="q_shearing_day", targets=[target], reasoning_ref=note["id"],
                 support=q["support"], impact=list(q["impact"]))
        record["qualifications"].append(q)
    date["day"] = None
    q.update(null_reason="unresolved", alternatives=dict(exhaustive=False, options=[option]))
    note["text"] = step["text"]
    return [dict(id=date["id"], claim=q["id"], prior=day, option=option["id"])]


def repair(record, plan, original):
    text, _ = _witness(record["document"], original)
    index = local_index(record)
    require(len(plan) == 1 and plan[0]["text"].strip(), "missing calendar assessment")
    step, = plan
    if "ranges" in step:
        return _ranges(record, original, step, index, text)
    return _shearing(record, step, index, text)
