"""Promote tightly scoped, already-attached kiszib3 labels to V1 party roles.

A party to this record is distinct from a party named on the contents of
a basket of tablets. Neither assertion identifies an imprinter. Keep a
native marker scoped to precisely the entries that supplied the links.
"""

import re

from . import documentary
from .storage import decisions_for, require
from .validator import _witness, local_index
from .validator.common import line_tokens


def decisions():
    return decisions_for("attribution", key="mention")


# The body contexts exclude quotations, further documents and sealing
# predicates. The positive evidence must still be verified independently.
_EXCLUDE = re.compile(
    r"pisan[- ]dub|gaba-ri|tum3-dam|de6-dam|zi-re-dam|ib2-ra|i3-bi2-ra|"
    r"ki-inim-ma|dub gid2-da|dub-szu|\bi3-gal2\b|\bnu-ra\b")
_NUMBERED = re.compile(r"^\s*\d+[A-Za-z'′?]*\.")
_REASONS = {
    "legend": "The sole body kiszib3 names the documentary party. "
              "The separate legend has the same spelling. Its ownership and the "
              "question of personal identity remain separate.",
    "body": "The intact name and kiszib3 belong to the present posting. "
            "The separate legend has a compatible assessed reading. Its damage "
            "does not alter the written body name or identify an imprinter.",
    "closing": "The sole kiszib3 follows the stated ki source and closes this "
               "posting before its date. Preserve the party independently of "
               "any legend, receipt or actual sealing.",
    "intermediary": "The named party under kiszib3 follows the stated source "
                    "and precedes a separate intermediary and the date. Its "
                    "documentary role leaves the intermediary distinct.",
    "marked_name": "The intact body marker and the surviving name material "
                   "support a documentary party. The assessed spelling has "
                   "independent support in the intact legend. This does not "
                   "merge occurrences or settle who used the seal.",
    "basket": "The pisan-dub-ba heading identifies a basket of tablets. The "
              "kiszib3 names a party of the sealed documents described there. "
              "It does not name a party sealing the label.",
}


def _on(index, obj, line):
    return any(s["line"] == line for k in obj["evidence"] for s in index[k]["spans"])


def _closing(index, entries, rows, line):
    # The source and date must belong to each existing entry scope.
    numbers = list(rows)
    j = numbers.index(line)
    if not j or j + 1 == len(numbers):
        return None
    prior, end = numbers[j - 1], numbers[j + 1]
    if not rows[prior].startswith("ki ") or not rows[prior].endswith("-ta"):
        return None
    witness = [prior, end]
    if rows[end].startswith("giri3 ") and j + 2 < len(numbers):
        if not all(any(p["role"] == "intermediary" and p["ref"] and _on(index, p, end)
                       for p in e["participants"]) for e in entries):
            return None
        end = numbers[j + 2]
        witness.append(end)
    if not rows[end].startswith(("iti ", "mu ")):
        return None
    for e in entries:
        if not any(p["role"] == "source" and p["ref"] and _on(index, p, prior)
                   for p in e["participants"]):
            return None
        if not any(d["role"] == "document_date" and d["ref"]
                   and index[d["ref"]]["kind"] == "calendar"
                   and _on(index, index[d["ref"]], end) for d in e.get("dates") or []):
            return None
    return witness


