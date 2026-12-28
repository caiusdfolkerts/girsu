"""Expose selected written occasions on their existing posting or calendar.

The parent amendment pass binds the exact prior record before any changes.
Each decision below names a single host. A panel never becomes a set of
individual occurrences, and a year formula stays intact.
"""

from functools import cache
from pathlib import Path
import re

from .storage import canonical, decisions_for, encode, require
from .validator import _witness, extract_evidence, local_index
from .validator.common import line_tokens


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "ordinals.jsonl"
    with path.open("rb") as stream:
        for raw in stream:
            row = canonical(raw)
            sid, readings = row["source_id"], row["readings"]
            require(sid not in pins and readings
                    and len({d["target"] for d in readings}) == len(readings)
                    and len({(d["line"], d["start"]) for d in readings}) == len(readings),
                    f"{sid}: missing or duplicate ordinal decision")
            pins[sid] = row["version_hash"], readings
    return pins


def year_decisions():
    """Keep distinct predecessor pins for earlier and later readings of one source."""
    pins = decisions_for("year_occurrences", key="target")
    for sid, (_, readings) in pins.items():
        require(all("formula" in d for d in readings)
                and len({(d["line"], d["start"]) for d in readings}) == len(readings),
                f"{sid}: conflicting calendar ordinal decision")
    return pins


def _check_literal(d, lines):
    literal, value = d["literal"], d["value"]
    span = dict(line=d["line"], token_start=d["start"],
                token_end=d["start"] + len(literal.split()))
    require(extract_evidence(dict(spans=[span]), lines) == literal,
            f"{d['target']}: ordinal evidence changed")
    if "basis" in d or "review" in d:
        require("formula" in d and value == "9"
                and not ("basis" in d and "review" in d)
                and re.fullmatch(r"a-ra2 1\(u\) la2 1\(disz(?:@t)?\)-kam(?:-asz)?", literal),
                "expected the assessed ten-less-one calendar expression")
    else:
        direct = re.fullmatch(r"a-ra2 ([1-9])\(disz(?:@t)?\)(?:-a)?-kam(?:-ma)?(?:-asz)?", literal)
        require(direct and direct[1] == value, f"{d['target']}: ordinal reading mismatch")
    return span


def _bound(index, owner, span):
    return [ev for ev in owner["evidence"] if any(
        p["line"] == span["line"] and "character_start" not in p
        and p["token_start"] <= span["token_start"] and span["token_end"] <= p["token_end"]
        for p in index[ev]["spans"])]


def _supported(q):
    return q["support"] == "well_supported" and "alternatives" not in q and "null_reason" not in q


def _reviewed_subtraction(record, d, bound, literals, lines):
    """A fresh assessment requires a complete, unmarked, independently anchored formula."""
    key, formula = d["target"], d["formula"]
    require(len(bound) == 1, f"{key}: expected one ordinal anchor")
    text = " ".join(line_tokens(lines[d["line"] - 1]))
    require(literals[bound[0]] in (formula, "mu " + formula)
            and text in (formula, "mu " + formula)
            and re.fullmatch(r"mu (?:us2-sa )?si-mu-\S+ (?:lu-lu-\S+ )?"
                             r"a-ra2 1\(u\) la2 1\(disz(?:@t)?\)-kam(?:-asz)? ba-(?:a-)?hul", text)
            and not re.search(r"[\[\]#?*!<>]", text)
            and text.count("a-ra2") == 1
            and sum(bool(date.get("year_formula")) for date in record["document"]["dates"]) == 1,
            f"{key}: expected one intact year formula")
    require(isinstance(d["review"], str) and "ninth" in d["review"]
            and d["literal"] in d["review"]
            and not any(a["target"]["record_id"] == key
                        for q in record["qualifications"]
                        for option in q.get("alternatives", {}).get("options", ())
                        for a in option["assignments"]),
            f"{key}: missing review or competing calendar interpretation")


def _calendar(record, date, d, bound, index, literals, lines):
    key, formula = d["target"], d["formula"]
    require(date["kind"] == "calendar" and date.get("year_formula") == formula
            and d["literal"] in formula and any(formula in literals[k] for k in bound),
            f"{key}: ordinal outside the assessed year formula")
    claim = dict(record_id=key, field="/year_formula")
    linked = [q for q in record["qualifications"] if claim in q["targets"]]
    require(all(map(_supported, linked)), f"{key}: unresolved calendar reading")
    if "basis" in d:
        prior = d["basis"]
        require(any(q["reasoning_ref"] == prior for q in linked)
                and any(d["literal"] in literals.get(k, "") for k in index[prior]["evidence_refs"]),
                f"{key}: no prior supported subtraction reading")
    elif "review" in d:
        _reviewed_subtraction(record, d, bound, literals, lines)


