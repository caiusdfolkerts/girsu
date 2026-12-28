"""One local travel reference per provision in an explicitly scoped bundle."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("provision_routes", key="place")


def binding(r, step):
    ix = local_index(r)
    keys = {step["place"], *step["routes"], *step["entries"]}
    actors = {ix[k]["subject_id"] for k in step["routes"]}
    keys.update(actors)
    keys.update(p["id"] for entry in step["entries"] for p in ix[entry].get("participants", [])
                if p["ref"] in actors)
    claims = [q for q in r["qualifications"] if any(t["record_id"] in keys for t in q["targets"])]
    refs = {ref for k in keys for ref in ix[k].get("evidence", [])}
    keys.update(q["reasoning_ref"] for q in claims)
    return digest(encode([r["document"]["source_version"], [ix[k] for k in sorted(keys | refs)],
                          claims, {k: v for k, v in step.items() if k != "pin"}]))


def _check(r, ix, lines, step):
    place = ix[step["place"]]
    n = step["line"]
    words = line_tokens(lines[n - 1])
    written, verb = step["clause"].split()
    stem, suffix = written.rsplit("-", 1)
    anchor, = place["evidence"]
    span, = ix[anchor]["spans"]
    pos = span["token_start"]
    paired = words == ["szuszin{ki}-ta", "uri5{ki}-sze3", "gen-na"]
    require(n > 0 and place in r["mentions"] and place["kind"] == "place"
            and place["literal"] == written and stem == place["search_form"] and stem.endswith("{ki}")
            and not set("#!?<>[]") & set(written) and suffix in {"ta", "sze3"}
            and verb in {"du-ni", "du-ne-ne", "gen-na", "gen-na-me"}
            and (paired or words == [written, verb]) and words[pos] == written and words[-1] == verb
            and span == dict(line=n, token_start=pos, token_end=pos + 1)
            and binding(r, step) == step["pin"], "changed travel clause")
    entries = [ix[k] for k in step["entries"]]
    keys = {place["id"], *step["entries"], *step["routes"]}
    require(1 < len(entries) == len(set(step["entries"])) and all(e in r["entries"]
            and e["part_id"] == place["part_id"] and "places" not in e
            and e["kind"] == "detail" and e.get("measurements") for e in entries),
            "changed provision group")
    actors, refs = [], [anchor]
    for key in step["routes"]:
        rel = ix[key]
        require(rel in r["relations"] and rel["type"] == "unclassified"
                and rel["native_label"] == step["clause"] and rel["scope_refs"] == step["entries"]
                and rel["object_id"] == place["id"] and rel["subject_id"]
                and any(z["line"] == n and z["token_start"] <= pos and z["token_end"] == len(words)
                        for k in rel["evidence"] for z in ix[k]["spans"]), "changed route scope")
        party = ix[rel["subject_id"]]
        require(party in r["mentions"] and party["kind"] in {"person", "collective", "unnamed_role_holder"}
                and party["part_id"] == place["part_id"] and party["id"] not in actors
                and all(0 < n - z["line"] <= (6 if verb == "gen-na-me" else 2)
                        for k in party["evidence"] for z in ix[k]["spans"]), "changed beneficiary")
        actors.append(party["id"])
        keys.add(party["id"])
        refs.extend([*party["evidence"], *rel["evidence"]])
        for e in entries:
            p, = [p for p in e["participants"] if p["ref"] == party["id"]]
            require(p["role"] == "beneficiary", "changed party role")
            keys.add(p["id"])
            refs.extend(p["evidence"])
    require(len(actors) == (4 if verb == "gen-na-me" else 1), "different travel party")
    if paired:
        require(all(any(z.get("subject_id") == a and z.get("object_id") != place["id"]
                        and z.get("scope_refs") == step["entries"]
                        and z.get("native_label") == words[1 - pos] + " gen-na"
                        for z in r["relations"]) for a in actors), "missing paired route")
    premises = []
    for q in r["qualifications"]:
        if any(t["record_id"] in keys for t in q["targets"]):
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    "qualified route or posting")
            if any(t["record_id"] in {place["id"], *step["routes"]} for t in q["targets"]):
                premises.append(q["reasoning_ref"])
        require(not any(a["target"]["record_id"] in keys for opt in
                        q.get("alternatives", {}).get("options", []) for a in opt["assignments"]),
                "route under alternative")
    require(premises and any(z["line"] == n for note in premises for k in ix[note]["evidence_refs"]
                             for z in ix[k]["spans"]), "no assessment of route or locality")
    return entries, list(dict.fromkeys(refs)), list(dict.fromkeys(premises))


def repair(record, plan, original):
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["place"] for s in plan}), "duplicate route")
    pending = [_check(record, ix, lines, s) for s in plan]
    b = RecordBuilder._for_edit(record, original, namespace="itinerary")
    edits = []
    for step, (entries, refs, premises) in zip(plan, pending, strict=True):
        targets, links = [], []
        for e in entries:
            link = b.link(step["place"], "reference_location", refs)
            e.setdefault("places", []).append(link)
            links.append(link["id"])
            targets.extend(dict(record_id=link["id"], field=f) for f in ("/ref", "/role"))
        qid = b.qualify(targets, "well_supported", ["meaning", "permitted_use"], step["text"],
                        refs, premise_refs=premises)
        edits.append(dict(id=step["place"], links=links, assessment=qid))
    return edits
