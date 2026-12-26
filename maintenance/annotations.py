"""Narrow repairs to the scope and wording of existing V1 assessments."""

from collections import defaultdict
from functools import cache
from pathlib import Path
import re

from .storage import digest, encode, require
from .validator import _witness
from .validator.common import local_index


_DATE_NOTE = ("The supplied damaged/restored/queried date spelling is adopted as this source’s "
              "native documentary dating reference, with those exact editorial dependencies retained. "
              "No missing absolute year, month, day or numerical date is reconstructed.")
_MARKED = re.compile(r"[#!?<>\[\]…*]|\.\.\.|\bx\b")


def date_notes(record, original):
    """Remove a stock claim of damaged spelling only on unmarked date lines."""
    positions = {t["id"]: i for i, t in enumerate(record["reasoning"]) if t["text"] == _DATE_NOTE}
    if not positions:
        return []
    document = record["document"]
    _, lines = _witness(document, original)
    locations = {e["id"]: [s["line"] for s in e["spans"]] for e in document["evidence"]}
    dates = {d["id"]: d for d in document["dates"]}
    users = defaultdict(list)
    for q in record["qualifications"]:
        users[q["reasoning_ref"]].append(q)
    changes = []
    for key, i in positions.items():
        note = record["reasoning"][i]
        targets = [t for q in users[key] for t in q["targets"]]
        if not targets or any(q["support"] != "well_supported" for q in users[key]):
            continue
        if not all(t["record_id"] in dates and t["field"] in {
                "/month_name", "/year_formula", "/day", "/year_number", "/month_number"}
                   and dates[t["record_id"]].get(t["field"][1:]) is not None for t in targets):
            continue
        refs = set(note["evidence_refs"])
        for t in targets:
            refs.update(dates[t["record_id"]]["evidence"])
        if any(_MARKED.search(lines[n - 1]) for anchor in refs for n in locations[anchor]):
            continue
        note["text"] = ("The supplied date wording provides the documentary dating reference. "
                        "No missing year, month or day is reconstructed.")
        changes.append((f"/reasoning/{i}/text", _DATE_NOTE, note["text"],
                        "The cited physical lines carry no damage, restoration or query mark."))
    return changes


@cache
def _screened():
    result = defaultdict(dict)
    path = Path(__file__).with_name("evidence") / "expressions.tsv"
    for line in path.read_text(encoding="utf-8").splitlines():
        sid, q, m, binding = line.split("\t")
        require(q not in result[sid], f"{sid}/{q}: repeated expression decision")
        result[sid][q] = m, binding
    return dict(result)


def expression_targets(record):
    """Bind the positive reading to the surviving expression, leaving the full amount held."""
    doc = record["document"]
    screened = _screened().get(doc["source_id"])
    if not screened:
        return []
    index = local_index(record)
    held = {(t["record_id"], t["field"]) for q in record["qualifications"]
            if q.get("null_reason") and q["support"] in {"ambiguous", "unresolved"}
            for t in q["targets"]}
    changes = []
    for i, q in enumerate(record["qualifications"]):
        if q["id"] not in screened:
            continue
        mid, fingerprint = screened[q["id"]]
        m = index.get(mid)
        reason = index[q["reasoning_ref"]]
        if digest(encode([doc["source_version"], m, q, reason])) != fingerprint:
            continue
        if ((mid, "/adopted") not in held or m["adopted"] is not None or not m["expression"]
                or q["support"] != "well_supported" or "alternatives" in q or "null_reason" in q):
            continue
        if not any(t["number"] is not None and (t["id"], "/number") not in held
                   for t in m["expression"]["terms"]):
            continue
        for j, target in enumerate(q["targets"]):
            if target == {"record_id": mid, "field": "/adopted"}:
                target["field"] = "/expression"
                changes.append((f"/qualifications/{i}/targets/{j}/field", "/adopted", "/expression",
                                f"The reading of {mid} concerns surviving terms. Its full value "
                                "has a separate unresolved assessment."))
    return changes