def _posting(record, entry, rel, d, bound, literals):
    key, literal = d["target"], d["literal"]
    terms = rel.get("value", {})
    require(rel["type"] == "unclassified" and rel.get("subject_id") == key
            and len(rel["evidence"]) == len(bound) == 1
            and terms == dict(code="unclassified", native_term=literals[bound[0]])
            and terms["native_term"].count(literal) == 1,
            f"{key}: wrong ordinal relation")
    moves = []
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["record_id"] != rel["id"]:
                continue
            require(_supported(q), f"{key}: uncertain ordinal relation")
            if "promote" in d:
                field = target["field"]
                require(field in {"/value", "/value/code", "/value/native_term"}
                        and d["promote"].get(q["id"]) == field,
                        f"{key}: unexpected ordinal qualification")
                moves.append(target)
    if "promote" in d:
        # Only the native ordinal itself and its supported value targets
        # can move. Any further reference requires the old relation ID.
        require(set(rel) <= {"id", "evidence", "type", "subject_id", "scope_refs", "value", "native_label"}
                and rel.get("scope_refs", [key]) == [key] and terms["native_term"] == literal
                and rel.get("native_label") in {"a-ra2", literal}
                and len(moves) == len(d["promote"])
                and encode(record).count(encode(rel["id"]).rstrip()) == 1 + len(moves),
                f"{key}: ordinal relation has additional content or references")
    else:
        scope = d["scope"]
        other_postings = set(scope) - {key}
        panel = entry["kind"] == "group" and other_postings and bound[0] in entry["evidence"]
        require(rel.get("scope_refs", []) == scope
                and (panel if scope else terms["native_term"] != literal),
                f"{key}: expected a separate native clause or panel link")
    return moves


def repair(record, plan, original):
    doc = record["document"]
    literals, lines = _witness(doc, original)
    index = local_index(record)
    entries = {e["id"]: e for e in record["entries"]}
    dates = {d["id"]: d for d in doc["dates"]}
    relations = {r["id"]: r for r in record["relations"]}
    edits = []
    for d in plan:
        key = d["target"]
        span = _check_literal(d, lines)
        calendar = "formula" in d
        host = (dates if calendar else entries).get(key)
        require(host and "occurrence" not in host, f"{key}: missing or occupied ordinal host")
        owner = host if calendar else relations.get(d["relation"])
        require(owner, f"{key}: missing ordinal relation")
        bound = _bound(index, owner, span)
        if calendar:
            _calendar(record, host, d, bound, index, literals, lines)
            moves = []
        else:
            moves = _posting(record, host, owner, d, bound, literals)
        anchor = next((e["id"] for e in doc["evidence"] if e["spans"] == [span]), None)
        if anchor is None:
            anchor = "ordinal_" + key
            require(anchor not in index, f"{anchor}: ordinal evidence collision")
            ev = dict(id=anchor, spans=[span])
            doc["evidence"].append(ev)
            index[anchor] = ev
        host["occurrence"] = dict(value=d["value"], evidence=[anchor])
        change = dict(id=key, result=host["occurrence"], reading=d)
        if "promote" in d:
            for target in moves:
                target.update(record_id=key, field="/occurrence/value")
            record["relations"].remove(owner)
            change["prior_relation"] = owner
        if "basis" in d or "review" in d:
            reason, claim = "ordinal_reason_" + key, "ordinal_claim_" + key
            require(reason not in index and claim not in index, f"{key}: ordinal assessment collision")
            note = (f"The year formula {d['formula']} marks the occasion with {d['literal']}. "
                    "The written la2 subtracts one from ten, giving the ninth occurrence "
                    "inside the formula. This supplies no regnal year or transaction count.")
            if "review" in d:
                note = d["review"]
            record["reasoning"].append(dict(id=reason, evidence_refs=[anchor, *bound],
                                            premise_refs=[], text=note))
            record["qualifications"].append(dict(
                id=claim, targets=[dict(record_id=key, field="/occurrence/value")],
                support="well_supported", reasoning_ref=reason, impact=["evidence_dependence"]))
            change["assessment"] = claim
        edits.append(change)
    return edits
