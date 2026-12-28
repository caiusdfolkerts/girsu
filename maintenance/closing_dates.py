"""Attach closing dates only within the independently assessed documentary scope."""

import re

from .storage import decisions_for, require
from .validator.common import local_index


def decisions():
    return decisions_for("closing_dates", key=0)


def statements(record, plan, original):
    """Check selected statements, including those sharing a line with their date."""
    index = local_index(record)
    text = original.decode("utf-8").splitlines()

    def lines(obj):
        return sorted({s["line"] for ref in obj["evidence"] for s in index[ref]["spans"]})

    held = {t["record_id"] for q in record["qualifications"] for t in q["targets"]
            if q["support"] != "well_supported" or t.get("field") == "/dates"}
    require(len({step[0] for step in plan}) == len(plan), "repeated statement")
    actions = []
    for key, ref, clause, closing, reason in plan:
        entry, date = index[key], index[ref]
        action = entry.get("action") or {}
        part = index[entry["part_id"]]
        local = [e for e in record["entries"]
                 if e["part_id"] == part["id"] and e["kind"] != "calculation"]
        postings = [e for e in local if e.get("measurements")]
        require(entry in local and not entry.get("measurements") and "dates" not in entry
                and any(entry.get(k) for k in ("action", "places", "participants", "purposes"))
                and "closing_" + key not in index and reason.strip()
                and held.isdisjoint([key, ref, action.get("id")]),
                f"{key}: changed or disputed statement")
        require(clause == lines(entry) and closing == lines(date) and max(clause) <= max(closing)
                and part["kind"] in {"tablet", "envelope"} and date["kind"] == "calendar",
                f"{key}: unexpected documentary evidence")
        source_lines = {i for span in part["line_ranges"] for i in range(span["start"], span["end"])}
        require(source_lines.issuperset(clause + closing)
                and not any(re.match(r"^\s*\d", text[i - 1]) for i in source_lines if i > max(closing)),
                f"{key}: expected a closing date on the same witness")
        require(postings and all(any(link["role"] == "document_date" and link["ref"] == ref
                                     for link in e.get("dates") or ()) for e in postings)
                and all(link["ref"] == ref for e in local for link in e.get("dates") or ()
                        if link["role"] == "document_date"),
                f"{key}: inconsistent documentary scope")
        actions.append((entry, date, reason))
    return [_attach(*args) for args in actions]


def _attach(entry, date, reason):
    key, ref = entry["id"], date["id"]
    name = "closing_" + key
    entry["dates"] = [dict(id=name, role="document_date", ref=ref, evidence=list(date["evidence"]))]
    return dict(id=key, link=name, ref=ref, reason=reason)


def measurements(record, plan, original):
    return repair(record, plan, original, measured=True)


def repair(record, plan, original=None, *, measured=False):
    index = local_index(record)
    entries = {e["id"]: e for e in record["entries"]}
    dates = {d["id"]: d for d in record["document"]["dates"]}
    documented = {(e["part_id"], link["ref"]) for e in entries.values()
                  for link in e.get("dates") or () if link["role"] == "document_date"}
    held = {t["record_id"] for q in record["qualifications"] if q["support"] != "well_supported"
            for t in q["targets"]}

    def lines(obj):
        return [s["line"] for ref in obj["evidence"] for s in index[ref]["spans"]]

    result = []
    for key, ref, reason in plan:
        entry, date = entries[key], dates[ref]
        action = entry.get("action") or {}
        name = "closing_" + key
        if measured:
            eligible = entry["kind"] in {"detail", "group"} and entry.get("measurements")
        else:
            eligible = not entry.get("measurements") and action.get("state") in {"stated", "intended", "owed"}
        require(eligible and reason.strip() and name not in index and not entry.get("dates")
                and not held.intersection((key, ref, action.get("id"))),
                f"{key}: changed or disputed statement")
        require(date["kind"] in {"calendar", "relative"}
                and (entry["part_id"], ref) in documented and max(lines(entry)) < min(lines(date)),
                f"{key}: expected a later documentary date on the same witness")
        result.append(_attach(entry, date, reason))
    return result
