"""One default reading per object, zero or more discrete historical identifications."""

from collections import defaultdict
import re
from typing import NamedTuple

from . import years
from .months import match_source_month
from .regnal import YEARS, POSITIONS
from .relations import signed_offset

PREFIX = re.compile(r"^[ \t]*[0-9]+[A-Za-z'′?]*\.[ \t]*")
MARK = re.compile(r"[\[\]#?!<>⸢⸣⌜⌝⌈⌉˹˺]|\.\.\.|(?:^|[- ])x(?:$|[- ])")


class Reading(NamedTuple):
    """The columns of one alternative, in the order stored in reading."""
    ruler: str | None
    year: int | None
    position: int | None
    standard_formula: str | None
    year_status: str | None
    year_rule: str | None
    year_source: str | None
    year_basis: str | None
    calendar: str | None
    standard_month: str | None
    month: int | None
    intercalary: bool | None
    month_status: str | None
    month_rule: str | None
    month_source: str | None
    precision: str
    certainty: str


def extract_span(lines, span):
    """Apply the core convention to a verified LF-split, one-based witness."""
    line = lines[span["line"] - 1].removesuffix("\r")
    tokens = re.findall(r"[^ \t]+", PREFIX.sub("", line))
    start, end = span["token_start"], span["token_end"]
    if not 0 <= start < end <= len(tokens):
        raise ValueError(f"Bad token range: {span}")
    text = " ".join(tokens[start:end])
    if "character_start" in span:
        text = text[span["character_start"]:span["character_end"]]
    return text


def cautions(record, lines):
    """Direct qualifications and marked evidence, not the document-wide envelope."""
    by_id = defaultdict(list)
    for q in record.get("qualifications", []):
        if q["support"] != "well_supported" or q.get("reading_marks") or q.get("branch_evidence"):
            for target in q["targets"]:
                by_id[target["record_id"]].append(q["id"] + target.get("field", ""))
    anchors = {e["id"]: e["spans"] for e in record["document"]["evidence"]}
    marked = {}

    def issues(item, owner=None):
        flags = list(by_id[item["id"]])
        if owner:
            flags.extend("scope:" + q for q in by_id[owner] if q.endswith("/dates"))
        flags.extend("null:" + key for key, value in item.items() if value is None)
        for ev in item.get("evidence", []):
            if ev not in marked:
                marked[ev] = any(MARK.search(extract_span(lines, s)) for s in anchors[ev])
            if marked[ev]:
                flags.append("marked:" + ev)
        return flags

    return issues


def preferred_calendar(catalogues):
    # The corpus is Girsu. A competing findspot is reason to expose alternatives,
    # never enough to substitute a different calendar.
    for _, row in catalogues:
        comment = row.get("provenience_comments", "")
        if row.get("is_provenience_uncertain") == "1" or "?" in comment or comment == "Unknown.":
            return None
        if row["provenience"] not in ("", "Ĝirsu", "Girsu", "Girsu (mod. Tello)"):
            return None
    return "Girsu"


def year_candidates(date, dates, source_id=None, version_hash=None):
    if date.get("kind") == "calendar":
        return years.match_source_year(source_id, version_hash, date)
    if date.get("kind") != "relative" or (date.get("offset") or {}).get("unit") != "year":
        return ()
    base = dates.get(date.get("base_ref"))
    delta = signed_offset(date)
    if not base or base.get("kind") != "calendar" or not delta or delta.denominator != 1:
        return ()
    output = []
    for hit in years.match_source_year(source_id, version_hash, base):
        if hit.year is None:
            return ()
        pos = POSITIONS[hit.ruler, hit.year] + int(delta)
        if not 1 <= pos <= len(YEARS):
            return ()  # Never manufacture uniqueness by discarding a candidate.
        output.append(years.YearMatch(*YEARS[pos - 1], f"{base['id']}:{int(delta):+d}",
                                      "possible", hit.source, "relative"))
    return tuple(output)


def readings(envelope, date, dates, issues, preferred):
    """A missing component contributes no assumption. Retain even unaligned objects."""
    kind = date.get("kind")
    is_calendar = kind == "calendar"
    year_hits = year_candidates(date, dates, envelope["source_id"], envelope["version_hash"])
    named = date.get("month_name") if is_calendar else None
    number = date.get("month_number") if is_calendar else None
    day = date.get("day") if is_calendar else None
    for hit in year_hits or (None,):
        key = (hit.ruler, hit.year) if hit and hit.year else None
        standard = None
        if hit and is_calendar:
            standard = years.FORMULAS[hit.rule]
        month_hits = match_source_month(envelope["source_id"], named, key,
                                        calendar=preferred, version_hash=envelope["version_hash"])
        for month in month_hits or (None,):
            y_status = hit.quality if hit else ("unresolved" if "year_formula" in date else None)
            m_status = month.quality if month else None
            if number is not None:
                m_status = "established" if not named else "possible"
            elif not month and ("month_name" in date or "month_number" in date):
                m_status = "unresolved"
            precision = []
            if hit:
                precision.append("year" if hit.year else "ruler")
            if month or number is not None:
                precision.append("month")
            if day is not None:
                precision.append("day")
            certainty = "definite"
            if issues or {y_status, m_status} & {"possible", "unresolved", "unplaced"}:
                certainty = "possible"
            if not kind or (is_calendar and not precision):
                certainty = "unresolved"
            if kind == "interval" and not (date.get("start_ref") or date.get("end_ref")):
                certainty = "unresolved"
            if kind == "relative" and not date.get("base_ref"):
                certainty = "unresolved"
            yield Reading(
                hit.ruler if hit else None, hit.year if hit else None, POSITIONS.get(key), standard,
                y_status, hit.rule if hit else None, hit.source if hit else None,
                hit.basis if hit else None,
                month.calendar if month else None, month.name if month else None,
                month.number if month else number, month.intercalary if month else None,
                m_status, month.rule if month else ("written" if number is not None else None),
                month.source if month else None, "+".join(precision) or "none", certainty,
            )
