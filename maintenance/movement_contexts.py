"""Documentary dates of separately recorded motion clauses and scoped journey places."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index
from .validator.common import NUMBERED


def decisions():
    return decisions_for("movement_contexts", key="claim")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def _lines(obj, ix):
    return {p["line"] for k in obj["evidence"] for p in ix[k]["spans"]}


def _close(r, x, lines, step):
    host, date = x[step["claim"]], x[step["ref"]]
    part = x[host["part_id"]]
    local = [i for i, line in enumerate(lines, 1) if NUMBERED.match(line)
             and any(a["start"] <= i < a["end"] for a in part["line_ranges"])]
    closing, clause = _lines(date, x), _lines(host, x)
    require(host in r["entries"] and "dates" not in host and not host.get("measurements")
            and (host.get("action") or host.get("places"))
            and part["kind"] in {"tablet", "block"} and clause and closing
            and clause | closing <= set(local) and max(clause) < min(closing)
            and max(closing) == max(local) and date in r["document"]["dates"]
            and date["kind"] == "calendar"
            and step["lines"] == [[i, line_tokens(lines[i - 1])] for i in sorted(clause | closing)]
            and any("iti" in line_tokens(lines[n - 1]) for n in closing), "different close or statement")
    posts, keys = {}, set()
    for e in r["entries"]:
        if e["part_id"] != part["id"]:
            continue
        links = [p for p in e.get("dates") or [] if p["role"] == "document_date"]
        require(all(p["ref"] == date["id"] for p in links), "competing documentary dates")
        if e.get("measurements"):
            require(len(links) == 1, "not a uniformly dated provision panel")
            keys.add(links[0]["id"])
            posts[e["id"]] = e
    for q in r["qualifications"]:
        for t in q["targets"]:
            k, field = t["record_id"], t["field"].split("/")[1]
            require(not (k == host["id"] and field == "dates"), "claimed temporal slot")
            if q["support"] != "well_supported" or "alternatives" in q:
                require(not (k in keys or (k == date["id"] and field == "kind")
                             or (k in posts and field == "dates")), "disputed date scope")
    basis = x[step["basis"]]
    entries = step["entries"]
    require(entries and set(entries) <= posts.keys() and len(set(entries)) == len(entries),
            "missing dated provision")
    if basis in r["entries"]:
        require(entries == [basis["id"]] and basis["evidence"] == host["evidence"]
                and len(clause) == 1 and _lines(host["action"], x) == clause,
                "different posting line")
    elif basis in r["relations"]:
        require(basis.get("subject_id") == host["id"] and basis.get("scope_refs") == entries
                and clause & _lines(basis, x), "changed statement scope")
    elif basis in r["mentions"]:
        require(basis["kind"] == "person" and basis["part_id"] == part["id"]
                and any(p["ref"] == basis["id"] and p["role"] == "associated_person"
                        for p in host["participants"])
                and all(any(p["ref"] == basis["id"] and p["role"] == "beneficiary"
                            for p in posts[i].get("participants", [])) for i in entries),
                "different party occurrence")
    elif basis in r["document"]["dates"]:
        require(basis["kind"] == "relative" and basis["base_ref"] == host["id"]
                and clause == _lines(basis, x)
                and all(any(p["role"] == "reference_date" and p["ref"] == basis["id"]
                            for p in posts[i]["dates"]) for i in entries), "different relative reference")
    else:
        require(basis in r["document"]["purposes"] and clause == _lines(basis, x)
                and all(any(p["ref"] == basis["id"] and p["role"] == "purpose"
                            for p in posts[i].get("purposes", [])) for i in entries),
                "different purpose clause")
        require(all(any(z["line"] == a["line"] and z["token_start"] <= a["token_start"]
                        and z["token_end"] >= a["token_end"]
                        for ref in basis["evidence"] for z in x[ref]["spans"])
                    for mark in host["evidence"] for a in x[mark]["spans"]), "different caption")
    refs = [*host["evidence"], *basis["evidence"]]
    for k in entries:
        refs.extend(posts[k]["evidence"])
    refs.extend(date["evidence"])
    return [host], "dates", "document_date", date["evidence"], list(dict.fromkeys(refs)), []


def _journey(r, x, lines, step):
    route, place, party = (x[step[k]] for k in ("claim", "ref", "basis"))
    n = step["line"]
    words = line_tokens(lines[n - 1])
    written = step["written"]
    stem, suffix = written.rsplit("-", 1)
    right = (words[-2:] == [written, "gen-na"] or words[-2:] == [written, "du-ni"])
    require(route in r["relations"] and route["type"] == "unclassified"
            and route["subject_id"] == party["id"] and route["object_id"] == place["id"]
            and route["scope_refs"] == step["entries"] and step["entries"]
            and place in r["mentions"] and place["kind"] == "place"
            and place["literal"] in {written, stem} and place["search_form"] == stem
            and stem.endswith("{ki}") and suffix in {"ta", "sze3"}
            and not set(written) & set("?!#<>[]") and words == step["words"]
            and _lines(place, x) == {n} and n in _lines(route, x)
            and any(a["line"] == n and a["token_start"] <= words.index(written)
                    and a["token_end"] == len(words)
                    for key in route["evidence"] for a in x[key]["spans"]), "changed travel endpoint")
    if not right:
        peer = x[step["peer"]]
        require(words == ["elam", "uri5{ki}-ta"] and written == words[-1]
                and line_tokens(lines[n]) == ["mar-ha-szi{ki}-sze3", "gen-na"]
                and peer in r["relations"] and peer["subject_id"] == party["id"]
                and peer["scope_refs"] == step["entries"] and _lines(peer, x) == {n + 1}
                and peer["native_label"] == "mar-ha-szi{ki}-sze3 gen-na", "unpaired origin")
    else:
        require(route["native_label"] in {" ".join(words[-2:]), words[-1]}, "changed journey")
    a, b = x[party["part_id"]], x[place["part_id"]]
    flip = (a["kind"] == b["kind"] == "block" and a["parent_id"] == b["parent_id"]
            and x[a["parent_id"]]["kind"] == "tablet" and n > 2
            and lines[n - 2].strip() == "@reverse" and _lines(party, x) == {n - 2}
            and _lines(route, x) == {n - 2, n} and words == ["an-sza-an{ki}-ta", "gen-na"])
    require((a == b or flip)
            and ((party in r["mentions"] and party["kind"] in {"person", "collective"})
                 or (party in r["entries"] and party["kind"] == "group" and party.get("group_members")))
            and 0 <= n - max(_lines(party, x)) <= 4, "different local traveller")
    hosts = [x[k] for k in step["entries"]]
    refs = [*place["evidence"], *party["evidence"], *route["evidence"]]
    if not right:
        refs.extend(peer["evidence"])
    keys = {party["id"], place["id"], route["id"], *step["entries"]}
    for e in hosts:
        links = [p for p in e.get("participants") or [] if p["ref"] == party["id"]]
        require(e in r["entries"] and e.get("measurements") and e["part_id"] == party["part_id"]
                and len(links) == 1 and links[0]["role"] in {"beneficiary", "recipient"}
                and not any(p["ref"] == place["id"] for p in e.get("places") or []),
                "unmatched or already located provision")
        keys.add(links[0]["id"])
        refs.extend(links[0]["evidence"])
    premises = []
    for q in r["qualifications"]:
        addressed = {t["record_id"] for t in q["targets"]}
        if addressed & keys:
            require(q["support"] == "well_supported" and "alternatives" not in q, "contested route")
            if addressed & {route["id"], place["id"]}:
                premises.append(q["reasoning_ref"])
    require(premises and premises == step["premises"], "changed prior journey rationale")
    refs = list(dict.fromkeys(refs))
    return hosts, "places", "reference_location", refs, refs, premises


def repair(record, plan, original):
    x = local_index(record)
    _, lines = _witness(record["document"], original)
    pending, additions = [], set()
    require(plan and len(plan) == len({s["claim"] for s in plan}), "duplicate context")
    for step in plan:
        require(step["pin"] == binding(record, step) and step["reason"].strip()
                and step["mode"] in {"close", "journey"}, "changed decision or predecessor")
        if "peer" in step:
            require(any(s["mode"] == "journey" and s["claim"] == step["peer"] for s in plan),
                    "missing journey endpoint")
        fn = _close if step["mode"] == "close" else _journey
        pending.append(fn(record, x, lines, step))
        for host in pending[-1][0]:
            key = host["id"], step["ref"]
            require(key not in additions, "duplicate link")
            additions.add(key)
    editor = RecordBuilder._for_edit(record, original, namespace="motion")
    edits = []
    for step, (hosts, field, role, marks, refs, premises) in zip(plan, pending, strict=True):
        targets, links = [], []
        for e in hosts:
            link = editor.link(step["ref"], role, list(marks))
            e.setdefault(field, []).append(link)
            links.append(link["id"])
            targets.extend(dict(record_id=link["id"], field=f) for f in ("/ref", "/role"))
        qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                             step["reason"], refs, premise_refs=premises)
        edits.append(dict(id=step["claim"], assessment=qid, links=links))
    return edits
