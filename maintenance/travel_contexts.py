"""Index a traveller's explicitly scoped route at the provision entry."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("travel_contexts", key="entry")


def repair(record, plan, original):
    ix = local_index(record)
    b = RecordBuilder._for_edit(record, original, namespace="traveller")
    require(plan and len(plan) == len({s["entry"] for s in plan}), "empty or duplicate route")
    changes = []
    for step in plan:
        rel, entry, party, person, place = (ix[step[k]] for k in ("key", "entry", "party", "person", "place"))
        clause, n = step["clause"], step["line"]
        require(entry in record["entries"] and "places" not in entry and party in entry["participants"]
                and party["ref"] == person["id"] and party["role"] in {"recipient", "beneficiary", "intermediary"}
                and person["kind"] == "person" and place["kind"] == "place"
                and person["part_id"] == place["part_id"] == entry["part_id"]
                and rel in record["relations"] and rel["type"] == "unclassified"
                and rel["native_label"] == clause and rel["subject_id"] == person["id"]
                and rel["object_id"] == place["id"] and rel["scope_refs"] == [entry["id"]],
                "changed party or travel relation")
        keys = {step[k] for k in ("key", "entry", "party", "person", "place")}
        premises = []
        for q in record["qualifications"]:
            if any(t["record_id"] in keys for t in q["targets"]):
                require(q["support"] == "well_supported" and "alternatives" not in q, "disputed route")
                premises.append(q["reasoning_ref"])
            require(not any(a["target"]["record_id"] in keys for opt in
                            q.get("alternatives", {}).get("options", []) for a in opt["assignments"]),
                    "candidate scope")
        words = line_tokens(b.lines[n - 1])
        written, verb = clause.split()
        stem, suffix = written.rsplit("-", 1)
        pos = len(words) - 2
        span, = ix[place["evidence"][0]]["spans"]
        require(n > 0 and words[pos:] == [written, verb] and verb in {"du-ni", "gen-na"}
                and stem.endswith("{ki}") and suffix in {"sze3", "ta"} and place["search_form"] == stem
                and place["literal"] in {stem, written} and span["line"] == n
                and (span["token_start"], span["token_end"]) == (pos, pos + 1)
                and any(s["line"] == n and s["token_start"] <= pos and s["token_end"] >= pos + 2
                        for k in rel["evidence"] for s in ix[k]["spans"]), "different place or direction")
        route = b.anchor(n, pos, pos + 2)
        refs = list(dict.fromkeys([*person["evidence"], *party["evidence"], *rel["evidence"], route]))
        link = b.link(place["id"], "reference_location", refs)
        entry["places"] = [link]
        direction = "origin" if suffix == "ta" else "destination"
        text = (f"In L{n} {clause} gives the travel {direction} of {person['literal']} "
                f"in the provision entry. The place indexes this person's route only. "
                "It establishes neither movement of the goods nor completion of the journey.")
        qid = b.qualify([dict(record_id=link["id"], field=f) for f in ("/ref", "/role")],
                        "well_supported", ["meaning", "permitted_use"], text, refs,
                        premise_refs=list(dict.fromkeys(premises)))
        changes.append(dict(id=entry["id"], relation=rel["id"], link=link["id"], assessment=qid))
    return changes
