"""Distinguish local calendar postings from the common documentary close."""
import re

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("mixed_day_roles", key=0, group="days")


def _day(literal):
    match = re.search(r"(?<!\S)u4 (?:(?P<t>[12])\(u\) )?(?P<minus>la2 )?(?P<n>[1-9])\(disz\)-kam(?=\s|$)", literal)
    require(match is not None, "missing local ordinal")
    units = int(match["n"])
    return 10 * int(match["t"] or 0) + (-units if match["minus"] else units)


def repair(record, plan, original):
    doc = record["document"]
    index = local_index(record)
    text, _ = _witness(doc, original)
    form, close, days = plan["form"], plan["closing"], plan["days"]
    require(form.keys() <= {"kind", "month_name", "year_formula"}
            and form["kind"] == "calendar" and form["month_name"]
            and len({k for k in close}) == len(close)
            and [text[k] for k in close] == plan["closing_text"]
            and text[close[0]] == "iti " + form["month_name"]
            and (len(close) == 1 if "year_formula" not in form else
                 len(close) == 2 and text[close[1]] == form["year_formula"]
                 and text[close[1]].startswith("mu ")),
            "changed closing date")
    closing = dict(form, evidence=close)
    existing = [d["id"] for d in doc["dates"] if d == dict(closing, id=d["id"])]
    require(existing == ([plan["ref"]] if plan["ref"] else []), "changed closure authority")
    closing_lines = [sp["line"] for k in close for sp in index[k]["spans"]]
    require(len(days) >= 2 and len({d[1] for d in days}) == len(days)
            and [d[4] for d in days] == sorted({d[4] for d in days})
            and days[-1][4] < min(closing_lines) and plan["reason"].strip(),
            "expected prior distinct calendar postings")
    pending = []
    protected = set(existing)
    for key, value, ev, literal, line, hosts in days:
        date = index[key]
        require(date in doc["dates"] and date == dict(form, id=key, day=value, evidence=date["evidence"])
                and len(date["evidence"]) == len(close) + 1 and set(date["evidence"]) == set(close + [ev])
                and text[ev] == literal and _day(literal) == value
                and [sp["line"] for sp in index[ev]["spans"]] == [line],
                "changed local calendar occurrence")
        actual = [[e["id"], z["id"]] for e in record["entries"] for z in e.get("dates") or []
                  if z["ref"] == key]
        require(hosts and actual == hosts, "changed day applications")
        protected.add(key)
        for host, lid in hosts:
            entry, link = index[host], index[lid]
            part = index[entry["part_id"]]
            require(link["role"] == "document_date" and len(link["evidence"]) == len(set(link["evidence"]))
                    and set(link["evidence"]) in
                    (set(close), set(date["evidence"])) and part["kind"] == "tablet"
                    and all(any(sp["start"] <= n < sp["end"] for sp in part["line_ranges"])
                            for n in [line] + closing_lines)
                    and all(z["role"] != "document_date" or z == link for z in entry["dates"]),
                    "changed attachment or scope")
            protected.update([host, lid])
            pending.append((entry, link, date))
    require(len({e["id"] for e, _, _ in pending}) == len(pending), "multiple postings per host")
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["record_id"] in protected:
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and target["field"] not in {"/role", "/ref", "/dates"}, "qualified application")
        require(all(not (isinstance(a["value"], str) and a["value"] in protected)
                    for option in q.get("alternatives", {}).get("options", [])
                    for a in option["assignments"]), "alternative date")
    b = RecordBuilder._for_edit(record, original, namespace="postday")
    ref = plan["ref"] or b.add("dates", closing, "date")
    edits, targets = [], []
    for entry, link, date in pending:
        link["role"] = "entry_date"
        link["evidence"] = list(date["evidence"])
        terminal = b.link(ref, "document_date", close)
        entry["dates"].append(terminal)
        targets.extend([dict(record_id=link["id"], field="/role"),
                        dict(record_id=terminal["id"], field="/role"),
                        dict(record_id=terminal["id"], field="/ref")])
        edits.append(dict(id=link["id"], ref=date["id"], documentary=terminal["id"], closure=ref))
    if not existing:
        targets.extend(dict(record_id=ref, field="/" + field) for field in form if field != "kind")
    b.qualify(targets, "well_supported", ["meaning", "evidence_dependence"],
              plan["reason"], [d[2] for d in days] + close)
    return edits
