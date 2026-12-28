"""Check calendar components and keep anchored occasions distinct from counts."""

import re

from . import _witness
from .common import line_tokens


_ORDINAL = re.compile(
    r"(?<!\S)u4 (?:(?P<tens>[123])\(u\)(?: (?P<minus>la2 )?"
    r"(?P<ones>[1-9])\(disz(?:@t)?\))?|(?P<single>[1-9])\(disz(?:@t)?\))[- ]kam(?=\s|$)"
)


_MARKERS = {"/year_formula": "mu", "/month_name": "iti"}


def _designation(key, field, value):
    if value is None:
        return
    if "<<" in value or ">>" in value:
        yield f"{key}{field}: preserve deletion notation in evidence, not the calendar search key"
    # A surviving place or deity determinative cannot name a lost event.
    lexical = re.sub(r"\{(?:ki|d)[#?!]*\}", " ", value)
    words = re.findall(r"[^\W_]+", lexical)
    if words and words[0] == _MARKERS[field]:
        words.pop(0)
    if all(word == "x" for word in words):
        yield f"{key}{field}: no readable designation, use a qualified null"


def _days(dates, evidence):
    for date in dates:
        text = " ".join(evidence[k] for k in date["evidence"])
        # A span may include both endpoints or a separate elapsed-day clause.
        if len(re.findall(r"(?<![a-zA-Z])u4\b", text)) != 1 or "ba-zal" in text:
            continue
        match = _ORDINAL.search(text)
        if not match:
            continue
        value = 10 * int(match["tens"] or 0)
        value += (-1 if match["minus"] else 1) * int(match["ones"] or match["single"] or 0)
        if date["day"] != value:
            yield f"{date['id']}: day {date['day']} disagrees with {match[0]} ({value})"


def _ordinal_counts(record, occurrences, dates, lines):
    anchors = {a["id"]: a["spans"] for a in record["document"]["evidence"]}

    def positions(obj):
        for ref in obj["evidence"]:
            for span in anchors[ref]:
                for pos in range(span["token_start"], span["token_end"]):
                    yield span["line"], pos

    # -kam can also mark a predication. Only an adopted occurrence identifies
    # the numeral as ordinal. Equal signs elsewhere have independent readings.
    ordinals = {(line, pos) for occ in occurrences for line, pos in positions(occ)
                if re.fullmatch(r"[1-9]\((?:disz(?:@t)?|u)\)-kam", line_tokens(lines[line - 1])[pos])}
    days = set()
    for date in dates:
        for ref in date["evidence"]:
            for span in anchors[ref]:
                line = span["line"]
                tokens = line_tokens(lines[line - 1])
                if (_ORDINAL.fullmatch(" ".join(tokens)) and span["token_start"] == 0
                        and span["token_end"] == len(tokens)):
                    days.update((line, i) for i, t in enumerate(tokens) if "(" in t)
    if not ordinals and not days:
        return
    for entry in record.get("entries", ()):
        for measure in entry.get("measurements") or []:
            value = measure["adopted"] or {}
            if value.get("dimension") != "count" and "count" not in value.get("components", {}):
                continue
            for term in (measure["expression"] or {}).get("terms", []):
                if term.get("deleted"):
                    continue
                used = set(positions(term))
                if ordinals & used:
                    yield f"{term['id']}: occurrence ordinal also adopted as a count"
                if days & used:
                    yield f"{term['id']}: calendar day also adopted as a count"


def errors(record, original):
    doc = record["document"]
    for date in doc["dates"]:
        for field in _MARKERS:
            yield from _designation(date["id"], field, date.get(field[1:]))
    for q in record.get("qualifications", []):
        for opt in q.get("alternatives", {}).get("options", []):
            for assignment in opt["assignments"]:
                target = assignment["target"]
                if target["field"] in _MARKERS:
                    key = f"{q['id']}/{opt['id']}/{target['record_id']}"
                    yield from _designation(key, target["field"], assignment["value"])

    dates = [d for d in doc["dates"] if d.get("day") is not None]
    occurrences = [obj["occurrence"] for obj in doc["dates"] + record.get("entries", [])
                   if "occurrence" in obj and obj["occurrence"]["value"] is not None]
    if dates or occurrences:
        evidence, lines = _witness(doc, original)
        yield from _days(dates, evidence)
        yield from _ordinal_counts(record, occurrences, dates, lines)
