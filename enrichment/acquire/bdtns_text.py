"""BDTNS text receipts. Read layout in memory and discard the readings.

The earlier record cache contains explicit contributor roles but no text
section. Export the two kinds of evidence separately on the same record link.
"""
from __future__ import annotations

from collections import Counter
import json
import re

from lxml import html

MARK = b"\n<!--girsu-row-counts "
ROLES = {"Transliteration of text": "text", "Partial transliteration of text": "text",
         "Transliteration of seal": "seal"}


def profile(body):
    """Count HTML display rows, not equivalent lines of ATF, signs or readings."""
    if b"C8DCCE" not in body.upper():
        return {}
    doc = html.fromstring(body.decode("utf-8", "replace"))
    section = "text"
    counts = {"text": Counter(), "seal": Counter()}
    for tr in doc.xpath('//tr[translate(@bgcolor,"abcdef","ABCDEF")="#C8DCCE"]'):
        cells = tr.xpath("./td")
        if len(cells) != 2:
            continue
        label, content = (" ".join(e.text_content().split()) for e in cells)
        if not label and not content:
            continue
        if re.search(r"\bSeal\b", label, re.I):
            section = "seal"
        if not content:
            continue
        row = counts[section]
        row["nonempty_rows"] += 1
        if re.search(r"\d", label):
            row["numbered_rows"] += 1
        if re.fullmatch(r"[-‐‑‒–—―_\s]{3,}", content):
            row["dash_rows"] += 1
        elif any(c.isalnum() for c in content):
            row["alphanumeric_rows"] += 1
    return {k: dict(v) for k, v in counts.items() if v}


def encode(body):
    values = profile(body)
    if not values:
        return b""
    return MARK + json.dumps(values, sort_keys=True).encode() + b"-->"


def take(raw):
    body, mark, tail = raw.partition(MARK)
    return body, json.loads(tail.removesuffix(b"-->")) if mark else {}


def resources(bid, url, contributors, counts):
    for section in ("text", "seal"):
        observed = counts.get(section, {})
        credits = [c for c in contributors if ROLES.get(c.get("role")) == section and c.get("credit")]
        # A revision or an image credit alone does not establish a transliteration.
        if not credits and not (observed.get("numbered_rows") and observed.get("alphanumeric_rows")):
            continue
        item = dict(kind="transliteration" if section == "text" else "seal_transliteration",
                    label=f"BDTNS {bid} ({section})", url=url, status="asserted",
                    url_basis="bdtns_display_rows" if observed.get("alphanumeric_rows")
                              else "bdtns_contributor_role")
        if credits:
            item["credit"] = [c["credit"] + (" (" + c["year"] + ")" if c.get("year") else "")
                              for c in credits]
            if all(c["role"].startswith("Partial") for c in credits):
                item["partial_credit"] = True
        yield item
