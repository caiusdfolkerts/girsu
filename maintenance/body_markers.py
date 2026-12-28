"""Index present-document kiszib3 parties by their own written occurrences.

The exact predecessor gate is mandatory. The body clause, posting and closing
date establish scope. Seal legends are checked for distinct existing occurrences
but do not supply a party or an identity assignment.
"""
import re
from copy import deepcopy

from . import attribution, documentary
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("body_markers", key="mention")


def _spans(ix, obj):
    return [span for ev in obj["evidence"] for span in ix[ev]["spans"]]


def _on(ix, obj, line):
    return any(s["line"] == line for s in _spans(ix, obj))


def _assessments(record, ix, mention, entries, links, line):
    claims = []
    for q in record["qualifications"]:
        relevant = [t for t in q["targets"] if t["record_id"] in [mention, *links]
                    or (t["record_id"] in entries and t["field"] == "/participants")]
        require(not any(a["target"]["record_id"] in [mention, *links, *entries]
                        or a["value"] in [mention, *links]
                        for opt in q.get("alternatives", {}).get("options", [])
                        for a in opt["assignments"]), "competing scope")
        if relevant:
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    "dependent or disputed party")
            note = ix[q["reasoning_ref"]]
            require(all(t["field"] in ("/kind", "/ref", "/role", "/participants")
                            for t in relevant)
                    and any(s["line"] == line for k in note["evidence_refs"]
                            for s in ix[k]["spans"]), "dependent or disputed party")
            claims.append([q, note])
    return claims


def _closure(ix, entry, rows, line):
    links = [d for d in entry.get("dates", []) if d["role"] == "document_date" and d["ref"]]
    require(len(links) == 1, "changed documentary date")
    date = ix[links[0]["ref"]]
    require(date["kind"] in ("calendar", "interval"), "different time scope")
    closing = [n for n, text in rows.items() if n > line and _on(ix, date, n)
               and text.startswith(("iti ", "iti# ", "mu ", "mu# "))]
    require(closing, "no closing label for the posting")
    amounts = [m for m in entry.get("measurements", []) if m["function"] == "amount"]
    terms = [t for m in amounts for t in (m.get("expression") or {}).get("terms", [])]
    before = sorted({s["line"] for term in terms for s in _spans(ix, term)})
    require(before and all(n < line and n in rows for n in before), "interleaved or unbound amount")
    return [before, links[0]["id"], date["id"], closing]


