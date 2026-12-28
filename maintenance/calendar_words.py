"""Reviewed month restorations and written ordinal signs in native year keys."""
import re

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, conservative_search_form, line_tokens, local_index


def decisions():
    return decisions_for("calendar_words", key="id")


def _month(step, words, start, claims, index):
    old = step["prior"].removeprefix("iti ")
    tail = step["clause"].lstrip("[").removeprefix("iti ")
    require(len(claims) == 1 and claims[0]["id"] == step["claim"]
            and any(span["line"] == step["line"] and span["token_start"] <= start
                    and span["token_end"] == len(words)
                    for ref in index[claims[0]["reasoning_ref"]]["evidence_refs"]
                    for span in index[ref]["spans"])
            and words[start] in ("[iti", "iti")
            and " ".join(words[:start + 1]).count("[") == 1
            and "]" not in " ".join(words[:start + 1])
            and old.count("]") == 1 and re.fullmatch(r"[a-z0-9{}()#\] -]+", old)
            and (tail == old or tail == "(ezem) {d}]li9-si4 KI/KAM?" and tail == old + " KI/KAM?")
            and conservative_search_form(old) == step["new"], "changed restored month")


def _year(step, words, start, date):
    value = conservative_search_form(" ".join(words))
    match = re.fullmatch(r"mu (\S+) a-ra2 ([239])\(disz\)-kam(?:-asz)?(?: ba-hul)?", value)
    require(start in (0, 1) and match and value == step["new"]
            and step["prior"] == value.removeprefix("mu ").replace("(disz)", "")
            and date.get("occurrence", {}).get("value", match[2]) == match[2],
            "changed written year ordinal")


def repair(record, plan, original):
    doc = record["document"]
    text, lines = _witness(doc, original)
    index = local_index(record)
    ready = []
    for step in plan:
        key, field, ev = step["id"], step["field"], step["evidence"]
        date = index[key]
        target = dict(record_id=key, field="/" + field)
        claims = [q for q in record["qualifications"] if target in q["targets"]]
        n = step["line"]
        words = line_tokens(lines[n - 1])
        start = step["start"]
        require(date in doc["dates"] and date["kind"] == "calendar"
                and date[field] == step["prior"] and ev in date["evidence"]
                and index[ev]["spans"] == [dict(line=n, token_start=start, token_end=len(words))]
                and text[ev] == step["clause"] == " ".join(words[start:])
                and all(q["support"] == "well_supported" and "alternatives" not in q
                        for q in claims), "changed or disputed calendar reading")
        if field == "month_name":
            _month(step, words, start, claims, index)
        else:
            require(field == "year_formula", "unexpected date component")
            _year(step, words, start, date)
        ready.append((date, step, len(words)))
    require(ready and len({d["id"] for d, _, _ in ready}) == len(ready), "repeated date")
    editor = RecordBuilder._for_edit(record, original, namespace="datewords")
    for date, step, count in ready:
        date[step["field"]] = step["new"]
        if step["field"] == "year_formula" and step["start"]:
            # The prior anchor omits mu. Keep it for any existing assessment.
            slot = date["evidence"].index(step["evidence"])
            date["evidence"][slot] = editor.anchor(step["line"], 0, count)
    return [dict(step) for step in plan]
