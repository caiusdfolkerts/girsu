"""Parse catalogue *attributions*. Never read them into a textual date."""

import csv
import gzip
import re
from collections import defaultdict
from typing import NamedTuple
from pathlib import Path

from .regnal import POSITIONS, REIGNS

REFS = Path(__file__).with_name("refs")
# No live calls during a build. See SOURCES.md for attribution and formats.
DOWNLOADS = {
    "bdtns": (
        "https://raw.githubusercontent.com/niekveldhuis/sumnet/"
        "5a574dfed8d58d8c339af6cd62c3175968d40d44/QUERY_catalogue.txt",
        "c02f7e0ecc01582cfd571edef566f17459825f8467f906e8599e46fbbd3daf7d",
    ),
    "cdli": (
        "https://media.githubusercontent.com/media/cdli-gh/data/"
        "f90ba9d295c1266bde300c0ea8ea4442a8158d3d/cdli_cat.csv",
        "2e3232f75325b61c4d1e788d4d8c074c6230a947aed422110f9f35a6e353d09c",
    ),
    "oracc": (
        "https://oracc.museum.upenn.edu/json/epsd2-admin-ur3.zip",
        "b220f3ee0707912d3c9c7dd5532b00a55248ba5f7b9c81ff5df121c53da69d92",
    ),
    "oracc_extra": (
        "https://oracc.museum.upenn.edu/json/epsd2-catalogue.zip",
        "961485955202e62b698ab9d05d4aca72ff091d09aaa13ccb83c6531906c2e253",
    ),
    # All CSV pages, followed by the single P134572 export. See SOURCES.md.
    "cdli_2026": (
        "https://cdli.earth/search?limit=1000&f%5Bprovenience%5D%5B%5D=Girsu+%28mod.+Tello%29"
        "&f%5Bperiod%5D%5B%5D=Ur+III+%28ca.+2100-2000+BC%29",
        "d66805b7f76f52dff01999f380af3446a7110d74be3e125467c25a1183a7e3f1",
    ),
}


HEADER = ("source_id", "locator", "date", "provenience", "external_id",
          "dates_referenced", "date_remarks", "alternative_years", "accounting_period", "date_updated")
CDLI_CONTEXT = ("designation", "is_provenience_uncertain", "is_period_uncertain", "is_artifact_fake",
                "provenience_comments", "period_comments", "is_school_text")
ORACC_FIELDS = ("date_of_origin", "provenience", "bdtns_id", "dates_referenced", "date_remarks")
FIELDS = {
    "bdtns": ("Date", "Provenience", "BDTNS_no"),
    "oracc": ORACC_FIELDS,
    "oracc_extra": ORACC_FIELDS,
    "cdli": ("date_of_origin", "provenience", "external_id", "dates_referenced",
             "date_remarks", "alternative_years", "accounting_period", "date_updated"),
}
MATCHES = ("direct", "publication", "identifier", "equivalence")

# An identity warning belongs to a particular witness. A replacement under
# the same P-number may already have corrected the discrepancy.
with (REFS / "identity.tsv").open(encoding="utf-8", newline="") as stream:
    ID_FLAGS = {(r["source_id"], r["original_hash"]): ("id_conflict:" + r["conflict"],)
                for r in csv.DictReader(stream, delimiter="\t")}


RULERS = {name.casefold(): code for code, (name, _) in REIGNS.items()}
RULERS.update({"shulgi": "SH", "shu-suen": "SS", "šū-sîn": "SS", "ur-nammu": "UN",
               "ibbi-sin": "IS", "szu-suen": "SS", "šu-suen": "SS"})
SHORT = re.compile(r"(UN|SH|AS|SS|IS|XX|00)\s*([0-9]{1,2}|XX|0?[a-z])")
SEPARATOR = re.compile(r"\s+-\s*|\s*-\s+")
MARKS = "?!*+[]"