def describe(record, original, mention):
    doc = record["document"]
    ix = local_index(record)
    _, lines = _witness(doc, original)
    name = ix[mention]
    part = ix[name["part_id"]]
    spans = _spans(ix, name)
    require(len(spans) == 1 and name in record["mentions"] and name["kind"] == "person"
            and part["kind"] in ("tablet", "envelope")
            and name["literal"] == name["search_form"], "changed body occurrence")
    line = spans[0]["line"]
    words = line_tokens(lines[line - 1])
    rows = {n: " ".join(line_tokens(text)) for n, text in enumerate(lines, 1)
            if attribution._NUMBERED.match(text)
            and any(p["start"] <= n < p["end"] for p in part["line_ranges"])}
    literal = name["literal"]
    require(line in rows and spans == [dict(line=line, token_start=1, token_end=2)]
            and words[:2] == ["kiszib3", literal] and re.fullmatch(r"[a-zA-Z0-9{}-]+", literal)
            and not literal.endswith(("-ka", "-ke4", "-kam", "-ta", "-sze3"))
            and not re.search(r"(?<!\w)[xn](?!\w)", literal)
            and sum(s.count("kiszib") for s in lines) == 1, "changed or marked body cue")
    tail = words[2:]
    require(not tail or (len(tail) == 2 and tail[0] in ("dumu", "[dumu]")
                          and re.fullmatch(r"[a-zA-Z0-9{}-]+", tail[1])
                          and not tail[1].endswith(("-ka", "-ke4", "-ta", "-sze3")))
            or tail in (["ugula"], ["ugula", "usz-bar"], ["szabra"], ["ra-gaba"],
                        ["dumu-na"], ["lu2", "lunga"], ["kuruszda"]),
            "check dependent caption")
    if "[dumu]" in tail:
        require(any(r["type"] == "child_of" and r["subject_id"] == mention
                    and _on(ix, r, line) and ix[r["object_id"]]["literal"] == tail[1]
                    and any(q["support"] == "well_supported"
                            and any(t["record_id"] == r["id"] for t in q["targets"])
                            for q in record["qualifications"]) for r in record["relations"]),
                "unassessed dependent restoration")
    pairs = [(e, p) for e in record["entries"] for p in e.get("participants", [])
             if p["ref"] == mention]
    entries = [e["id"] for e, p in pairs]
    links = [p["id"] for e, p in pairs]
    require(entries and entries == [e["id"] for e in record["entries"]]
            and len(set(entries)) == len(entries)
            and all(e["part_id"] == part["id"] and p["role"] == "unclassified"
                    and p["native_label"] in ("kiszib3", rows[line])
                    and any(s["line"] == line and s["token_start"] == 0 and s["token_end"] >= 2
                            and (p["native_label"] == "kiszib3" or s["token_end"] == len(words))
                            and "character_start" not in s for s in _spans(ix, p))
                    for e, p in pairs), "changed documentary scope")
    require(not any(p["role"] in ("document_party", "referenced_document_party")
                    for e, _ in pairs for p in e["participants"])
            and not any(r["type"] == "unclassified" and "kiszib" in r["native_label"]
                        for r in record["relations"]), "earlier documentary attribution")
    require(all((e.get("action") or {}).get("state") in (None, "stated", "source_asserts_completed")
                and (e.get("action") or {}).get("type") != "document_requirement" for e, _ in pairs)
            and not attribution._EXCLUDE.search(" ".join(rows.values()))
            and not re.search(r"su-su-dam|ib2-ra|i3-bi2|tum3|gaba-ri|mu-gal2|ba-an-ra|pisan-dub",
                              " ".join(rows.values())), "different documentary stage")
    closure = [_closure(ix, e, rows, line) for e, _ in pairs]
    require(len({c[2] for c in closure}) == 1, "different closing dates")
    claims = _assessments(record, ix, mention, entries, links, line)
    owners = [r for r in record["relations"] if r["type"] == "seal_owner"]
    require(all(r["subject_id"] != mention and r["object_id"] != part["id"]
                and ix[r["object_id"]]["kind"] == "seal"
                and (not r["subject_id"] or ix[r["subject_id"]]["part_id"] == r["object_id"])
                for r in owners), "body and legend conflated")
    binding = digest(encode([doc["source_id"], doc["source_version"], name, pairs, claims,
                            owners, [ix[r["subject_id"]] for r in owners if r["subject_id"]]]))
    return dict(mention=mention, line=line, clause=rows[line], entries=entries, links=links,
                closure=closure, owners=[r["id"] for r in owners], binding=binding,
                reason="The body names this documentary party on the existing posting before "
                       "its closing calendar label. Retain the distinct legend, any other "
                       "written occurrences and the existing participant scope.")


def repair(record, plan, original):
    require(len(plan) == 1 and plan[0] == describe(record, original, plan[0]["mention"]),
            "changed body decision")
    step = plan[0]
    working = deepcopy(record)
    ix = local_index(working)
    edits = []
    for key in step["links"]:
        p = ix[key]
        old = p.copy()
        p["role"] = "document_party"
        del p["native_label"]
        edits.append(dict(id=key, prior=old, result=p.copy(), reason=step["reason"]))
    changes = documentary.attribute(working, original)
    require(len(changes) == 1 and changes[0]["prior"] is None
            and changes[0]["links"] == step["links"]
            and changes[0]["cue"] == [step["line"], 0, "kiszib3"],
            "changed native marker")
    change = changes[0]
    relation = working["relations"][-1]
    require(relation["subject_id"] == step["mention"] and relation["scope_refs"] == step["entries"]
            and relation["id"] == change["id"] and relation["id"] not in ix
            and working["document"]["evidence"] == record["document"]["evidence"],
            "changed attribution scope")
    labels = {edit["prior"]["native_label"] for edit in edits}
    require(len(labels) == 1, "differing native labels")
    relation["native_label"] = relation["value"]["native_term"] = labels.pop()
    edits.append(dict(id=relation["id"], prior=None, result=deepcopy(relation),
                      inherited=change["inherited"], reason=step["reason"]))
    for key in dict.fromkeys(change["inherited"]):
        old = local_index(record)[key]
        edits.append(dict(id=key, prior=deepcopy(old), result=deepcopy(ix[key]), reason=step["reason"]))
    record.update(working)
    return edits
