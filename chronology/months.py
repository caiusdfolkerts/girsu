"""Named months on date objects. See docs/MONTHS.md for sources and scope."""

import csv
import re
import unicodedata
from pathlib import Path
from typing import NamedTuple


class MonthMatch(NamedTuple):
    calendar: str
    name: str
    number: int | None
    intercalary: bool | None
    rule: str
    quality: str
    source: str


_REFS = Path(__file__).with_name("refs")
_KINGS = ("UN", "SH", "AS", "SS", "IS")
# Firth 2016 §§2.5–2.7. This checks a proposed insertion only in the
# covered period at Drehem. It cannot supply an unwritten month or year.
_DREHEM_INSERTIONS = {
    ("AS", 3): "11d", ("AS", 4): "9d", ("AS", 9): "12d",
    ("SS", 1): "12d", ("SS", 3): "11d", ("SS", 5): "12d",
    ("SS", 6): "12d",
}
_MARKS = re.compile(r"[\[\]<>#!?⸢⸣⌜⌝⌈⌉˹˺]")
_CHARS = str.maketrans("₀₁₂₃₄₅₆₇₈₉ḫ", "0123456789h")


def _read(name):
    with (_REFS / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def _fold(raw):
    s = unicodedata.normalize("NFC", raw).lower().translate(_CHARS)
    s = _MARKS.sub("", s.replace("š", "sz")).strip()
    s = re.sub(r"^iti\s+", "", s)
    s = re.sub(r"^ezen(?=\s|-)", "ezem", s)
    s = s.replace("ezem{d}", "ezem-{d}")
    return re.sub(r"\s+", "-", s)


def _year_key(value):
    return _KINGS.index(value[:2]), int(value[2:])


def _in_window(window, year):
    if window == "*" or year is None:
        return True
    lower, upper = window.split(":")
    point = _KINGS.index(year[0]), year[1]
    return (not lower or _year_key(lower) <= point) and (not upper or point <= _year_key(upper))


_INDEX = {}
for _row in _read("months.tsv"):
    for _form in _row["forms"].split("|"):
        _INDEX.setdefault(_fold(_form), []).append(_row)

_CONTEXT = {r["source_id"]: r for r in _read("month_context.tsv")}
_SEGMENTS = {(r["source_id"], r["version_hash"], r["reviewed_form"]): r
             for r in _read("month_segments.tsv")}
CALENDAR_EXCEPTIONS = {k: v["calendar"] or None for k, v in _CONTEXT.items()}


def match_month(raw: str, year: tuple[str, int] | None = None, *,
                calendar: str | None = "Girsu") -> tuple[MonthMatch, ...]:
    """Look up one month name. calendar=None exposes all compatible calendars.

    An inserted month keeps its named base number. A bare diri has no base.
    An unattested spelling or a compound of two month names yields no match.
    """
    if not raw:
        return ()
    key = _fold(raw)
    rows = _INDEX.get(key)
    suffix = ""
    if not rows:
        stem, sep, ending = key.rpartition("-")
        if sep and ending in {"ta", "sze3"}:
            rows = _INDEX.get(stem)
            suffix = "-" + ending
    if not rows:
        return ()

    applicable = [row for row in rows if _in_window(row["window"], year)]
    preferred = [row for row in applicable if row["calendar"] == calendar]
    # The Girsu column headings leave Šulgi 12 open. Withhold a categorical
    # assignment at that boundary, or when a local form is out of period.
    local_exception = not preferred and calendar == "Girsu" and any(
        row["calendar"] == "Girsu" for row in rows
    )
    if local_exception:
        applicable += [row for row in rows if row["calendar"] == "Girsu"]
    if preferred and any(row["basis"] != "short" for row in preferred):
        applicable = preferred

    # A name may have the same ordinal in two disjoint periods.
    matches = {}
    exceptional_insertion = False
    for row in applicable:
        slot = row["slot"]
        number = slot.rstrip("dm")
        number = None if number == "?" else int(number)
        leap = None if slot.endswith("m") else slot.endswith("d")
        rule = ["month", row["basis"]]
        if suffix:
            rule.append("case" + suffix)
        if _MARKS.search(raw):
            rule.append("marked")
        if local_exception and row["calendar"] == "Girsu":
            rule.append("period-conflict")
        if calendar and calendar != row["calendar"]:
            rule.append("other-calendar")
        if (row["calendar"] == "Drehem" and year and leap and number
                and year[0] in {"AS", "SS"} and _DREHEM_INSERTIONS.get(year) != slot):
            exceptional_insertion = True
            rule.append("exceptional-insertion")
        k = row["calendar"], row["name"], number, leap
        if k in matches:
            previous = matches[k]
            sources = dict.fromkeys((previous.source + "+" + row["source"]).split("+"))
            matches[k] = previous._replace(rule=previous.rule + "|" + row["window"],
                                           source="+".join(sources))
            continue
        if row["window"] != "*":
            rule.append(row["window"])
        matches[k] = MonthMatch(*k, ".".join(rule), "possible", row["source"])
    if len(matches) == 1 and preferred and not exceptional_insertion and not _MARKS.search(raw):
        only = next(iter(matches.values()))
        if any(row["basis"] not in {"candidate", "repeat", "short"} for row in preferred):
            return (only._replace(quality="established"),)
    return tuple(matches.values())


def match_source_month(source_id: str, raw: str, year: tuple[str, int] | None = None,
                       *, calendar: str | None = "Girsu",
                       version_hash: str | None = None) -> tuple[MonthMatch, ...]:
    """Apply a reviewed source context only for its immutable record version."""
    segment = _SEGMENTS.get((source_id, version_hash, raw))
    if segment:
        # Preserve the uncertainty of a reading taken from a second edition
        # or of a complete name adjacent to other words in the same field.
        return tuple(m._replace(rule=m.rule + "." + segment["basis"],
                                quality="possible", source=m.source + "+" + segment["source"])
                     for m in match_month(segment["month_form"], year, calendar=calendar))
    context = _CONTEXT.get(source_id)
    if not context:
        return match_month(raw, year, calendar=calendar)
    if (not version_hash or context["version_hash"] != version_hash
            or raw not in context["reviewed_forms"].split("|")):
        return tuple(m._replace(rule=m.rule + ".unverified-context")
                     for m in match_month(raw, year, calendar=None))

    basis = context["basis"]
    chosen = context["calendar"] or None
    if calendar != "Girsu" and calendar != chosen:
        chosen = None
    hits = match_month(raw, year, calendar=chosen)
    if basis == "UR-conflict":
        # Retain both interpretations, marking the Girsu reading when the
        # proposed year is too late for its column (P135850).
        in_period = {m.calendar for m in hits}
        hits = tuple(m if m.calendar in in_period else m._replace(rule=m.rule + ".period-conflict")
                     for m in match_month(raw, calendar=None))
    if basis == "repeat":
        # P205196 and P205469 preserve the repetition outside month_name.
        # Neither the occurrence nor the catalogue question mark licenses
        # turning the repetition into a certain insertion.
        hits = tuple(m._replace(intercalary=None, quality="possible") for m in hits)
    return tuple(m._replace(rule=m.rule + "." + basis,
                            source=m.source + "+CAT22." + context["catalogue_row"])
                 for m in hits)
