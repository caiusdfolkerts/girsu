"""Connect explicit road provisions to the traveller's own route occurrence."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("journey_panels", key="place")


def _spans(x, obj):
    return [v for k in obj["evidence"] for v in x[k]["spans"]]


def _keys(x, step):
    keys = {step["place"], step["party"], step["purpose"], step["host"], *step["entries"]}
    for k in [step["host"], *step["entries"]]:
        for group in ("participants", "purposes", "places"):
            for z in x[k].get(group) or []:
                keys.add(z["id"])
                if z.get("ref"):
                    keys.add(z["ref"])
    return keys


def binding(r, step):
    x = local_index(r)
    keys = _keys(x, step)
    claims = [q for q in r["qualifications"] if any(t["record_id"] in keys for t in q["targets"])]
    refs = {ref for k in keys for ref in x[k].get("evidence", [])}
    keys.update(q["reasoning_ref"] for q in claims)
    return digest(encode([r["document"]["source_version"], [x[k] for k in sorted(keys | refs)],
                          claims, {k: v for k, v in step.items() if k != "pin"}]))


def _check(r, x, lines, step):
    host, site, who, purpose = (x[step[k]] for k in ("host", "place", "party", "purpose"))
    n, clause = step["line"], step["clause"]
    require(0 < n <= len(lines) and binding(r, step) == step["pin"], "changed provision or decision")
    words = line_tokens(lines[n - 1])
    written, verb = clause.split()
    stem, suffix = written.rsplit("-", 1)
    span, = _spans(x, site)
    pos = len(words) - 2
    require(site in r["mentions"] and site["kind"] == "place" and site["search_form"] == stem
            and site["literal"] in {stem, written} and suffix in {"sze3", "ta"}
            and verb in {"du-ni", "gen-na"} and not set(written) & set("?!#<>[]")
            and pos >= 0 and words[pos:] == [written, verb]
            and (span["line"], span["token_start"], span["token_end"]) == (n, pos, pos + 1),
            "different directional occurrence")
    loc, = host["places"]
    actor, = host["participants"]
    name_line, = {v["line"] for v in _spans(x, who)}
    split = bool(host.get("measurements"))
    direction = "origin" if suffix == "ta" else "destination"
    require(host in r["entries"] and host["part_id"] == site["part_id"] == who["part_id"]
            and who in r["mentions"] and who["kind"] in {"person", "unnamed_role_holder"}
            and 0 <= n - name_line <= 3 and actor["ref"] == who["id"]
            and loc["ref"] == site["id"] and loc["role"] == direction
            and any(v["line"] == n and v["token_start"] <= pos < v["token_end"] for v in _spans(x, loc)),
            "changed traveller or direction")
    if split:
        require(actor["role"] == "beneficiary" and n == name_line and suffix == "sze3"
                and purpose["native_term"] == clause and "sza3-iri" in words[:pos]
                and any(z.get("subject_id") == host["id"] and z.get("native_label") == "sza3-iri"
                        and n in {v["line"] for v in _spans(x, z)} for z in r["relations"]),
                "missing town portion")
    else:
        require(actor["role"] == "associated_person" or
                (actor["role"] == "unclassified" and actor.get("native_label") == verb),
                "different movement participant")
    for e in r["entries"]:
        if e == host or not any(p["ref"] == who["id"] for p in e.get("participants") or []):
            continue
        require(all(p["role"] == "location" and p["ref"] and x[p["ref"]]["literal"] == "sza3-iri"
                    for p in e.get("places") or []), "competing place")
    require(purpose in r["document"]["purposes"] and purpose["category"] == "travel_provision"
            and purpose["entity_refs"] in ([], [who["id"]]), "different purpose or prior endpoint")
    term = purpose["native_term"]
    if term == clause:
        require(any(v["line"] == n and v["token_start"] <= pos and v["token_end"] >= pos + 2
                    for v in _spans(x, purpose)), "unanchored purpose clause")
        basis = "The journey wording supplies the purpose of the provision."
    else:
        require(term in {"kaskal", "kaskal-sze3"}, "missing road purpose")
        mark, = {v["line"] for v in _spans(x, purpose)
                 if term in line_tokens(lines[v["line"] - 1])[v["token_start"]:v["token_end"]]}
        require(0 <= name_line - mark <= 3, "distant purpose")
        basis = f"The road designation {term} at L{mark} identifies the travel portion."
    entries = [e for e in r["entries"] if any(p["ref"] == purpose["id"] for p in e.get("purposes") or [])]
    require(entries and [e["id"] for e in entries] == step["entries"], "different purpose extent")
    refs = [*who["evidence"], *actor["evidence"], *site["evidence"], *loc["evidence"], *purpose["evidence"]]
    beneficiary = feed = False
    for e in entries:
        require(e["part_id"] == site["part_id"] and "places" not in e and e.get("measurements")
                and e.get("items") and all(0 <= name_line - v["line"] <= 11
                for m in e["measurements"] for v in _spans(x, m)), "different provision")
        p, = [purpose_link for purpose_link in e["purposes"] if purpose_link["ref"] == purpose["id"]]
        require(p["role"] == "purpose", "changed purpose link")
        refs.extend(p["evidence"])
        for m in e["measurements"]:
            refs.extend(m["evidence"])
        if len(e["purposes"]) == 2:
            extra, = [purpose_link for purpose_link in e["purposes"] if purpose_link != p]
            food = x[extra["ref"]]
            require(not feed and purpose["entity_refs"] == [who["id"]] and food["category"] == "animal_feed"
                    and food["native_term"] == "ansze gu7" and len(e["items"]) == 1
                    and e["items"][0]["native_term_id"] == "atf:sze"
                    and any(line_tokens(lines[v["line"] - 1])[-3:] == ["sze", "ansze", "gu7"]
                            for v in _spans(x, food)), "different fodder provision")
            refs.extend(food["evidence"])
            feed = True
        else:
            require(e["purposes"] == [p], "different provision purpose")
            beneficiary = True
        if e.get("participants") or len(e["purposes"]) == 1:
            party, = e.get("participants") or []
            require(party["role"] == "beneficiary" and party["ref"] == who["id"], "different beneficiary")
            refs.extend(party["evidence"])
    require(beneficiary, "no personal provision")
    keys = _keys(x, step)
    premises = []
    for q in r["qualifications"]:
        if any(t["record_id"] in keys for t in q["targets"]):
            require(q["support"] == "well_supported" and "alternatives" not in q, "disputed panel")
            premises.append(q["reasoning_ref"])
        require(not any(a["target"]["record_id"] in keys for option in
                        q.get("alternatives", {}).get("options", []) for a in option["assignments"]),
                "candidate route")
    require(not any(host["id"] in {z.get("subject_id"), z.get("object_id"), *z.get("scope_refs", [])}
                    and set(step["entries"]) & {z.get("subject_id"), z.get("object_id"), *z.get("scope_refs", [])}
                    for z in r["relations"]), "existing scope relation")
    if split:
        require(len(entries) == 1 and entries[0]["evidence"] == host["evidence"]
                and [item["native_term_id"] for item in host["items"]] == ["atf:kasz", "atf:ninda", "atf:i3"]
                and [item["native_term_id"] for item in entries[0]["items"]] == ["atf:dida", "atf:ninda"],
                "different town and road provisions")
        refs.extend(host["evidence"])
        basis = ("The town allowance precedes a separate dida and bread portion for the same traveller. "
                 "The latter takes the journey clause as its purpose. The destination on the town entry "
                 "belongs to the traveller.")
    if feed:
        basis += " The same journey purpose includes the barley designated for donkeys."
    reason = (f"{basis} L{name_line} identifies {who['literal']}. At L{n}, {clause} gives the traveller’s "
              f"{direction}. The place indexes that route only. It establishes neither a transfer of the "
              "goods at this place nor completion of the journey.")
    return entries, list(dict.fromkeys(refs)), list(dict.fromkeys(premises)), pos, reason, loc if split else None


def repair(record, plan, original):
    x = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["place"] for s in plan}), "empty or duplicate route")
    hosts = [k for step in plan for k in step["entries"]]
    require(len(hosts) == len(set(hosts)), "repeated provision")
    pending = [_check(record, x, lines, s) for s in plan]
    b = RecordBuilder._for_edit(record, original, namespace="road")
    changes = []
    for step, (entries, refs, premises, pos, text, town) in zip(plan, pending, strict=True):
        route = b.anchor(step["line"], pos, pos + 2)
        if route not in refs:
            refs.append(route)
        targets, links = [], []
        for e in entries:
            link = b.link(step["place"], "reference_location", list(refs))
            e["places"] = [link]
            links.append(link["id"])
            targets.extend(dict(record_id=link["id"], field=f) for f in ("/ref", "/role"))
        if town:
            targets.append(dict(record_id=town["id"], field="/role"))
        qid = b.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                        text, refs, premise_refs=premises)
        changes.append(dict(id=step["place"], links=links, assessment=qid))
    return changes
