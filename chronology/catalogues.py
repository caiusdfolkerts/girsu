"""Parse catalogue *attributions*. Never read them into a textual date."""

import csv
import gzip
import re
from collections import defaultdict
from typing import NamedTuple

from .extract import DOWNLOADS, REFS
from .regnal import POSITIONS, REIGNS

RULERS = {name.casefold(): code for code, (name, _) in REIGNS.items()}
RULERS.update({"shulgi": "SH", "shu-suen": "SS", "šū-sîn": "SS", "ur-nammu": "UN",
               "ibbi-sin": "IS", "szu-suen": "SS", "šu-suen": "SS"})
SHORT = re.compile(r"(UN|SH|AS|SS|IS|XX|00)\s*([0-9]{1,2}|XX|0?[a-z])")
SEPARATOR = re.compile(r"\s+-\s*|\s*-\s+")
MARKS = "?!*+[]"


class Attribution(NamedTuple):
    scope: str
    raw: str
    ruler: str | None = None
    year: int | None = None
    month: int | None = None
    intercalary: bool | None = None
    day: int | None = None
    flags: tuple[str, ...] = ()


def load_catalogues():
    rows = defaultdict(list)
    for name in DOWNLOADS:
        with gzip.open(REFS / f"{name}.csv.gz", "rt", encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                rows[row.pop("source_id")].append((name, row))
    return rows


def _number(token, component, flags):
    if token in ("00", "0", "XX", "--", ""):
        if token:
            flags.append(f"{component}:{token}")
    elif re.fullmatch(r"[0-9]{1,2}", token):
        return int(token)
    else:
        flags.append(f"{component}:unparsed")


def _parts(scope, raw, ruler, year, month, day, annotations):
    flags = list(annotations)

    def unmark(token, component):
        # Preserve *all* marks. In particular neither + nor * is a numeric operator.
        clean = token.strip(MARKS)
        if clean != token:
            flags.append(f"{component}:{token}")
        return clean

    label = unmark(year, "year")
    if ruler == "UN" and re.fullmatch(r"0?[a-zA-Z][0-9]?", label):
        flags.append("year:lettered")
        y = None
    else:
        y = _number(label, "year", flags)
    if (ruler, y) not in POSITIONS and y is not None:
        flags.append("year:unplaced")
        y = None
    m = unmark(month, "month")
    suffix = re.fullmatch(r"([0-9]{1,2})([abdm])", m)
    if suffix:
        m = suffix[1]
        flags.append(f"month:{suffix[2]}")
    number = _number(m, "month", flags)
    if number is not None and number > 13:
        flags.append("month:unplaced")
        number = None
    leap = None
    if number is not None:
        if suffix and suffix[2] == "d":
            leap = True
        elif not suffix and number <= 12 and "(intercalated)" not in flags:
            leap = False
    d = _number(unmark(day, "day"), "day", flags)
    if d and d > 30:
        flags.append("exceptional_day")
    return Attribution(scope, raw, ruler, y, number, leap, d, tuple(flags))


def parse(raw, scope="origin"):
    """Read one field. Keep full alternatives paired and local choices discrete."""
    if not raw:
        return
    chunks = re.split(r"\s+(?://|and)\s+|\s+(?=[^ .]+\.[0-9]{2}\.[0-9]{2}\.[0-9]{2})",
                      raw.strip())
    for chunk in chunks:
        flags = ["multiple"] if len(chunks) > 1 else []
        # us2 identifies the designation of an already numbered year.
        # An account marked intercalated need not end in a leap month.
        body, *notes = re.split(r"\s+(?=[(?])", chunk)
        flags.extend(notes)
        if scope == "alternative":
            code = re.sub(r"^Shulgi ", "SH", body).replace(".", "")
            match = SHORT.fullmatch(code)
            if match and match[1] in REIGNS:
                yield _parts(scope, chunk, match[1], match[2], "", "", flags)
            else:
                yield Attribution(scope, chunk, flags=("unparsed",))
            continue
        dotted = body.removeprefix("Ur III.").split(".")
        if len(dotted) in (2, 3) and dotted[0].casefold() in RULERS:
            dotted.extend([""] * (4 - len(dotted)))
            flags.append("short_date")
        if len(dotted) == 4:
            name, year, month, day = dotted
            ruler = RULERS.get(name.casefold())
            if not ruler:
                flags.append("ruler:" + (name if name in ("00", "--") else "unplaced"))
            yield _parts(scope, chunk, ruler, year, month, day, flags)
            continue
        parts = SEPARATOR.split(body)
        if len(parts) != 3 or sum("//" in p for p in parts) > 1:
            yield Attribution(scope, chunk, flags=("unparsed",))
            continue
        if "//" in body:
            flags.append("multiple")
        # No Cartesian product if more than one component varies.
        for code in parts[0].split("//"):
            match = SHORT.fullmatch(code.strip(MARKS))
            if not match:
                yield Attribution(scope, chunk, flags=("unparsed",))
                continue
            ruler = match[1] if match[1] in REIGNS else None
            suffix = code[len(code.rstrip(MARKS)):]
            prefix = code[:len(code) - len(code.lstrip(MARKS))]
            for month in parts[1].split("//"):
                for day in parts[2].split("//"):
                    yield _parts(scope, chunk, ruler, prefix + match[2] + suffix, month, day, flags)


def attributions(row):
    """Separate catalogue origin, alternative years, mentions and accounting endpoints."""
    yield from parse(row["date"])
    alternatives = row.get("alternative_years")
    if alternatives:
        for value in re.split(r",?\s+(?=(?:UN|SH|AS|SS|IS)\s*\d)", alternatives):
            yield from parse(value, "alternative")
    for value in (row.get("dates_referenced") or "").split(","):
        yield from parse(value.strip(), "referenced")
    period = row.get("accounting_period")
    if period:
        endpoints = period.split(" to ")
        if len(endpoints) == 2:
            yield from parse(endpoints[0], "start")
            yield from parse(endpoints[1], "end")
        else:
            yield Attribution("period", period, flags=("unparsed",))
