"""Names and titles in reviewed extended year designations.

Keep the calendar and its links intact. A place named later in the year
formula is distinct from the explicit complement of a royal title.
"""
import re

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index
from .validator.common import NUMBERED


def decisions():
    return decisions_for("royal_years", key="date")


_KINGS = {"{d}szu-{d}suen", "{d}amar-{d}suen", "{d}i-bi2-{d}suen", "{d}szul-gi"}
_UR = {"uri5{ki}-ma", "uri5{ki}-ma-ke4"}
_PLACES = {"ur-bi2-lum{ki}", "za-ab-sza-li{ki}", "umma{ki}", "si-ma-num2{ki}",
           "si-mu-ru-um{ki}", "ur-bi2-i3-lum{ki}", "sza-asz-ru-um{ki}"}
_SHULGI = {
    "P112956": "{d}nanna kar-zi-da e2-a-na i3-ku4?",
    "P123096": "{d}nanna kar-zi-da e2-a i3-kux(KWU147)",
    "P129410": "en {d}nanna masz-e bi2-pa3",
    "P111385": "e2 puzur4-isz-{d}da-gan mu-du3",
    "P108476": ("ur-bi2-lum{ki} si-mu-ru-um{ki} lu-lu-bu{ki} u3 kar2-har{ki}-ra "
                "1(asz)-esz-sze3 sagdu-bi szu-bur2-ra im-mi-ra"),
}


def _reading(sid, words):
    """Return exact positions of the name, attributes and geographic names."""
    require(len(words) >= 5 and words[0] == "mu" and words.count("mu") == 1, "different year opening")
    i = 2 if words[1] == "us2-sa" else 1
    name = words[i]
    require(name in _KINGS, "different royal name")
    if sid in _SHULGI:
        has_epithet = sid != "P111385"
        prefix = ("mu {d}szul-gi " + ("nita kal-ga " if has_epithet else "")
                  + "lugal uri5{ki}-ma lugal an-ub-da limmu2-ba-ke4 ")
        require(" ".join(words) == prefix + _SHULGI[sid], "different Shulgi clauses")
        j = 4 if has_epithet else 2
        attrs = ([(2, 4)] if has_epithet else []) + [(j, j + 2), (j + 2, j + 5)]
        return i, attrs, j + 1, list(range(9, 12)) + [13] if sid == "P108476" else []
    j = i + 1
    require(words[j] in {"lugal", "lugal-e"} and len(words) > j + 2, "different royal title")
    ur = j + 1 if words[j + 1] in _UR else None
    end = j + 2 if ur else j + 1
    require(not ur or words[j] == "lugal", "different Ur title")
    tail = words[end:]
    require(len(tail) >= 2 and tail[0] in {
        "ma2-gur8-mah", "na-ru2-a-mah", "na-ru2-a", "bad3", "e2", "ma-da", *_PLACES}
        and tail[-1] in {"mu-hul", "ba-hul", "mu-du3", "mu-ne-du3", "ba-du3",
                         "mu-ne-dim2", "mu-dim2", "mu-na-du3", "mu-na-dim2"}
        and all(re.fullmatch(r"[a-z0-9{}-]+", w) and w not in {"x", "n"} for w in tail)
        and all("{ki}" not in w or w in _PLACES for w in tail), "different year continuation")
    places = [k for k in range(end, len(words)) if words[k] in _PLACES]
    return i, [(j, end)], ur, places


