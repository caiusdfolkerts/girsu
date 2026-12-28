"""Distinguish a royal jurisdiction, a house under construction and a palace action."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("royal_contexts", key="key")


def _target(key, field):
    return dict(record_id=key, field="/" + field)


def _title(b, ix, step, held):
    r = b.record
    key, n, place = step["key"], step["line"], step["place"]
    title, bearer = ix[key], ix[step["bearer"]]
    words = line_tokens(b.lines[n - 1])
    require(n > 0 and words in (["lugal", "uri5{ki}-ma"], ["lugal", "uri5{ki}-ma-ke4"])
            and title in r["relations"] and title["type"] == "title"
            and title["subject_id"] == bearer["id"] and bearer in r["mentions"]
            and title["value"]["code"] == "unclassified"
            and (title["value"]["native_term"] == "lugal"
                 or " ".join(words) in title["value"]["native_term"].splitlines())
            and not held.intersection({key, place, bearer["id"]}), "changed royal title")

    def hits(obj, pos):
        return any(s["line"] == n and s["token_start"] <= pos < s["token_end"]
                   for k in obj["evidence"] for s in ix[k]["spans"])

    require(hits(title, 0) and [m["id"] for m in r["mentions"] if hits(m, 1)] ==
            ([place] if place else []), "changed title boundary")
    clause = b.anchor(n, 0, 2)
    refs = [clause]
    targets = []
    text = (f"In L{n} lugal governs {words[1]}. The place key stops at uri5{{ki}} "
            "before the ending of the royal title. The title alone gives no transaction site.")
    edge = None
    if not place:
        require(bearer["kind"] == "person" and bearer["search_form"]
                and min(s["line"] for k in bearer["evidence"] for s in ix[k]["spans"]) < n,
                "missing royal bearer")
        ev = b.anchor(n, 1, 2)
        place = b.mention("place", [ev], bearer["part_id"], "uri5{ki}")
        refs += [ev, *bearer["evidence"], *title["evidence"]]
        edge = b.add("relations", dict(type="affiliation", subject_id=bearer["id"], object_id=place,
                     scope_refs=[*title.get("scope_refs", []), key], evidence=[clause]), "rel")
        targets.extend([_target(place, "kind"), _target(edge, "object_id"), _target(edge, "scope_refs")])
        text += " The geographic complement belongs only to the attested kingship in this text."
    else:
        m = ix[place]
        require(m["kind"] == "place" and m["search_form"] == "uri5{ki}-ma"
                and m["literal"] == words[1] and m["part_id"] == bearer["part_id"], "changed key")
        refs.extend(m["evidence"])
        m["search_form"] = "uri5{ki}"
    targets.append(_target(place, "search_form"))
    refs = list(dict.fromkeys(refs))
    prior = [q for q in r["qualifications"] if targets[-1] in q["targets"]]
    if prior:
        claim, = prior
        note = ix[claim["reasoning_ref"]]
        require(claim["targets"] == targets and not note["premise_refs"]
                and note["evidence_refs"] == ix[place]["evidence"]
                and sum(z["reasoning_ref"] == note["id"] for z in r["qualifications"]) == 1,
                "shared place assessment")
        note.update(text=text, evidence_refs=refs)
        qid = claim["id"]
    else:
        premises = [q["reasoning_ref"] for q in r["qualifications"]
                    if any(t["record_id"] in (key, bearer["id"]) for t in q["targets"])]
        qid = b.qualify(targets, "well_supported", ["meaning", "evidence_dependence"],
                        text, refs, premise_refs=list(dict.fromkeys(premises)))
    return dict(id=key, place=place, affiliation=edge, assessment=qid)


def _building(b, ix, step, held):
    r = b.record
    e, bene = ix[step["key"]], ix[step["beneficiary"]]
    act, n, term = e["action"], step["line"], step["term"]
    house, purpose = step["house"], step["purpose"]
    ev = ix[house]["evidence"][0] if house else e["items"][0]["designation"][0]
    verb = act["evidence"][-1]
    end = ix[verb]["spans"][0]["line"]
    require(e in r["entries"] and act["type"] == "other" and act["state"] == "source_asserts_completed"
            and act["native_label"] in {"mu-na-du3", "e2-a-ni mu-na-du3"}
            and b.literal([verb]) == "mu-na-du3" and term.startswith("e2") and b.literal([ev]) == term
            and 0 < n < end <= n + 4 and ix[ev]["spans"][0]["line"] == n
            and line_tokens(b.lines[n - 1]) == term.split()
            and line_tokens(b.lines[end - 1]) == ["mu-na-du3"]
            and bene in r["mentions"] and bene["part_id"] == e["part_id"]
            and not held.intersection({e["id"], act["id"], house, purpose, bene["id"],
                                       step["link"], step["restore"]}), "changed building clause")
    require(any(p["role"] == "beneficiary" and p["ref"] == bene["id"] for p in e["participants"])
            or (r["document"]["source_id"] == "P235689" and ix["rel9"]["object_id"] == bene["id"]
                and ix["rel9"]["scope_refs"] == [e["id"]] and verb in ix["rel9"]["evidence"]),
            "changed dedication")
    claims = [ix[key] for key in step["claims"]]
    require(claims and all(q in r["qualifications"] and q["support"] == "well_supported"
                           and "alternatives" not in q for q in claims), "unsupported premise")
    refs = [ev, verb]
    targets = []
    if not house:
        require(term == "e2-a-ni" and e["items"][0]["designation"] == [ev]
                and not any(ev in m["evidence"] for m in r["mentions"]), "existing house")
        house = b.mention("institution", [ev], e["part_id"], term)
        targets += [_target(house, "kind"), _target(house, "search_form")]
    else:
        require(ix[house]["kind"] == "institution" and ix[house]["literal"] == term
                and ix[house]["part_id"] == e["part_id"], "wrong institution")
    changed = []
    for key in ["link", "restore"]:
        owner = e if key == "link" else next((z for z in r["entries"] if
                    (z.get("action") or {}).get("native_label") == "ki-be2 mu-na-gi4"), None)
        links = [p for p in owner["participants"] if p["ref"] == house] if owner else []
        require([p["id"] for p in links] == ([step[key]] if step[key] else []), "wrong house link")
        for p in links:
            require(p["role"] in {"document_party", "associated_person"} and p["evidence"] == [ev]
                    and "native_label" not in p, "changed institutional role")
            if key == "restore":
                refs.extend(owner["action"]["evidence"])
            changed.append([p["id"], p["role"]])
            p.update(role="unclassified", native_label=term)
            targets.append(_target(p["id"], "role"))
    if purpose:
        p = ix[purpose]
        link, = e["purposes"]
        require(p in r["document"]["purposes"] and p["category"] == "construction"
                and p["native_term"] == "mu-na-du3" and p["evidence"] == [verb]
                and p["entity_refs"] in ([], [bene["id"], house]) and link["ref"] == purpose
                and link["role"] == "purpose" and link["id"] not in held, "changed existing purpose")
        if not p["entity_refs"]:
            p.update(entity_refs=[house, bene["id"]], evidence=[ev, verb])
            link["evidence"] = [ev, verb]
    else:
        require("purposes" not in e, "competing construction link")
        purpose = b.add("purposes", dict(category="construction", entity_refs=[house, bene["id"]],
                        native_term=b.literal([ev, verb]), evidence=[ev, verb]))
        link = b.link(purpose, "purpose", [ev, verb])
        e["purposes"] = [link]
        targets.extend([_target(purpose, "category"), _target(link["id"], "ref")])
    targets.append(_target(purpose, "entity_refs"))
    text = (f"L{n} gives {term} as the house built in the mu-na-du3 clause at L{end}. "
            f"The references identify this house and the dedicatee {bene['literal']} in the supplied "
            "inscription. The building is the object of the work. No documentary party, shipment, "
            "building count or independent confirmation of completion follows.")
    if step["restore"]:
        text += " The same house is also the object of ki-be2 mu-na-gi4, a separate assertion."
    if term == "e2-a-ni":
        text += " The possessive description supplies no proper name."
    if any("reconstruction" in line for line in b.lines[:5]):
        text += " The reading depends on the edition's reconstruction."
    if r["document"]["source_id"] == "P235689":
        text += " The edition reports only numbered lines 4–7 visible in the photograph."
    qid = b.qualify(targets, "well_supported", ["meaning", "evidence_dependence"],
                    text, list(dict.fromkeys([*bene["evidence"], *refs])),
                    premise_refs=[q["reasoning_ref"] for q in claims])
    return dict(id=e["id"], house=house, purpose=purpose, recoded=changed, assessment=qid)


def _palace(b, ix, step, held):
    entry, palace, link = ix[step["key"]], ix[step["palace"]], ix[step["link"]]
    clause, tablet = link["evidence"], ix[step["writer"]]["evidence"]
    require(b.record["document"]["source_id"] == "P206950"
            and entry["participants"] == [link] and link["ref"] == palace["id"]
            and palace["literal"] == "e2-gal" and palace["kind"] == "institution"
            and link["role"] == "document_party" and "native_label" not in link
            and b.literal(clause) == "e2-gal-e ba-de6-a-sze3"
            and entry["action"]["native_label"] == "ba-de6-a-sze3"
            and ix["rel3"]["subject_id"] == entry["id"] and ix["rel3"]["scope_refs"] == ["e2"]
            and b.literal(tablet) == "im lu2-asz inim gi-ne-dam"
            and ix[step["writer"]] in ix["e4"]["participants"]
            and ix[step["writer"]]["role"] == "document_party"
            and not held.intersection({entry["id"], palace["id"], link["id"], step["writer"]})
            and all(ix[k]["support"] == "well_supported" for k in ("q2", "q3")),
            "changed removal or documentary clause")
    link.update(role="unclassified", native_label=b.literal(clause))
    qid = b.qualify([_target(link["id"], "role")], "well_supported",
                    ["meaning", "evidence_dependence"],
                    "At L11 e2-gal-e names the palace carrying out the removal in the orchard "
                    "clause. The written confirmation at L15 names Lu-ash separately. The palace "
                    "role gives no direction of delivery for the replacement field.",
                    [*clause, *tablet], premise_refs=[ix[k]["reasoning_ref"] for k in ("q2", "q3")])
    return dict(id=entry["id"], palace=palace["id"], link=link["id"], assessment=qid)


def repair(record, plan, original):
    ix = local_index(record)
    held = {t["record_id"] for q in record["qualifications"]
            if q["support"] != "well_supported" or "alternatives" in q for t in q["targets"]}
    for q in record["qualifications"]:
        for option in q.get("alternatives", {}).get("options", []):
            held.update(a["target"]["record_id"] for a in option["assignments"])
    require(plan and len(plan) == len({s["key"] for s in plan}), "empty or duplicate claim")
    b = RecordBuilder._for_edit(record, original, namespace="building")
    edits = []
    for step in plan:
        apply = _title if "place" in step else _palace if "palace" in step else _building
        edits.append(apply(b, ix, step, held))
    return edits
