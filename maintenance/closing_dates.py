"""Reproduce the documentary scope of selected movement and obligation clauses."""

from .storage import decisions_for, require
from .validator.common import local_index


def decisions():
    return decisions_for("closing_dates", key=0)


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
        link = dict(id=name, role="document_date", ref=ref, evidence=list(date["evidence"]))
        entry["dates"] = [link]
        result.append(dict(id=key, link=name, ref=ref, reason=reason))
    return result