def _context(record, index, entries, rows, line, name):
    doc = record["document"]
    part = name["part_id"]
    text = " ".join(rows.values())
    if rows[min(rows)] == "pisan-dub-ba":
        require(index[part]["kind"] in {"tablet", "block"}
                and all((e.get("action") or {}).get("type") in {"reference", "custody"}
                        and not e.get("measurements") for e in entries),
                "check the scope of the basket label")
        return "basket", min(rows)

    marked = name["search_form"] != name["literal"]
    if marked:
        literal = name["literal"]
        readings = [q for q in record["qualifications"] if any(
            t["record_id"] == name["id"] and t["field"] == "/search_form"
            for t in q["targets"])]
        require(literal.translate(str.maketrans("", "", "[]#<>")) == name["search_form"]
                and re.search(r"[a-zA-Z]", re.sub(r"\[[^]]*\]|<[^>]*>", "", literal))
                and readings and all(q["support"] == "well_supported"
                                     and not q.get("alternatives") for q in readings),
                "check the assessed body spelling")
    require(doc.get("document_type") in {None, "account", "receipt", "expenditure",
                                         "inventory", "other"}
            and index[part]["kind"] in {"tablet", "envelope"}
            and name["kind"] == "person"
            and not re.search(r"[?#<>!\[\]]|\.\.\.|\bx\b", name["search_form"])
            and text.count("kiszib3") == 1 and rows[line].startswith("kiszib3 ")
            and not _EXCLUDE.search(text.translate(str.maketrans("", "", "[]#!?<>"))),
            "check other documents, clauses or marked readings")
    require(all((e.get("action") or {}).get("state") in {None, "stated", "source_asserts_completed"}
                for e in entries)
            and not any((e.get("action") or {}).get("type") == "document_requirement"
                        for e in record["entries"]),
            "check the documentary stage")
    owners = [r for r in record["relations"] if r["type"] == "seal_owner"]
    if len(owners) == 1:
        rel, = owners
        owner = index.get(rel["subject_id"])
        seal = index.get(rel["object_id"])
        # A separate seal part can follow the envelope without an explicit
        # parent pointer. The sole body cue must then be on that envelope.
        kinds = [p["kind"] for p in doc["parts"]]
        adjacent = (kinds == [index[part]["kind"], "seal"]
                    or (kinds == ["tablet", "envelope", "seal"]
                        and index[part]["kind"] == "envelope"))
        same_part = (seal and seal["kind"] == "seal"
                     and (seal["parent_id"] == part or (seal["parent_id"] is None and adjacent))
                     and owner and owner["part_id"] == seal["id"] and owner["kind"] == "person"
                     and owner["search_form"] == name["search_form"])
        if same_part and owner["literal"] == name["search_form"]:
            pos = index[owner["evidence"][0]]["spans"][0]
            require(pos["line"] > line
                    and rows[pos["line"]].split()[pos["token_start"]] == owner["literal"],
                    "check independent legend spelling")
            return ("marked_name" if marked else "legend"), rel["id"]
    require(not marked, "marked body spelling without an intact legend")
    close = _closing(index, entries, rows, line)
    if not close and len(owners) == 1 and same_part:
        # A supplied legend cannot independently restore a body reading.
        # The intact attribution stands in the body before its own closure.
        literal = owner["literal"]
        readings = [q for q in record["qualifications"] if any(
            t["record_id"] == owner["id"] and t["field"] == "/search_form"
            for t in q["targets"])]
        pos = index[owner["evidence"][0]]["spans"][0]
        require(re.sub(r"[#\[\]]", "", literal) == name["literal"]
                and re.search(r"[a-zA-Z]", re.sub(r"\[[^]]*\]", "", literal))
                and readings and all(q["support"] == "well_supported" and not q.get("alternatives")
                                     for q in readings)
                and pos["line"] > line
                and rows[pos["line"]].split()[pos["token_start"]] == literal
                and any(line < n < pos["line"] and rows[n].startswith(("iti ", "mu "))
                        and any(_on(index, date, n) and date["kind"] == "calendar"
                                for date in doc["dates"]) for n in rows),
                "check the body, closing date and assessed legend")
        return "body", rel["id"]
    require(close, "no matching intact legend or source and date frame")
    return ("closing" if len(close) == 2 else "intermediary"), close


