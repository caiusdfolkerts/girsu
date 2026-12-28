"""Conservative search spellings for version-pinned calendar readings.

The qualification, its literal evidence, and the choice between adoption and
an option stay with the same date and field. A month also needs an explicit
positive assessment of its marks and a recorded precedent for the key.
"""
import re
from collections import defaultdict
from functools import cache
from pathlib import Path

from .storage import canonical, digest, require
from .validator import _witness, conservative_search_form


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "calendar_keys.jsonl"
    with path.open("rb") as stream:
        for raw in stream:
            row = canonical(raw)
            sid = row["source_id"]
            require(sid not in pins and row["keys"], f"{sid}: duplicate or empty calendar plan")
            pins[sid] = row["version_hash"], row["keys"]
    return pins


def _spelling(value):
    """Keep lexical content, including determinatives and grammatical endings."""
    result = conservative_search_form(value)
    require(result and result not in {"mu", "iti"}
            and not re.search(r"[.…]|(?<!\w)[xn](?!\w)", result, flags=re.I),
            "calendar: lost component")
    return result


def _addresses(record):
    """Direct components and option assignments, indexed within their date."""
    out = defaultdict(dict)
    for date in record["document"].get("dates", ()):
        if date["kind"] == "calendar":
            for key in ("month_name", "year_formula"):
                if key in date:
                    out[date["id"], key][None] = date, key
    for q in record["qualifications"]:
        for option in (q.get("alternatives") or {}).get("options", []):
            for assignment in option["assignments"]:
                target = assignment["target"]
                pair = target["record_id"], target["field"].removeprefix("/")
                if pair in out:
                    require(option["id"] not in out[pair], "duplicate calendar assignment")
                    out[pair][option["id"]] = assignment, "value"
    return out


def _month(record, key, word, anchors, literals):
    target = dict(record_id=key, field="/month_name")
    claims = [q for q in record["qualifications"] if target in q["targets"]]
    if not claims or any(q["support"] != "well_supported" for q in claims):
        return False
    reasons = {r["id"]: r for r in record["reasoning"]}
    # A token must also occur in the reason's own date evidence. A claim
    # limited to the month as a whole cannot silently remove marked signs.
    refs = {ref for ref in anchors if word in literals[ref].split()}
    for q in claims:
        reason = reasons[q["reasoning_ref"]]
        covered = refs.intersection(reason["evidence_refs"])
        if not covered:
            continue
        if word in reason["text"].split():
            return True
        marks = {m["condition"] for m in q.get("reading_marks", [])
                 if m["evidence_ref"] in covered}
        if word.replace("#", "") == _spelling(word) and "damaged" in marks:
            return True
        if re.sub(r"[\[\]]", "", word) == _spelling(word) and "restored" in marks:
            return True
    return False


def repair(record, plan, original):
    """Validate all exact values before modifying any. Dispatcher pins the precursor."""
    doc = record["document"]
    literals, _ = _witness(doc, original)
    addresses = _addresses(record)
    changes, seen = [], set()
    for step in plan:
        key, field, option = step["id"], step["field"], step.get("option")
        group = addresses.get((key, field), {})
        require(option in group and (key, field, option) not in seen,
                f"{key}: missing or duplicate calendar target")
        seen.add((key, field, option))
        holder, attr = group[option]
        old = holder[attr]
        require(isinstance(old, str) and old == step["prior"], f"{key}: changed reading")
        new = _spelling(old)
        require(new == step["new"] and new != old, f"{key}: changed lexical content")
        for other, (node, k) in group.items():
            if other != option and node[k] is not None and node[k] != old:
                require(conservative_search_form(node[k]) != new, f"{key}: collapsed readings")
        anchors = group[None][0]["evidence"]
        words = [token for ref in anchors for token in literals[ref].split()]
        phrase = old.split()
        require(sum(words[j:j + len(phrase)] == phrase for j in range(len(words))) == 1,
                f"{key}: no unique literal in calendar evidence")
        if field == "month_name":
            require(option is None and len(group) == 1 and len(phrase) == 1
                    and re.fullmatch(r"P[0-9]{6}", step.get("precedent", ""))
                    and step["precedent"] != doc["source_id"] and step.get("precedent_id")
                    and re.fullmatch(r"[a-f0-9]{64}", step.get("precedent_hash", ""))
                    and _month(record, key, old, anchors, literals),
                    f"{key}: no independent month key precedent or missing assessment")
        changes.append((holder, attr, step))
    for node, attr, step in changes:
        node[attr] = step["new"]
    return [dict(step) for _, _, step in changes]


def precedent_checks(plans):
    """Group spelling controls by the independent witness they actually cite."""
    checks = defaultdict(set)
    for edits in plans.values():
        for step in edits.get("calendar_keys", (None, ()))[1]:
            if step["field"] == "month_name":
                checks[step["precedent"]].add((step["precedent_hash"], step["precedent_id"], step["new"]))
        for step in edits.get("month_boundaries", (None, ()))[1]:
            sid, key, version = step["control"]
            checks[sid].add((version, key, step["new"]))
    return checks


def check_precedents(sid, checks, versions, witnesses):
    """Resolve the cited version even when the comparison source has since changed."""
    for version, key, month in checks:
        row = versions.get(version)
        require(row and row["source_id"] == sid, f"{sid}: missing calendar precedent")
        raw = row["record_json"].encode()
        doc = canonical(raw)["document"]
        require(digest(raw) == version and doc["source_id"] == sid,
                f"{sid}: wrong calendar precedent version")
        date = next((d for d in doc["dates"] if d["id"] == key), None)
        require(date and date["kind"] == "calendar" and date.get("month_name") == month,
                f"{sid}/{key}: calendar precedent mismatch")
        text, _ = _witness(doc, witnesses[sid, row["original_hash"]])
        phrase = conservative_search_form(" ".join(text[k] for k in date["evidence"]))
        require(f" {month} " in f" {phrase} ", f"{sid}/{key}: unattested calendar precedent")
