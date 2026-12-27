"""Narrow repairs to the scope and wording of existing V1 assessments."""

from collections import defaultdict
from functools import cache
from pathlib import Path
import re

from .storage import decisions_for, digest, encode, require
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
        require((q, m) not in result[sid], f"{sid}/{q}/{m}: repeated expression decision")
        result[sid][q, m] = binding
    return dict(result)


def expression_targets(record, screened=None):
    """Bind the positive reading to the surviving expression, leaving the full amount held."""
    doc = record["document"]
    if screened is None:
        screened = _screened().get(doc["source_id"])
    if not screened:
        return []
    index = local_index(record)
    held = {(t["record_id"], t["field"]) for q in record["qualifications"]
            if q.get("null_reason") and q["support"] in {"ambiguous", "unresolved"}
            for t in q["targets"]}
    changes = []
    for i, q in enumerate(record["qualifications"]):
        if q["support"] != "well_supported" or "alternatives" in q or "null_reason" in q:
            continue
        pending = []
        for j, target in enumerate(q["targets"]):
            mid = target["record_id"]
            fingerprint = screened.get((q["id"], mid))
            if not fingerprint or target["field"] != "/adopted" or (mid, "/adopted") not in held:
                continue
            m = index[mid]
            reason = index[q["reasoning_ref"]]
            if digest(encode([doc["source_version"], m, q, reason])) != fingerprint:
                continue
            if m["adopted"] is not None or not m["expression"]:
                continue
            if any(t["number"] is not None and (t["id"], "/number") not in held
                   for t in m["expression"]["terms"]):
                pending.append((j, mid))
        # All sibling bindings refer to the unmodified qualification.
        for j, mid in pending:
            q["targets"][j]["field"] = "/expression"
            changes.append((f"/qualifications/{i}/targets/{j}/field", "/adopted", "/expression",
                            f"The reading of {mid} concerns surviving terms. Its full value "
                            "has a separate unresolved assessment."))
    return changes


def operand_order(record):
    """Restore the lexical positions of gaps in held additive expressions."""
    anchors = {ev["id"]: ev["spans"] for ev in record["document"]["evidence"]}
    changes = []
    for i, entry in enumerate(record["entries"]):
        for j, measurement in enumerate(entry.get("measurements") or []):
            expression = measurement.get("expression")
            if not expression or measurement["adopted"] is not None:
                continue
            terms = expression["terms"]
            if len(terms) < 2 or all(t["number"] is not None for t in terms):
                continue
            if any(t["op"] != "add" or t.get("deleted") or not t["evidence"] for t in terms):
                continue
            spans = [anchors[t["evidence"][0]] for t in terms]
            if any(len(s) != 1 for s in spans):
                continue
            # A shared or intersecting sign does not establish a lexical order.
            positions = [(s[0]["line"], s[0]["token_start"], s[0]["token_end"]) for s in spans]
            ordered = sorted(positions)
            if positions == ordered or any(a[0] == b[0] and a[2] > b[1]
                                           for a, b in zip(ordered, ordered[1:])):
                continue
            known = [p for p, t in zip(positions, terms) if t["number"] is not None]
            if known != sorted(known):
                continue
            new = [t for _, t in sorted(zip(positions, terms), key=lambda pair: pair[0])]
            expression["terms"] = new
            path = f"/entries/{i}/measurements/{j}/expression/terms"
            changes.append((path, terms, new,
                            f"Restore the physical order of the surviving and missing operands "
                            f"of {measurement['id']} using their disjoint primary anchors."))
    return changes


