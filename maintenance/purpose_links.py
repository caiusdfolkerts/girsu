"""Recover attested purpose references and separate captions from postings.

The ledger pins the version, designation, occurrence and every application.
A reference indexes an existing mention. It assigns no endpoint role.
"""

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("purpose_links", key="purpose")


def _positions(index, obj, literal=None):
    """Allow a mention stem selected within a case-marked token."""
    return {(sp["line"], pos) for ref in obj["evidence"] for sp in index[ref]["spans"]
            if ("character_start" not in sp or
                literal and sp["character_start"] == 0 and sp["character_end"] == len(literal))
            for pos in range(sp["token_start"], sp["token_end"])}


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    index = local_index(record)
    purposes = {p["id"]: p for p in record["document"]["purposes"]}
    mentions = {m["id"]: m for m in record["mentions"]}
    subordinate = {z.get("object_id") for z in record["relations"]
                   if z["type"] in {"child_of", "spouse_of", "sibling_of", "affiliation"}}
    targets = {(t["record_id"], t["field"]) for q in record["qualifications"] for t in q["targets"]}
    held = set()
    for q in record["qualifications"]:
        if q["support"] != "well_supported" or "alternatives" in q:
            held.update(t["record_id"] for t in q["targets"])
            for opt in q.get("alternatives", {}).get("options", []):
                held.update(a["target"]["record_id"] for a in opt["assignments"])
    edits = []
    require(len({s["purpose"] for s in plan}) == len(plan) > 0, "missing or repeated purpose")
    for step in plan:
        key = step["purpose"]
        p = purposes[key]
        entries = [(e, link) for e in record["entries"] for link in e.get("purposes", [])
                   if link["ref"] == key]
        bindings = [[e["id"], link["id"]] for e, link in entries]
        require(p["category"] == step["category"] and p["category"]
                and p["native_term"] == step["term"] and p["entity_refs"] == step["refs"]
                and p["evidence"] == step["evidence"] and bindings == step["links"] and entries
                and all(link["role"] == "purpose" for _, link in entries)
                and held.isdisjoint([key, *step["refs"], *(v for pair in bindings for v in pair)]),
                f"{key}: changed or disputed purpose")
        new = step.get("select", p["native_term"])
        line, start = step["at"]
        end = start + len(new.split())
        coords = {(line, i) for i in range(start, end)}
        require(1 <= line <= len(lines) and start >= 0 and coords
                and new.split() == line_tokens(lines[line - 1])[start:end]
                and coords <= _positions(index, p), f"{key}: detached caption")
        if "select" in step:
            old = " " + " ".join(p["native_term"].split()) + " "
            require(new != p["native_term"] and f" {new} " in old and step["reason"].strip()
                    and (key, "/native_term") not in targets, f"{key}: unsupported selection")
            edits.append(dict(id=key, field="native_term", prior=p["native_term"],
                              result=new, reason=step["reason"], line=line))
        refs = list(p["entity_refs"])
        occupied = set()
        for ref in refs:
            if ref in mentions:
                occupied.update(_positions(index, mentions[ref], mentions[ref]["literal"]))
        for mid, kind, literal, offset, role in step["add"]:
            require(mid in mentions and mid not in subordinate, f"{key}: indirect mention")
            m = mentions[mid]
            physical = line_tokens(lines[line - 1])[offset:offset + len(literal.split())]
            positions = {(line, j) for j in range(offset, offset + len(literal.split()))}
            require(mid not in refs and mid not in held and m["kind"] == kind and kind
                    and m["literal"] == literal and literal and positions <= coords
                    and positions.isdisjoint(occupied) and positions <= _positions(index, m, literal)
                    and " ".join(physical) in {literal, literal + "-ta", literal + "-sze3"}
                    and (key, "/entity_refs") not in targets, f"{key}: changed purpose mention")
            if role == "ritual_caption":
                require(kind in {"deity", "place", "institution"}
                        and p["category"] == "ritual_or_festival" and step["reason"].strip(),
                        f"{key}: wrong ritual context")
            else:
                require(role in {"beneficiary", "recipient", "associated_person", "location",
                                 "reference_location", "origin", "destination"},
                        f"{key}: unsupported purpose role")
                slot = "places" if kind == "place" else "participants"
                for entry, _ in entries:
                    matches = [z for z in entry.get(slot, []) if z["ref"] == mid]
                    require(len(matches) == 1 and matches[0]["role"] == role and role
                            and matches[0]["id"] not in held, f"{key}: different local application")
            occupied.update(positions)
            refs.append(mid)
        if step["add"]:
            edits.append(dict(id=key, field="entity_refs", prior=p["entity_refs"],
                              result=refs, line=line, reason=step["reason"]))
        require(step["reason"].strip() and ("select" in step or step["add"]), "empty decision")
    for edit in edits:
        purposes[edit["id"]][edit["field"]] = edit["result"]
    return edits
