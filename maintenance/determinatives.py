"""Restore determinatives only on reviewed V1 lexical selections."""

from functools import cache
from pathlib import Path
from typing import NamedTuple

from .storage import canonical, digest, require
from .validator import _witness, conservative_search_form


class Decision(NamedTuple):
    literal: str
    prior: str
    result: str
    omitted: str
    reason_id: str = ""
    text: str = ""


@cache
def decisions():
    """Bind the precursor, witness, spelling pair and any revised segmentation note."""
    plans = {}
    path = Path(__file__).with_name("evidence") / "determinatives.tsv"
    for line in path.read_text(encoding="utf-8").splitlines():
        sid, version, witness, key, *columns = line.split("\t")
        d = Decision(*columns)
        pinned, source, edits = plans.setdefault(sid, (version, witness, {}))
        require((pinned, source) == (version, witness) and key not in edits,
                f"{sid}/{key}: duplicate or inconsistent determinative binding")
        reduced = d.result
        for sign in d.omitted.split(","):
            require(sign in {"{ki}", "{d}", "{gesz}"} and reduced.count(sign) == 1,
                    f"{sid}/{key}: unsupported or nonunique determinative")
            reduced = reduced.replace(sign, "")
        require(d.result == conservative_search_form(d.literal) and d.prior == reduced
                and bool(d.reason_id) == bool(d.text.strip()),
                f"{sid}/{key}: incompatible determinative restoration")
        edits[key] = d
    return plans


def _supported(record, key):
    """Exclude unresolved, unassessed and option-dependent lexical selections."""
    target = dict(record_id=key, field="/search_form")
    reasons = set()
    for q in record["qualifications"]:
        for option in q.get("alternatives", {}).get("options", []):
            if any(a["target"] == target for a in option["assignments"]):
                return set()
        if target in q["targets"]:
            if q["support"] != "well_supported":
                return set()
            reasons.add(q["reasoning_ref"])
    return reasons


def errors(record, original):
    """Detect recurrences at the same occurrence. Leave other lexical choices alone."""
    sid = record["document"]["source_id"]
    plan = decisions().get(sid)
    if not plan or digest(original) != plan[1]:
        return
    for m in record["mentions"]:
        key = m["id"]
        d = plan[2].get(key)
        if (d and m["literal"] == d.literal and m["search_form"] == d.prior
                and _supported(record, key)):
            yield f"{key}/search_form: attested determinative omitted ({d.omitted})"


def repair(record, raw, original):
    """Run after other encoding edits, using the unchanged predecessor for the pin."""
    doc = record["document"]
    sid = doc["source_id"]
    plan = decisions().get(sid)
    if not plan or digest(raw) != plan[0]:
        return []
    evidence, _ = _witness(doc, original)
    require(digest(original) == plan[1], f"{sid}: unexpected source for determinative repair")
    prior = canonical(raw)
    mentions = {m["id"]: m for m in prior["mentions"]}
    reasons = {r["id"]: r for r in prior["reasoning"]}
    notes = {r["id"]: (i, r) for i, r in enumerate(record["reasoning"])}
    changes = []
    pending = []
    visited = set()
    for i, m in enumerate(record["mentions"]):
        key = m["id"]
        d = plan[2].get(key)
        if not d:
            continue
        literal = "\n".join(evidence[k] for k in m["evidence"])
        support = _supported(record, key)
        require(key not in visited and m == mentions.get(key) and support
                and m["literal"] == literal == d.literal and m["search_form"] == d.prior,
                f"{sid}/{key}: changed determinative reading or support")
        visited.add(key)
        why = f"Preserve {d.omitted} in the assessed lexical spelling under V1 identity rule 1.4."
        changes.append((f"/mentions/{i}/search_form", d.prior, d.result, why))
        pending.append((m, "search_form", d.result))
        if d.reason_id:
            require(d.reason_id in support and d.reason_id in notes,
                    f"{sid}/{key}: missing segmentation assessment")
            j, note = notes[d.reason_id]
            require(note == reasons.get(d.reason_id), f"{sid}/{key}: changed segmentation note")
            changes.append((f"/reasoning/{j}/text", note["text"], d.text,
                            f"Align the segmentation explanation with {key}'s attested spelling."))
            pending.append((note, "text", d.text))
    require(visited == plan[2].keys(), f"{sid}: missing determinative occurrence")
    for obj, field, value in pending:
        obj[field] = value
    return changes