# Exact 2021 BDTNS strings checked against the later edition of the same
# record. Keep the 2021 value in both catalogue.date and attribution.raw.
REVIEWED = {
    ("054588", "IS02 - 07?] 19"): "IS02 - 07?] - 19",
    ("188299", "SH23 08 - 00"): "SH23 - 08 - 00",
    ("196882", "0000 . 08 - 28"): "0000 - 08 - 28",
    ("171503", "0000 . 01 - 12"): "0000 - 01 - 12",
    ("066288", "SH48 - XIbis - 00"): "SH48 - 11d - 00",
    ("036190", "SH46 - 11, - 00"): "SH46 - 11 - 00",
}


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
    for name in (*DOWNLOADS, "linked"):
        with gzip.open(REFS / f"{name}.csv.gz", "rt", encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                sid = row.pop("source_id")
                if name == "linked":
                    authority = row.pop("authority")
                    # The rectangular linked file pads fields absent from
                    # an authority. Preserve the difference from a blank.
                    for field in HEADER[2 + len(FIELDS[authority]):]:
                        del row[field]
                    rows[sid].append((authority, row))
                else:
                    row.update(original_id=sid, match_by="direct", link_ref=None)
                    rows[sid].append((name, row))
    return rows


def bound_catalogues(rows, sid, header):
    """Verify indirect references before admitting them for the bound witness."""
    direct = [(n, r) for n, r in rows if r["match_by"] == "direct"]
    if len(direct) == len(rows):
        return rows
    result = direct.copy()
    editions = []
    for name, row in rows:
        method, ref, number = row["match_by"], row["link_ref"], row["external_id"]
        if method == "direct":
            continue
        if method == "publication":
            editions.append((name, row))
            continue
        if method == "identifier":
            valid = not row["original_id"] and any(
                f"{n}:{r['locator']}" == ref and r["external_id"] == ("bdtns:" if n == "cdli" else "") + number
                for n, r in direct if n != "bdtns")
        else:
            valid = (method == "equivalence" and ref == row["original_id"] and sid in ref.split(" = "))
        if not valid or name != "bdtns":
            raise ValueError(f"Unbound catalogue identifier: {sid}/{ref}")
        result.append((name, row))
    if not editions:
        return result
    links = {(r["original_id"], r["link_ref"]) for _, r in editions}
    by_name = dict(editions)
    if (len(links) != 1 or len(editions) != 3 or set(by_name) != {"cdli", "bdtns", "oracc"}
            or not any(n == "oracc_extra" and r["external_id"] == by_name["bdtns"]["external_id"]
                       for n, r in direct)):
        raise ValueError(f"Unbound catalogue publication: {sid}")
    identifier, _, title = header.partition("=")
    if identifier.strip() == "&" + sid and title.strip() == by_name["bdtns"]["link_ref"]:
        result.extend(editions)
    return result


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
    if m == "010":
        flags.append("month:010")
        m = "10"
    if m.endswith("D"):
        flags.append("month:D")
        m = m.lower()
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
        elif not suffix and number <= 12 and "(intercalated)" not in flags and day != "00d":
            leap = False
    d = _number(unmark(day, "day"), "day", flags)
    if d and d > 30:
        flags.append("exceptional_day")
    return Attribution(scope, raw, ruler, y, number, leap, d, tuple(flags))


def parse(raw, scope="origin"):
    """Read one field. Keep full alternatives paired and local choices discrete."""
    if not raw:
        return
    chunks = re.split(r"\s+(?://|and)\s+|(?<=[0-9.])\s+(?=[^ .]+\.\d\d\.\d\d\.\d\d)",
                      raw.strip())
    for chunk in chunks:
        flags = ["multiple"] if len(chunks) > 1 else []
        if scope == "origin" and chunk.count(" to ") == 1:
            for endpoint, part in zip(("start", "end"), chunk.split(" to ")):
                for item in parse(part, endpoint):
                    yield item._replace(flags=(*flags, "explicit_period", *item.flags))
            continue
        # us2 identifies the designation of an already numbered year.
        # An account marked intercalated need not end in a leap month.
        body, *notes = re.split(r"\s+(?=[(?])", chunk)
        if notes and body.endswith(","):
            body = body[:-1]
            flags.append("irregular_separator")
        flags.extend(notes)
        if scope == "alternative" and body.count(".") < 2:
            code = re.sub(r"^Shulgi ", "SH", body).replace(".", "")
            match = SHORT.fullmatch(code)
            if match and match[1] in REIGNS:
                yield _parts(scope, chunk, match[1], match[2], "", "", flags)
            else:
                yield Attribution(scope, chunk, flags=("unparsed",))
            continue
        dotted = body.removeprefix("Ur III.").removesuffix(".").split(".")
        if len(dotted) == 4 and any(s != s.strip() for s in dotted):
            dotted = [s.strip() for s in dotted]
            flags.append("irregular_separator")
        if re.fullmatch(r"00\.00\.\.\d\d\.\d\d", body):
            del dotted[2]
            flags.append("irregular_separator")
        if re.fullmatch(r"00\.00\d\d\.\d\d|--\.--\d\d\.\d\d", body):
            dotted[1:2] = [dotted[1][:2], dotted[1][2:]]
            flags.append("irregular_separator")
        if len(dotted) == 3 and " " in dotted[0]:
            name, number = dotted[0].rsplit(" ", 1)
            if name.casefold() in RULERS and number.isdigit():
                dotted[:1] = [name, number]
                flags.append("irregular_separator")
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


# Four exceptional spellings in both CDLI snapshots. In the first two
# only the final pair is intelligible. The numbers refer to the 2022 rows.
CDLI_TOKENS = {
    ("P119729", "--00.00..--.05.00"): dict(month=5, intercalary=False,
                                            flags=("unparsed_prefix", "CAT22.28384")),
    ("P135823", "--.00.00.--.06.13"): dict(month=6, intercalary=False, day=13,
                                            flags=("unparsed_prefix", "CAT22.44194")),
    ("P234838", "Šū-Suen.03.,07.00"): dict(ruler="SS", year=3, month=7, intercalary=False,
                                          flags=("irregular_separator", "day:00", "CAT22.90010")),
    ("P206300", "00.00.11.00d"): dict(month=11, intercalary=True,
                                      flags=("misplaced_d", "CAT22.59236:date_remarks")),
}


def _read_token(sid, raw, scope):
    checked = CDLI_TOKENS.get((sid, raw))
    if checked:
        yield Attribution(scope, raw, **checked)
    else:
        yield from parse(raw, scope)


def attributions(row, authority=None):
    """Separate catalogue origin, alternative years, mentions and accounting endpoints."""
    raw = row.get("date")
    cdli_id = row.get("original_id") if authority in ("cdli", "cdli_2026") else None
    reviewed = REVIEWED.get((row.get("external_id"), raw)) if authority == "bdtns" else None
    # A historical equation between two P-numbers may itself be disputed.
    # It is available for comparison, never a separate origin for both.
    scope = "equivalence" if row.get("match_by") == "equivalence" else "origin"
    for item in _read_token(cdli_id, reviewed or raw, scope):
        if reviewed:
            item = item._replace(raw=raw, flags=(*item.flags, "BD26." + row["external_id"]))
        yield item
    alternatives = row.get("alternative_years")
    if alternatives:
        for value in re.split(r",?\s+(?=(?:UN|SH|AS|SS|IS)\s*\d)", alternatives):
            yield from parse(value, "alternative")
    references = row.get("dates_referenced") or ""
    # In P234838 a comma interrupts a single, otherwise complete date.
    values = ([references] if (cdli_id, references) in CDLI_TOKENS
              else re.split(r",\s*(?!\s*\()", references))
    for value in values:
        for item in _read_token(cdli_id, value.strip(), "referenced"):
            # The three 255-character fields in both CDLI exports break off
            # mid-date or mid-annotation. Retain the tail as supplied.
            if len(references) == 255 and references.endswith(value):
                item = item._replace(flags=(*item.flags, "possibly_truncated"))
            yield item
    period = row.get("accounting_period")
    if period:
        endpoints = period.split(" to ")
        if len(endpoints) == 2:
            yield from parse(endpoints[0], "start")
            yield from parse(endpoints[1], "end")
        else:
            yield Attribution("period", period, flags=("unparsed",))
