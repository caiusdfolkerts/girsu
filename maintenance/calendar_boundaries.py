"""Preserve calendar name occurrences at separately reviewed component boundaries.

Each exact version is dispatched separately. A parent range can contain its
seal or envelope. Numbered lines in such a child belong to the child only
for this boundary check. No date, year mapping or posting is inferred.
"""
import re

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, conservative_search_form, line_tokens, local_index
from .validator.common import NUMBERED


def decisions():
    return decisions_for("calendar_boundaries", key="line")


_ROYAL = {"{d}amar-{d}suen", "{d}szu-{d}suen"}
_EXTRA = {
    "kar2-har{ki}", "an-sza{ki}", "ar-bi2-lum{ki}", "si-ma-a-num2{ki}", "ha-ar-szum{ki}",
    "szi-ma-num2{ki}", "si-ma-{nu}num2{ki}", "hu-hu-uh2-nu-ri{ki}", "hu-hu-nu-ru{ki}",
    "si-ma-num2{um}{ki}", "si-ma-nu-um{ki}", "an-sza-an-na{ki}", "hu-uh3-nu-ri{ki}",
    "sza-ru-um{ki}", "an-sza-na{ki}", "si-ma-{nu}num2{um}{ki}", "hux(RI)-hu-nu-ri{ki}",
    "si-mu-ur4-um{ki}", "szu-me-lum{ki}", "si-mu-ru-u{ki}", "hu-ur5-ti{ki}",
}
_PLACES = _EXTRA | {
    "ki-masz{ki}", "si-mu-ru-um{ki}", "an-sza-an{ki}", "hu-hu-nu-ri{ki}",
    "sza-asz-ru-um{ki}", "si-ma-num2{ki}", "sza-asz-ru{ki}", "hu-uh2-nu-ri{ki}", "ha-ar-szi{ki}",
}
# The following line has its own independently attested entry role. A face
# change, an isolated numeral or a bare name would not establish this.
_FOLLOWING = {
    "P102118": (13, "i3-dub e2-duru5-ab-ba-kal-la-ta", "link1", "source"),
    "P108603": (14, "kiszib3 lugal-engar tum3-dam", "link2", "referenced_document_party"),
    "P116591": (43, "giri3 lugal-an-na-tum2", "link44", "intermediary"),
    "P132373": (34, "sza3 nigin6{ki}", "link4", "location"),
    "P202902": (12, "4(disz) ki lugal-me-lam2-ta", "link6", "source"),
    "P203452": (16, "ki sza13-dub-ba-sze3", "link4", "destination"),
    "P374426": (86, "giri3 lugal-an-na-tum2 im ur-e2-ninnu", "link89", "intermediary"),
}


