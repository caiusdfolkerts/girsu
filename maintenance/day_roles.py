"""Rebind individually reviewed day clauses within a dated account."""

import re

from .storage import decisions_for, require
from .validator import local_index


def decisions():
    return decisions_for("day_roles", key=1)


def repair(record, plan, original):
    """Preserve the authority, placement, day value or hold and all other dates."""
    index = local_index(record)
    text = original.decode("utf-8").splitlines()
    guarded = {t["record_id"] for q in record["qualifications"] for t in q["targets"]
               if t["field"] in {"/role", "/ref"} or
               (t["field"] in {"/dates", "/kind"} and q["support"] != "well_supported")}

    def lines(obj):
        return {s["line"] for ref in obj["evidence"] for s in index[ref]["spans"]}

    require(len({step[1] for step in plan}) == len(plan), "repeated day link")
    edits = []
    for host, key, ref, prior, result, reason in plan:
        entry, link, day = index[host], index[key], index[ref]
        require(link in entry["dates"] and link["ref"] == ref and
                link["role"] == prior == "document_date" and
                result in {"entry_date", "reference_date"} and reason.strip() and
                guarded.isdisjoint([key, ref, host]),
                f"{key}: changed or disputed temporal link")
        here = lines(day)
        part = index[entry["part_id"]]
        require(part["kind"] == "tablet" and day["kind"] == "calendar" and
                "day" in day and not day.get("month_name") and not day.get("year_formula") and
                len(here) == 1 and here <= lines(link),
                f"{key}: expected isolated day authority")
        n, = here
        require(any(span["start"] <= n < span["end"] for span in part["line_ranges"]) and
                re.search(r"\bu4\b", text[n - 1]) and "zi-ga" not in text[n - 1],
                f"{key}: missing local day evidence")
        terminal = [index[d["ref"]] for d in entry["dates"]
                    if d["role"] == "document_date" and d["ref"] and d["ref"] != ref]
        closing = any(d["kind"] == "calendar" and ("month_name" in d or "year_formula" in d)
                      and all(i > n and any(b["start"] <= i < b["end"] for b in part["line_ranges"])
                              for i in lines(d)) for d in terminal)
        repeated = (result == "reference_date" and day["day"] == 15 and
                    "u4-sakar" in text[n - 1] and n < len(text) and
                    any(r.get("subject_id") == host and n + 1 in lines(r)
                        and r.get("native_label", "") in text[n]
                        and r.get("native_label") == "iti# 1(disz)-kam iti 1(u) 3(disz)-sze3"
                        for r in record["relations"]))
        require(closing or repeated, f"{key}: missing separate closure or recurrent scope")
        edits.append(dict(id=key, ref=ref, prior=prior, result=result, reason=reason))
    for edit in edits:
        index[edit["id"]]["role"] = edit["result"]
    return edits
