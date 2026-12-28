"""Restore closing lines omitted at exclusive part boundaries."""

from .storage import decisions_for, require
from .validator import _witness
from .validator.common import NUMBERED, source_lines


def decisions():
    return decisions_for("physical", key=0)


def errors(record, original):
    """Check physical coverage of numbered evidence independently of entry references."""
    doc = record["document"]
    if doc["coverage"]["status"] != "complete":
        return
    lines = source_lines(original)
    covered = {n for part in doc["parts"] for span in part["line_ranges"]
               for n in range(span["start"], span["end"])}
    cited = {span["line"] for anchor in doc["evidence"] for span in anchor["spans"]}
    for n in sorted(cited - covered):
        if NUMBERED.match(lines[n - 1]):
            yield f"numbered evidence outside all physical parts at line {n}"


def repair(record, plan, original):
    doc = record["document"]
    _, lines = _witness(doc, original)
    parts = {p["id"]: p for p in doc["parts"]}
    ends = {key: n for key, n, _, _ in plan}
    require(plan and len(ends) == len(plan), "missing or repeated part boundary")
    edits = []
    for key, n, text, ref in plan:
        part = parts[key]
        parent = part["parent_id"]
        require(len(part["line_ranges"]) == 1 and part["line_ranges"][0]["end"] == n
                and 1 <= n <= len(lines) and lines[n - 1].strip() == text and NUMBERED.match(text)
                and any(ev["id"] == ref and any(sp["line"] == n for sp in ev["spans"])
                        for ev in doc["evidence"]), f"{key}: changed closing line")
        if parent:
            require(ends.get(parent) == n or any(r["start"] <= n < r["end"]
                    for r in parts[parent]["line_ranges"]), f"{key}: exceeds parent")
        edits.append(dict(id=key, prior=n, end=n + 1, evidence=ref))
    for edit in edits:
        parts[edit["id"]]["line_ranges"][0]["end"] = edit["end"]
    return edits
