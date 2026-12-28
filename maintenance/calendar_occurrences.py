"""Preserve an explicit name occurrence inside an independently adopted year.

No posting, place role, participant, identity or date interpretation changes.
Only exact whole formulas are in scope. The dispatcher checks the prior hash.
"""

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index
from .validator.common import NUMBERED


def decisions():
    return decisions_for("calendar_occurrences", key="line")


_ROYAL = {"{d}amar-{d}suen", "{d}szu-{d}suen"}
_PLACES = {"ki-masz{ki}", "si-mu-ru-um{ki}", "an-sza-an{ki}", "hu-hu-nu-ri{ki}",
           "sza-asz-ru-um{ki}", "si-ma-num2{ki}", "sza-asz-ru{ki}", "hu-uh2-nu-ri{ki}",
           "ha-ar-szi{ki}"}


def _context(record, ix, lines, n):
    doc = record["document"]
    require(doc["coverage"]["status"] == "complete" and 1 <= n <= len(lines)
            and NUMBERED.match(lines[n - 1]), "expected complete record and numbered line")
    words = line_tokens(lines[n - 1])
    require(words[:-2] in (["mu"], ["mu", "us2-sa"]), "different year designation")
    name, end = words[-2:]
    require((name in _ROYAL and end == "lugal") or (name in _PLACES and end == "ba-hul"),
            "unexamined name or year formula")
    # Do not silently adopt a sign inside an earlier multiline restoration.
    prior = " ".join(line for line in lines[:n - 1] if NUMBERED.match(line))
    require(prior.rfind("[") <= prior.rfind("]") and prior.rfind("<") <= prior.rfind(">"),
            "open editorial context")
    parts = [p for p in doc["parts"] if any(r["start"] <= n < r["end"] for r in p["line_ranges"])]
    require(len(parts) == 1 and parts[0]["kind"] in {"tablet", "envelope"}, "different part")
    part = parts[0]
    require(not any(NUMBERED.match(lines[j - 1]) for r in part["line_ranges"]
                    for j in range(max(n + 1, r["start"]), r["end"])), "internal year or continuation")

    def hits(obj):
        return [s for k in obj.get("evidence") or [] for s in ix[k]["spans"] if s["line"] == n]

    dates = [d for d in doc["dates"] if hits(d)]
    require(len(dates) == 1, "competing or absent calendar")
    date = dates[0]
    formula = " ".join(words)
    require(date["kind"] == "calendar" and date.get("year_formula") == formula
            and hits(date) == [dict(line=n, token_start=0, token_end=len(words))]
            and "occurrence" not in date and "year_number" not in date,
            "different calendar or year extent")
    key = date["id"]
    require(not any(hits(z) for z in record["mentions"] + record["relations"] + doc["purposes"])
            and not any(hits(e.get("action") or {}) for e in record["entries"]),
            "already represented or independent clause")
    links = [p for e in record["entries"] for p in e.get("dates") or [] if p["ref"] == key]
    require(links and all(p["role"] == "document_date" for p in links), "different calendar use")
    require(not any(t["record_id"] == key for q in record["qualifications"] for t in q["targets"])
            and not any(a["target"]["record_id"] == key for q in record["qualifications"]
                        for o in q.get("alternatives", {}).get("options", []) for a in o["assignments"]),
            "prior or competing date assessment")
    return dict(date=key, part=part["id"], line=n, formula=formula)


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    step, = plan
    n = step["line"]
    require(step == _context(record, ix, lines, n), "different calendar context")
    words = step["formula"].split()
    name = words[-2]
    royal = name in _ROYAL
    editor = RecordBuilder._for_edit(record, original, namespace="calendar_name")
    ev = editor.anchor(n, len(words) - 2, len(words) - 1)
    whole = editor.anchor(n, 0, len(words))
    mention = editor.mention("person" if royal else "place", [ev], step["part"], name)
    targets = [dict(record_id=mention, field="/kind")]
    title = None
    if royal:
        title = editor.add("relations", dict(subject_id=mention, type="title",
                           value=dict(code="unclassified", native_term="lugal"), evidence=[whole]), "rel")
        targets.extend(dict(record_id=title, field=path) for path in ("/value", "/subject_id"))
        text = (f"On line {n}, lugal identifies {name} as the ruler named in the year formula. "
                "This occurrence supplies no party to the posting or additional royal act.")
    else:
        text = (f"Line {n} names {name} with the place determinative in the ba-hul year formula. "
                "This calendar reference alone supplies no location for the posting.")
    claim = editor.qualify(targets, "well_supported", ["meaning", "permitted_use"], text,
                           [whole, ev], premise_refs=[step["date"]])
    return [dict(id=mention, title=title, assessment=claim, targets=targets)]