def _context(record, lines, date):
    doc, ix = record["document"], local_index(record)
    sid = doc["source_id"]
    key = date["id"]
    require(doc["coverage"]["status"] == "complete" and date in doc["dates"]
            and date["kind"] == "calendar" and date.get("year_formula")
            and set(date) <= {"id", "kind", "year_formula", "day", "month_name", "evidence"},
            "different calendar")

    def spans(obj):
        return [s for k in obj.get("evidence") or [] for s in ix[k]["spans"]]

    def words(n):
        return line_tokens(lines[n - 1])

    numbers = sorted({s["line"] for s in spans(date)})
    starts = [n for n in numbers if NUMBERED.match(lines[n - 1]) and words(n)[:1] == ["mu"]]
    require(len(starts) == 1, "different year opening")
    first, = starts
    ns = list(range(first, numbers[-1] + 1))
    require(all(NUMBERED.match(lines[n - 1]) for n in ns) and
            [s for s in spans(date) if s["line"] >= first] ==
            [dict(line=n, token_start=0, token_end=len(words(n))) for n in ns],
            "different continuation or date extent")
    phrase = [w for n in ns for w in words(n)]
    expected = date["year_formula"] + ("?" if sid == "P112956" else "")
    require(expected == " ".join(phrase), "different literal year")
    _, attrs, _, _ = _reading(sid, phrase)
    pos = [n for n in ns for _ in words(n)]
    for start, end in attrs:
        require(pos[start] == pos[end - 1] or
                (sid == "P133529" and ns == [16, 17, 18, 19] and words(17) == ["uri5{ki}-ma-ke4"]),
                "split title")
    prior = " ".join(line for line in lines[:first - 1] if NUMBERED.match(line))
    for a, b in ("[]", "<>"):
        require(prior.count(a) == prior.count(b) and prior.rfind(a) <= prior.rfind(b),
                "open editorial context")

    def owners(n):
        return [p for p in doc["parts"] if any(r["start"] <= n < r["end"] for r in p["line_ranges"])]

    parts = owners(first)
    require(len(parts) == 1 and parts[0]["kind"] in {"tablet", "envelope"}
            and all(owners(n) == parts for n in numbers), "different physical part")
    part, = parts
    require(len(part["line_ranges"]) == 1 and
            not any(NUMBERED.match(lines[n - 1]) for n in range(ns[-1] + 1, part["line_ranges"][0]["end"])),
            "possible continuation")

    def hits(obj):
        return any(s["line"] in ns for s in spans(obj))

    require([d for d in doc["dates"] if hits(d)] == [date]
            and not any(hits(m) for m in record["mentions"] + doc["purposes"])
            and not any(hits(e.get("action") or {}) for e in record["entries"]),
            "competing clause or represented mention")
    prior_relations = [r for r in record["relations"] if hits(r)]
    checked = {key}
    if sid == "P112956":
        require(ns == [164, 165, 166, 167, 168] and len(prior_relations) == 5,
                "different native year clauses")
        for j, (n, rel) in enumerate(zip(ns, prior_relations, strict=True)):
            label = " ".join(words(n))
            ref, host, k = f"rel{140 + j}", f"entry{141 + j}", f"ev{547 + j}"
            require(rel == dict(id=ref, type="unclassified", subject_id=host, native_label=label,
                                value=dict(code="unclassified", native_term=label), evidence=[k])
                    and ix[host] == dict(id=host, kind="group", evidence=[k], part_id=part["id"])
                    and ix[k]["spans"] == [dict(line=n, token_start=0, token_end=len(words(n)))],
                    "changed native year label")
            checked.update([ref, host])
    else:
        require(not prior_relations, "existing year relation")
    links = [(e, p) for e in record["entries"] for p in e.get("dates") or [] if p["ref"] == key]
    require(any(e["part_id"] == part["id"] and hits(p) for e, p in links)
            and all(p["role"] == "document_date" for e, p in links), "different calendar use")
    checked.update(p["id"] for _, p in links)
    premises = []
    for q in record["qualifications"]:
        require(not any(a["target"]["record_id"] in checked or a["value"] == key
                        for o in q.get("alternatives", {}).get("options", []) for a in o["assignments"]),
                "competing date assessment")
        for target in q["targets"]:
            ref = target["record_id"]
            if ref in checked:
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and not ref.startswith(("rel", "entry")), "held date or existing label assessment")
                if ref == key and target["field"] == "/year_formula":
                    premises.append(q["reasoning_ref"])
    if sid == "P112956":
        require(premises == ["reason127"] and ix["q127"]["reasoning_ref"] == premises[0]
                and ix[premises[0]]["evidence_refs"] == date["evidence"], "changed royal reading")
    return dict(date=key, part=part["id"], lines=ns, formula=expected, premises=premises)


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    step, = plan
    require(step["date"] in ix and step == _context(record, lines, ix[step["date"]]),
            "changed closing year")
    sid = record["document"]["source_id"]
    words, ns = step["formula"].split(), step["lines"]
    i, attrs, ur, places = _reading(sid, words)
    b = RecordBuilder._for_edit(record, original, namespace="royal_year")
    pos = [(n, j) for n in ns for j in range(len(line_tokens(lines[n - 1])))]
    refs = [k for k in ix[step["date"]]["evidence"] if any(s["line"] in ns for s in ix[k]["spans"])]
    targets, mentions, relations = [], [], []

    def anchor(start, end):
        n, a = pos[start]
        m, z = pos[end - 1]
        if m == n:
            ev = b.anchor(n, a, z + 1)
        else:
            ev = b.anchors([dict(line=n, token_start=a, token_end=a + 1),
                            dict(line=m, token_start=z, token_end=z + 1)])
        if ev not in refs:
            refs.append(ev)
        return ev

    def target(key, *fields):
        targets.extend(dict(record_id=key, field="/" + field) for field in fields)

    def occurrence(k, kind, search):
        mid = b.mention(kind, [anchor(k, k + 1)], step["part"], search)
        mentions.append(mid)
        target(mid, "kind")
        if search != words[k]:
            target(mid, "search_form")
        return mid

    bearer = occurrence(i, "person", words[i])
    label = f"Line {ns[0]}" if len(ns) == 1 else f"Lines {ns[0]}–{ns[-1]}"
    text = (f"{label} of the year formula {'names' if len(ns) == 1 else 'name'} {words[i]}. "
            "The following royal wording belongs to this bearer within the date.")
    for j, (start, end) in enumerate(attrs):
        ev = anchor(start, end)
        native = b.literal([ev])
        epithet = native == "nita kal-ga"
        kind = "unclassified" if epithet else "title"
        obj = dict(type=kind, subject_id=bearer, evidence=[ev],
                   value=dict(code="unclassified", native_term=native))
        if epithet:
            obj["native_label"] = native
            text += " The epithet nita kal-ga precedes the two lugal titles."
        if sid == "P112956":
            rid = f"rel{141 + j}"
            obj.update(id=rid, scope_refs=[f"entry{142 + j}"])
            ix[rid].clear()
            ix[rid].update(obj)
            target(rid, "subject_id", "scope_refs")
            if not epithet:
                target(rid, "type")
        else:
            rid = b.add("relations", obj, "rel")
            target(rid, "subject_id", "value")
        relations.append(rid)
        if ur is not None and start < ur < end:
            place = occurrence(ur, "place", "uri5{ki}")
            aff = b.add("relations", dict(type="affiliation", subject_id=bearer, object_id=place,
                        evidence=obj["evidence"], scope_refs=[*obj.get("scope_refs", []), rid]), "rel")
            relations.append(aff)
            target(aff, "subject_id", "object_id", "scope_refs")
            text += (f" In {' '.join(native.split())}, the place uri5{{ki}} qualifies this kingship alone. "
                     "Its search form excludes the ending of the title.")
    for k in places:
        occurrence(k, "place", words[k].removesuffix("-ra"))
    if places:
        text += (" The later place determinative marks a separate geographic name." if len(places) == 1 else
                 " The later place names form a separate list. The last search form excludes final -ra.")
    if sid == "P112956":
        text += " The query on i3-ku4? stands at the end of the formula, outside the titles."
    text += " The formula supplies no party or site for the posting and no independent event."
    q = b.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                  text, refs, premise_refs=[step["date"], *step["premises"]])
    return [dict(id=bearer, mentions=mentions, relations=relations, assessment=q)]
