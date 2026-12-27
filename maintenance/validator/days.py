"""Check arithmetic only for a single explicit day ordinal at an adopted date."""

import re

from . import _witness


_ORDINAL = re.compile(
    r"(?<!\S)u4 (?:(?P<tens>[123])\(u\)(?: (?P<minus>la2 )?"
    r"(?P<ones>[1-9])\(disz(?:@t)?\))?|(?P<single>[1-9])\(disz(?:@t)?\))[- ]kam(?=\s|$)"
)


def errors(record, original):
    doc = record["document"]
    dates = [d for d in doc["dates"] if d.get("day") is not None]
    if not dates:
        return
    evidence, _ = _witness(doc, original)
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
