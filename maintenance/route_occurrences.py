"""Keep a governor's jurisdiction and a separately written travel endpoint distinct."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("route_occurrences", key="link")


def repair(record, plan, original):
    literals, lines = _witness(record["document"], original)
    index = local_index(record)
    step, = plan
    entry, link, office, title, bearer, place = (
        index[step[k]] for k in ("entry", "link", "office", "title", "bearer", "place"))
    name, stem = step["name"], step["stem"]
    first, second = step["lines"]
    role = step["role"]
    suffix = {"destination": "-sze3", "origin": "-ta"}[role]
    clause = stem + suffix + " du-ni"
    office_words = [name, "ensi2", stem]
    require(first > 0 and second == first + 1 and second <= len(lines)
            and line_tokens(lines[first - 1]) == office_words
            and line_tokens(lines[second - 1]) == clause.split()
            and stem == "sa-bu-um{ki}", "changed adjacent clauses")
    require(entry in record["entries"] and entry.get("places") == [link]
            and link["role"] == role and link["ref"] == place["id"]
            and link["evidence"] == [step["route"]] and literals[step["route"]] == clause
            and index[step["route"]]["spans"] == [dict(line=second, token_start=0, token_end=2)]
            and any(p["ref"] == bearer["id"] for p in entry["participants"]),
            "changed movement attachment")
    require(bearer["kind"] == "person" and bearer["literal"] == name
            and title["type"] == "title" and title["subject_id"] == bearer["id"]
            and title["value"]["native_term"] == "ensi2"
            and office["type"] == "unclassified" and office["subject_id"] == bearer["id"]
            and office["object_id"] == place["id"] and office.get("scope_refs", [entry["id"]]) == [entry["id"]]
            and office["evidence"] == [step["caption"]]
            and literals[step["caption"]] == " ".join(office_words)
            and place["literal"] == place["search_form"] == stem and place["kind"] == "place"
            and place["part_id"] == bearer["part_id"] == entry["part_id"]
            and place["evidence"] == [step["occurrence"]]
            and index[step["occurrence"]]["spans"] == [dict(line=first, token_start=2, token_end=3)],
            "changed governor or jurisdiction")
    protected = {link["id"], office["id"], title["id"], bearer["id"], place["id"]}
    require(all(t["record_id"] not in protected
                and (t["record_id"], t["field"]) != (entry["id"], "/places")
                for q in record["qualifications"] for t in q["targets"])
            and all(a["target"]["record_id"] not in protected
                    and not (isinstance(a["value"], str) and a["value"] in protected)
                    for q in record["qualifications"] for op in q.get("alternatives", {}).get("options", [])
                    for a in op["assignments"]), "qualified attachment")
    require(not any(place["id"] in rel.get("members", []) for rel in record["relations"])
            and not any(sp["line"] == second and sp["token_start"] == 0
                        for m in record["mentions"] for ref in m["evidence"] for sp in index[ref]["spans"]),
            "already represented movement")
    editor = RecordBuilder._for_edit(record, original, namespace="route")
    ev = editor.anchor(second, 0, 1, 0, len(stem))
    mid = editor.mention("place", [ev], entry["part_id"], stem)
    refs = [step["caption"], step["occurrence"], step["route"], ev]
    same = editor.add("relations", dict(type="local_coreference", members=[place["id"], mid],
                                         evidence=refs), "rel")
    link["ref"] = mid
    targets = [dict(record_id=k, field=f) for k, f in
               [(mid, "/kind"), (mid, "/search_form"), (same, "/members"), (link["id"], "/ref")]]
    text = (f"L{first} gives {name} as ensi2 of {stem}. L{second} repeats the locality in "
            f"{clause}. The second occurrence with {suffix} supplies the travel {role} "
            f"for this governor. The two references identify the same locality here. "
            "The route concerns the traveller and leaves the movement of the goods open.")
    qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence"], text, refs)
    return [dict(id=link["id"], field="ref", prior=place["id"], result=mid, same=same, qid=qid)]