def _step(record, index, rows, ref):
    name = index[ref]
    key, = name["evidence"]
    span, = index[key]["spans"]
    n, start = span["line"], span["token_start"]
    words = rows[n].split()
    label = words[start - 1] if start else ""
    require(name["kind"] in {"person", "unnamed_role_holder"} and name["search_form"]
            and label in {"kiszib3", "[kiszib3]"}
            and " ".join(words[start:span["token_end"]]) == name["literal"]
            and not any(k.startswith("character_") for k in span),
            f"{ref}: check the occurrence after kiszib3")
    pairs = [(e, p) for e in record["entries"] for p in e.get("participants") or []
             if p["ref"] == ref]
    labels = {p.get("native_label") for _, p in pairs}
    require(len(labels) == 1, "check differing literal roles")
    native, = labels
    require(native in {"kiszib3", "kiszib3 " + name["literal"]},
            "check more extensive caption wording")
    require(pairs and all(e["part_id"] == name["part_id"] and p["role"] == "unclassified"
                          and _on(index, p, n)
                          for e, p in pairs), f"{ref}: changed participant or scope")
    host = {e["id"] for e, _ in pairs}
    links = [p["id"] for _, p in pairs]
    require(len(links) == len(host), f"{ref}: duplicate participant")
    role_support = False
    for q in record["qualifications"]:
        for target in q["targets"]:
            k, field = target["record_id"], target["field"]
            if k in links or (k in host and field == "/participants"):
                require(q["support"] == "well_supported" and not q.get("alternatives")
                        and field != "/native_label", f"{ref}: dependent participant assessment")
                if k in links and field == "/role":
                    role_support = True
    require(label == "kiszib3" or role_support, f"{ref}: supplied marker without role support")
    context, witness = _context(record, index, [e for e, _ in pairs], rows, n, name)
    result = dict(mention=ref, line=n, clause=rows[n], links=links,
                  entries=[e["id"] for e, _ in pairs], context=context, witness=witness)
    if native != "kiszib3":
        require(label == "kiszib3" and start == 1 and not name["literal"].count(" ")
                and all(any(z["line"] == n and z["token_start"] == 0
                            and z["token_end"] >= 2 for k in p["evidence"]
                            for z in index[k]["spans"]) for _, p in pairs),
                "check exact named caption")
        result["caption"] = native
    return result


def _rows(record, original):
    _, lines = _witness(record["document"], original)
    return {i: " ".join(line_tokens(x)) for i, x in enumerate(lines, 1)
            if _NUMBERED.match(x)}


def repair(record, plan, original):
    index = local_index(record)
    rows = _rows(record, original)
    require(plan and all(step == _step(record, index, rows, step["mention"]) for step in plan),
            "changed attribution evidence")
    edits = []
    for step in plan:
        context = step["context"]
        role = "referenced_document_party" if context == "basket" else "document_party"
        for key in step["links"]:
            p = index[key]
            prior = p.copy()
            del p["native_label"]
            p["role"] = role
            edits.append(dict(id=key, prior=prior, role=role, line=step["line"],
                              reason=_REASONS[context]))

    changes = documentary.attribute(record, original)
    markers = {tuple(c["links"]): c for c in changes}
    require(len(markers) == len(changes)
            and set(markers) <= {tuple(step["links"]) for step in plan},
            "check native attribution coverage")
    for step in plan:
        change = markers.get(tuple(step["links"]))
        if change is None:
            # Some heads already record both the literal caption and its exact scope.
            require("caption" not in step and any(r["type"] == "unclassified" and r["subject_id"] == step["mention"]
                        and r.get("scope_refs") == step["entries"]
                        and r.get("native_label") == "kiszib3"
                        and _on(index, r, step["line"]) for r in record["relations"])
                    and not any(t["record_id"] in step["links"]
                                or (t["record_id"] in step["entries"] and t["field"] == "/participants")
                                for q in record["qualifications"] for t in q["targets"]),
                    "check existing native marker and dependent qualifications")
            continue
        rel = next(r for r in record["relations"] if r["id"] == change["id"])
        require(rel["subject_id"] == step["mention"] and rel["scope_refs"] == step["entries"]
                and change["cue"][0] == step["line"], "changed native marker scope")
        if "caption" in step:
            require(change["prior"] is None, "check pre-existing caption")
            rel["native_label"] = rel["value"]["native_term"] = step["caption"]
            change["caption"] = step["caption"]
        edits.append(change)

    if record["document"]["source_id"] == "P207256":
        note = index["reason2"]
        old = "Bazi is the named party of the sealed documents described by the basket label; kiszib3 is retained on his exact link."
        new = ("Bazi is the named party of the sealed documents described by the basket label. "
               "The kiszib3 marker retains the same entry scope.")
        require(note["text"].startswith(old), "check Bazi marker wording")
        edits.append(dict(id=note["id"], prior=note["text"], reason="Locate the retained native marker."))
        note["text"] = new + note["text"][len(old):]
    return edits
