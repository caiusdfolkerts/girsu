"""Documentary dates of independently indexed measurements in a reviewed register."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index
from .validator.common import NUMBERED


def decisions():
    return decisions_for("measured_contexts", key="scope")


def _panels():
    for n, line in enumerate((9, 13, 18, 22, 28, 32, 38, 42, 49), 1):
        rows = [line, line + 1, line + 2] if n < 9 else [line, line + 1]
        yield (f"rel{2 * n}", f"e{29 + n}", rows, [65])


# The rows identify written postings, in the relation's order. Closing marks
# identify the calendar authorities in the order used by the dated statement.
REVIEWED = {
    "P102535": (
        "The single measuring clause at lines 33–34 follows the two faces of the field register. "
        "The stated areas and two controls belong to that register under its closing year.",
        ["q15", "q16"],
        [("rel21", "entry15", [5, 6, 7, 10, 11, 14, 15, 18, 19, 23, 26, 27, 30, 31], [37])]),
    "P110068": (
        "Each named measurer closes the field list on his own face with i3-gid2 and a year. "
        "The areas belong to that face's survey.",
        ["q3", "q5"],
        [("rel1", "entry12", [5, 6, 7, 8, 9], [11]),
         ("rel2", "entry13", [13, 14, 15, 16, 17, 18], [20])]),
    "P110506": (
        "The three five-month series each end in a named custody clause. The common receipt "
        "at lines 24–26 and year at line 27 document all three series. Each monthly reference "
        "keeps its own occurrence, including the intercalary months.",
        ["q2", "q3", "q4"],
        [("rel1", "entry16", [5, 6, 7, 8, 9, 11, 12, 13, 14, 16, 18, 19, 20, 21, 22], [27])]),
    "P114523": (
        "The seven barley lots precede their written recap and the common receipt for the bala "
        "personnel. The year at line 20 documents the list. The local month references remain "
        "distinct, including the shared month on the first two lots.",
        ["q2"],
        [("rel2", "entry8", [5, 7, 9, 10, 11, 12, 13], [20])]),
    "P131533": (
        "The personnel counts and their four written recaps precede one closing day, "
        "place and year clause. The closing day supplies documentary context for the register.",
        ["q10"],
        [("rel8", "e16", [5, 6, 8, 10, 11, 13, 15, 17, 18, 20, 21, 22, 23, 24], [25, 27])]),
    "P101968": (
        "All four barley postings precede the common receipt. The month after the receipt "
        "and the year on the edge document the receipt list. The local month on the first "
        "provision remains separate.",
        ["q4", "q18"],
        [("rel2", "e5", [5, 8, 10, 12], [20, 18])]),
    "P362341": (
        "The named farmer closes each field panel. The recorded area, furrow specification "
        "and grain figure belong to that panel in the account ending with the field recap, "
        "issue clause and year. The last panel combines area and furrow wording on one line.",
        ["q_paneldate1"],
        list(_panels())),
}

LOCAL_DATES = {
    "P101968": {"entry1": ("entry_date", "date2", 7)},
    "P110506": {f"entry{i}": ("reference_date", f"date{i}", n)
                for i, n in enumerate(REVIEWED["P110506"][2][0][2], 1)},
    "P114523": {f"entry{i}": ("reference_date", f"date{j}", n)
                for i, (j, n) in enumerate([(1, 8), (1, 8), (3, 9), (4, 10), (5, 11), (6, 12), (7, 13)], 1)},
}


def _plan(record, original):
    doc = record["document"]
    sid = doc["source_id"]
    require(sid in REVIEWED and doc["coverage"]["status"] == "complete", "different register")
    _, lines = _witness(doc, original)
    ix = local_index(record)
    entries = {e["id"]: e for e in record["entries"]}
    relations = {r["id"]: r for r in record["relations"]}
    dates = {d["id"]: d for d in doc["dates"]}
    reason, premises, panels = REVIEWED[sid]
    require(all(ix[k] in record["qualifications"] and ix[k]["support"] == "well_supported"
                and "alternatives" not in ix[k] for k in premises), "changed assessment")
    numbered = {i for i, line in enumerate(lines, 1) if NUMBERED.match(line)}

    def positions(obj):
        return {p["line"] for key in obj["evidence"] for p in ix[key]["spans"]}

    def tablet(entry):
        part = ix[entry["part_id"]]
        require(part in doc["parts"], "unknown part")
        if part["kind"] == "block":
            part = ix[part["parent_id"]]
        require(part in doc["parts"] and part["kind"] == "tablet" and part["parent_id"] is None,
                "different tablet")
        return part

    used = set()
    steps = []
    for scope, host, rows, closing in panels:
        rel = relations[scope]
        parent = entries[host]
        part = tablet(parent)
        local = {n for a in part["line_ranges"] for n in range(a["start"], a["end"])} & numbered
        links = parent["dates"]
        refs = [d["ref"] for d in links]
        require(rel["type"] == "unclassified" and rel["subject_id"] == host and rel["native_label"]
                and len(rel["scope_refs"]) == len(rows) and len(links) == len(closing)
                and len(set(refs)) == len(refs), "changed relation or closing")
        require(all(d["role"] == "document_date" and dates[d["ref"]]["kind"] == "calendar"
                    and positions(dates[d["ref"]]) == positions(d) == {n}
                    for d, n in zip(links, closing)), "changed documentary link")
        require(set(rows + closing) | positions(rel) | positions(parent) <= local
                and max(rows) < min(closing), "different physical panel")
        require(max(closing) == max(local) or (sid == "P110068" and closing == [11]
                                              and lines[11].strip() == "@reverse"),
                "different subscription")
        protected = {scope, host, *refs, *(d["id"] for d in links)}
        if parent.get("action"):
            protected.add(parent["action"]["id"])
        for key, n in zip(rel["scope_refs"], rows):
            entry = entries[key]
            anchor = positions(entry)
            require(key not in used and tablet(entry) == part and entry["kind"] in {"detail", "total", "subtotal"}
                    and anchor and min(anchor) == n and max(anchor) < min(closing) and anchor <= local
                    and entry.get("measurements")
                    and all(m.get("expression") and m["function"] in {"amount", "rate"}
                            and all(positions(term) == {n} for term in m["expression"]["terms"])
                            for m in entry["measurements"]), "changed measured posting")
            local_date = LOCAL_DATES.get(sid, {}).get(key)
            if local_date:
                role, ref, pos = local_date
                require(len(entry.get("dates") or ()) == 1, "changed local links")
                prior, = entry["dates"]
                require(prior["role"] == role and prior["ref"] == ref and ref not in refs
                        and dates[ref].get("month_name") and positions(dates[ref]) == positions(prior) == {pos},
                        "changed local month")
                protected.update([prior["id"], ref])
            else:
                require("dates" not in entry, "existing temporal claim")
            used.add(key)
        for q in record["qualifications"]:
            for target in q["targets"]:
                key, field = target["record_id"], target["field"].split("/")[1]
                require(not (key in rel["scope_refs"] and field in {"dates", "part_id", "kind"}),
                        "claimed posting scope")
                if key in protected:
                    require(q["support"] == "well_supported" and "alternatives" not in q,
                            "disputed closing or relation")
        rows_and_close = set(rows + closing) | positions(rel) | positions(parent)
        for key in rel["scope_refs"]:
            rows_and_close.update(positions(entries[key]))
            for existing in entries[key].get("dates") or ():
                rows_and_close.update(positions(existing))
        steps.append(dict(scope=scope, host=host, entries=rel["scope_refs"], refs=refs,
                          links=[d["id"] for d in links], premises=premises, reason=reason,
                          lines=[[n, line_tokens(lines[n - 1])] for n in sorted(rows_and_close)]))
    require(used == {k for k, e in entries.items() if e.get("measurements") and e["kind"] != "calculation"
                     and not any(date_link["role"] == "document_date" for date_link in e.get("dates") or ())},
            "incomplete measured class")
    pin = digest(encode(record))
    return [dict(step, pin=pin) for step in steps]


def repair(record, plan, original):
    require(plan and plan == _plan(record, original), "changed measured context")
    editor = RecordBuilder._for_edit(record, original, namespace="measuredate")
    ix = local_index(record)
    changes = []
    for step in plan:
        scope, host = step["scope"], step["host"]
        marks = [*ix[scope]["evidence"], *ix[host]["evidence"]]
        for key in step["links"] + step["refs"] + step["entries"]:
            marks.extend(ix[key]["evidence"])
        targets = []
        for key in step["entries"]:
            for ref in step["refs"]:
                link = editor.link(ref, "document_date", list(ix[ref]["evidence"]))
                ix[key].setdefault("dates", []).append(link)
                targets.append(dict(record_id=link["id"], field="/role"))
                changes.append(dict(id=key, link=link["id"], ref=ref, scope=scope))
        assessment = editor.qualify(targets, "well_supported", ["meaning", "permitted_use"],
                                    step["reason"], list(dict.fromkeys(marks)), step["premises"])
        for change in changes[-len(targets):]:
            change["assessment"] = assessment
    return changes