def year_evidence(record, original):
    """Align the year with its own already-cited lines, without expanding a date."""
    doc = record["document"]
    candidates = [(i, date) for i, date in enumerate(doc["dates"])
                  if (year := date.get("year_formula")) and
                  ("\n" in year or re.match(r"[0-9]+-[0-9]+\. ", year))]
    if not candidates:
        return []
    evidence, _ = _witness(doc, original)
    reasons = {r["id"]: r for r in record["reasoning"]}
    changes = []
    for i, date in candidates:
        path = f"/document/dates/{i}"
        year, refs = date["year_formula"], date["evidence"]
        text = "\n".join(evidence[key] for key in refs)
        if year == text:
            label = re.match(r"[0-9]+-[0-9]+\. (?=\[?mu )", year)
            if label:
                date["year_formula"] = year[label.end():]
                changes.append((path + "/year_formula", year, date["year_formula"],
                                "Separate the edition's line range from the year designation."))
            continue
        target = {"record_id": date["id"], "field": "/year_formula"}
        for q in record["qualifications"]:
            if q["targets"] != [target] or q["support"] != "well_supported":
                continue
            full = reasons[q["reasoning_ref"]]["evidence_refs"]
            if full[:len(refs)] == refs and "\n".join(evidence.get(k, "") for k in full) == year:
                date["evidence"] = list(full)
                changes.append((path + "/evidence", refs, full,
                                "Cite the complete written year already assessed at this date."))
                break
    return changes


@cache
def _day_anchors():
    anchors = {}
    path = Path(__file__).with_name("evidence") / "days.tsv"
    for row in path.read_text(encoding="utf-8").splitlines():
        sid, key, ev, fingerprint = row.split("\t")
        require(sid not in anchors, f"{sid}: repeated calendar evidence decision")
        anchors[sid] = key, ev, fingerprint
    return anchors


def day_evidence(record):
    """Include the already adopted ordinal in the evidence of the date itself."""
    doc = record["document"]
    decision = _day_anchors().get(doc["source_id"])
    if not decision:
        return []
    key, ev, fingerprint = decision
    anchors = {a["id"]: a for a in doc["evidence"]}
    for i, date in enumerate(doc["dates"]):
        if date["id"] != key or digest(encode([doc["source_version"], date,
                                               anchors.get(ev)])) != fingerprint:
            continue
        if ev in date["evidence"]:
            # P319583 cites u4 1(u) without the final five. Its link uses this same span.
            span, = anchors[ev]["spans"]
            require(doc["source_id"] == "P319583" and date["day"] == 15,
                    "unexpected truncated ordinal")
            span["token_end"] += 1
            j = doc["evidence"].index(anchors[ev])
            return [(f"/document/evidence/{j}/spans/0/token_end", 4, 5,
                     "Complete the reference to the written fifteen on line 18.")]
        before = date["evidence"]
        date["evidence"] = [*before, ev]
        return [(f"/document/dates/{i}/evidence", before, date["evidence"],
                 "Include the written day alongside the existing calendar evidence.")]
    return []


def decisions():
    return decisions_for("annotations")


def repair(record, plan, original=None):
    """Late decisions refer to the reviewed record, after earlier encoding passes."""
    index = local_index(record)
    targets = {}
    changes = []
    for kind, qid, key, *data in plan:
        if kind == "expression":
            fingerprint, = data
            require((qid, key) not in targets, f"{qid}: repeated expression target {key}")
            targets[qid, key] = fingerprint
            continue
        prior, text = data
        q, reason = index[qid], index[key]
        require(kind == "identity" and reason["text"] == prior and text.strip() and text != prior
                and q["reasoning_ref"] == key and q["support"] == "well_supported"
                and "alternatives" not in q and q["targets"]
                and all(t["field"] == "/members" and index[t["record_id"]]["type"] == "local_coreference"
                        for t in q["targets"])
                and sum(other.get("reasoning_ref") == key for other in record["qualifications"]) == 1,
                f"{qid}: changed or disputed local correspondence")
        reason["text"] = text
        changes.append(dict(id=key, field="text", prior=prior, result=text, claim=qid))
    edits = expression_targets(record, targets)
    require(len(edits) == len(targets), "changed reading of a surviving amount")
    changes.extend(dict(path=p, prior=a, result=b, reason=why) for p, a, b, why in edits)
    return changes