def _plan(record, lines, n):
    doc = record["document"]
    ix = local_index(record)
    parts = doc["parts"]
    require(doc["coverage"]["status"] == "complete" and 1 <= n <= len(lines)
            and all(len(p["line_ranges"]) == 1 for p in parts), "different coverage or part extent")

    def extent(part):
        span, = part["line_ranges"]
        return range(span["start"], span["end"])

    def covering(i):
        return [p for p in parts if i in extent(p)]

    def owns(part, i):
        return covering(i) == [part]

    def spans(obj):
        return [sp for k in obj.get("evidence") or [] for sp in ix[k]["spans"]]

    def hits(obj, i):
        return [sp for sp in spans(obj) if sp["line"] == i]

    def unheld(keys):
        return all(q["support"] == "well_supported" and "alternatives" not in q
                   for q in record["qualifications"] if any(t["record_id"] in keys for t in q["targets"]))

    def occurrence(part, i):
        require(NUMBERED.match(lines[i - 1]), "expected numbered designation")
        words = line_tokens(lines[i - 1])
        require(words[:-2] in (["mu"], ["mu", "us2-sa"]), "different formula")
        name, end = words[-2:]
        require(((name in _ROYAL and end == "lugal") or (name in _PLACES and end == "ba-hul"))
                and conservative_search_form(name) == name, "different name or formula")
        prior = " ".join(line for line in lines[:i - 1] if NUMBERED.match(line))
        for a, b in ("[]", "<>"):
            require(prior.count(a) == prior.count(b) and prior.rfind(a) <= prior.rfind(b),
                    "open editorial context")
        dates = [d for d in doc["dates"] if hits(d, i)]
        require(len(dates) == 1, "competing or absent calendar")
        date, = dates
        key = date["id"]
        require(date["kind"] == "calendar" and date.get("year_formula") == " ".join(words)
                and hits(date, i) == [dict(line=i, token_start=0, token_end=len(words))]
                and set(date) <= {"id", "kind", "month_name", "year_formula", "evidence"}
                and all(covering(sp["line"]) == covering(i) and sp["line"] <= i for sp in spans(date)),
                "different date extent")
        require(not any(hits(obj, i) for obj in record["mentions"] + record["relations"] + doc["purposes"])
                and not any(hits(e.get("action") or {}, i) for e in record["entries"]),
                "represented name or competing clause")
        links = [(e, p) for e in record["entries"] for p in e.get("dates") or [] if p["ref"] == key]
        require(all(p["role"] == "document_date" for e, p in links)
                and any(e["part_id"] == part["id"] and hits(p, i) for e, p in links)
                and unheld({p["id"] for e, p in links}), "different or held date use")
        require(not any(t["record_id"] == key for q in record["qualifications"] for t in q["targets"])
                and not any(a["target"]["record_id"] == key for q in record["qualifications"]
                            for o in q.get("alternatives", {}).get("options", []) for a in o["assignments"]),
                "qualified date")
        return dict(date=key, part=part["id"], line=i, formula=" ".join(words))

    roots = [p for p in parts if owns(p, n)]
    require(len(roots) == 1 and roots[0]["kind"] in {"tablet", "envelope"}, "different part")
    part, = roots
    region = extent(part)
    require(lines[region.start - 1].strip() == "@" + part["kind"], "different physical marker")
    first = occurrence(part, n)
    later = [j for j in region if j > n and NUMBERED.match(lines[j - 1])]
    if not later:
        require(first["formula"].split()[-2] in _EXTRA, "already covered closing class")
        return [dict(first, boundary="end")]
    if owns(part, later[0]):
        sid = doc["source_id"]
        require(sid in _FOLLOWING, "unresolved continuation")
        j, native, key, role = _FOLLOWING[sid]
        require(key in ix, "missing following role")
        p = ix[key]
        require(later[0] == j and " ".join(line_tokens(lines[j - 1])) == native
                and any(e["part_id"] == part["id"] and p in (e.get("participants") or []) +
                        (e.get("places") or []) for e in record["entries"])
                and p["role"] == role and hits(p, j) and hits(ix[p["ref"]], j)
                and ix[p["ref"]]["part_id"] == part["id"]
                and unheld({key, p["ref"]}), "different following clause")
        return [dict(first, boundary="role", next_line=j, link=key)]

    def child_boundary(owner, line, following):
        children = [p for p in parts if p["parent_id"] == owner["id"] and extent(p).start > line]
        markers = {"seal": r"@seal [1-9][0-9]*", "envelope": "@envelope"}
        for child in children:
            kind = child["kind"]
            block = extent(child)
            require(kind in markers and (kind == "seal" or owner["kind"] == "tablet")
                    and block.stop <= extent(owner).stop
                    and re.fullmatch(markers[kind], lines[block.start - 1].strip()),
                    "different child boundary")
        for j in following:
            require(sum(j in extent(p) for p in children) == 1, "uncontained or competing continuation")
        child = next(p for p in children if following[0] in extent(p))
        envelopes = [p for p in children if p["kind"] == "envelope"]
        require(not envelopes or envelopes == [child], "unexpected envelope order")
        return child

    child = child_boundary(part, n, later)
    result = [dict(first, boundary=child["kind"], next_line=extent(child).start)]
    if child["kind"] == "envelope":
        # Repeat only a separately adopted, complete occurrence on the envelope.
        block = extent(child)
        for j in block:
            if " ".join(line_tokens(lines[j - 1])) != first["formula"]:
                continue
            require(len(result) == 1 and {p["id"] for p in parts if j in extent(p)}
                    == {part["id"], child["id"]}, "competing or misplaced envelope date")
            second = occurrence(child, j)
            after = [k for k in block if k > j and NUMBERED.match(lines[k - 1])]
            if after:
                seal = child_boundary(child, j, after)
                result.append(dict(second, boundary="seal", next_line=extent(seal).start))
            else:
                result.append(dict(second, boundary="envelope_end"))
    return result


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    require(plan and plan == _plan(record, lines, plan[0]["line"]), "changed calendar scope")
    editor = RecordBuilder._for_edit(record, original, namespace="calendar_boundary")
    changes = []
    for step in plan:
        n = step["line"]
        words = step["formula"].split()
        name = words[-2]
        royal = name in _ROYAL
        ev = editor.anchor(n, len(words) - 2, len(words) - 1)
        whole = editor.anchor(n, 0, len(words))
        mention = editor.mention("person" if royal else "place", [ev], step["part"], name)
        targets = [dict(record_id=mention, field="/kind")]
        refs = [whole, ev]
        premises = [step["date"]]
        title = None
        if royal:
            title = editor.add("relations", dict(subject_id=mention, type="title",
                               value=dict(code="unclassified", native_term="lugal"), evidence=[whole]), "rel")
            targets.extend(dict(record_id=title, field=path) for path in ("/value", "/subject_id"))
            text = (f"The lugal designation on line {n} names {name} as ruler in the year formula. "
                    "This occurrence supplies no party to the posting or additional royal act.")
        else:
            text = (f"The ba-hul year formula on line {n} names {name} with the place determinative. "
                    "This occurrence alone supplies no location for the posting.")
        if "next_line" in step:
            j = step["next_line"]
            refs.append(editor.anchor(j, 0, len(line_tokens(lines[j - 1]))))
            if step["boundary"] == "role":
                premises.append(step["link"])
                text += f" Line {j} gives a separate clause, {' '.join(line_tokens(lines[j - 1]))}."
            else:
                text += f" The {step['boundary']} beginning on line {j} is a separate physical component."
        qid = editor.qualify(targets, "well_supported", ["meaning", "permitted_use"], text,
                             refs, premise_refs=premises)
        changes.append(dict(id=mention, title=title, assessment=qid, targets=targets))
    return changes
