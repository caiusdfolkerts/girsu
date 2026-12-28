"""Repair detached citation spans for reviewed participant and place links.

The dispatcher's exact predecessor hash is mandatory. The replay verifies
each owning entry, written occurrence, original citation and local clause.
No source, referent or role is inferred by searching for a spelling.
"""
import re
from copy import deepcopy
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index
from . import documentary


def decisions():
    return decisions_for("roleanchors")


def seal_step(record, ix, lines, n):
    """Keep distinct body and legend occurrences on their existing posting."""
    require(type(n) is int and 1 <= n <= len(lines), "invalid seal line")
    clause = line_tokens(lines[n - 1])
    require(len(clause) >= 2 and clause[0] == "kiszib3", "changed seal formula")
    named = [m for m in record["mentions"] if _tokens(ix, m) == {(n, 1)}]
    require(len(named) == 1, "ambiguous body occurrence")
    m = named[0]
    owners = [r for r in record["relations"] if r["type"] == "seal_owner"]
    require(len(owners) == 1, "ambiguous legend")
    owner = ix[owners[0]["subject_id"]]
    seal = ix[owners[0]["object_id"]]
    body = ix[m["part_id"]]
    pos = _tokens(ix, owner)
    require(len(pos) == 1, "split owner")
    ln, col = next(iter(pos))
    require(m["kind"] == owner["kind"] == "person"
            and m["literal"] == owner["literal"] == m["search_form"] == owner["search_form"] == clause[1]
            and body["kind"] in {"tablet", "envelope"} and seal["kind"] == "seal"
            and owner["part_id"] == seal["id"] and ln > n and col == 0
            and line_tokens(lines[ln - 1])[0] == m["literal"]
            and not re.search(r"[?#<>!\[\]]|\.\.\.|\bx\b", m["literal"]),
            "changed or marked owner")
    if "dumu" in clause:
        j = clause.index("dumu")
        require(j + 1 < len(clause), "incomplete patronymic")
        legend = [line_tokens(lines[k - 1]) for k in range(ln + 1, len(lines) + 1)
                  if any(a["start"] <= k < a["end"] for a in seal["line_ranges"])]
        require(any(row[:2] == ["dumu", clause[j + 1]] for row in legend),
                "conflicting or missing patronymic")
    pairs = [(e, p) for e in record["entries"] for p in (e.get("participants") or [])
             if p["ref"] == m["id"]]
    require(pairs and all(p["role"] == "unclassified" and p["native_label"] == "kiszib3"
                          and {(n, 0), (n, 1)} <= _tokens(ix, p)
                          for _, p in pairs), "missing exact seal attachment")
    for e, p in pairs:
        _authority(record, ix, e, p, m)
        require(not any(t["record_id"] == p["id"] or
                        (t["record_id"] == e["id"] and t["field"] == "/participants")
                        for q in record["qualifications"] for t in q["targets"]),
                "dependent marker or role")
    require(not any(r["type"] == "unclassified" and "kiszib" in r["native_label"]
                    and (n, 0) in _tokens(ix, r) for r in record["relations"]),
            "existing marker")
    require(not any(t["record_id"] in {owner["id"], owners[0]["id"]}
                    for q in record["qualifications"] if q["support"] != "well_supported" or "alternatives" in q
                    for t in q["targets"]), "disputed owner")
    return dict(mode="seal", line=n, clause=" ".join(clause), name=m["id"],
                owner=owner["id"], owner_line=ln, witness=owners[0]["id"],
                links=[p["id"] for e, p in pairs], hosts=[e["id"] for e, p in pairs],
                reason="The explicit body kiszib3 on this posting names the documentary party. "
                       "The separate legend repeats the spelling. Retain the native marker and "
                       "distinct occurrences without inferring identity, sealing or receipt.")


def _spans(ix, obj):
    return [span for key in obj["evidence"] for span in ix[key]["spans"]]


def _tokens(ix, obj):
    return {(sp["line"], pos) for sp in _spans(ix, obj)
            for pos in range(sp["token_start"], sp["token_end"])}


def _binding(record, ix, e, p, m):
    claims = [[q, ix[q["reasoning_ref"]]] for q in record["qualifications"]
              if any(t["record_id"] in {p["id"], m["id"], e["id"]} for t in q["targets"])]
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], e, m,
                          [ix[k] for obj in (e, p, m) for k in obj["evidence"]], claims]))

def _authority(record, ix, e, p, m):
    keys = {p["id"], m["id"]}
    for q in record["qualifications"]:
        for target in q["targets"]:
            key, field = target["record_id"], target["field"]
            if key in keys or (key == e["id"] and field in ("/places", "/participants")):
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and field != "/evidence", f"{key}: contested support")
        for opt in q.get("alternatives", {}).get("options", []):
            require(not any(a["target"]["record_id"] in keys for a in opt["assignments"]),
                    f"{p['id']}: competing assignment")
    require(m in record["mentions"] and m["part_id"] == e["part_id"]
            and m["kind"] and m["search_form"], f"{p['id']}: uncertain or foreign endpoint")


def describe(record, ix, lines, host, link, mode):
    e, p = ix[host], ix[link]
    require(e in record["entries"] and p in (e.get("participants") or []) + (e.get("places") or []),
            f"{link}: detached host")
    m = ix[p["ref"]]
    _authority(record, ix, e, p, m)
    own, old = _tokens(ix, m), _tokens(ix, p)
    require(own and old and not own.intersection(old) and len({n for n, _ in own}) == 1,
            f"{link}: citation already covers endpoint")
    n = min(own)[0]
    words = line_tokens(lines[n - 1])
    require(lines[n - 1].lstrip()[0].isdigit(), f"{link}: not a numbered clause")
    start, stop = min(own)[1], max(own)[1] + 1
    require(own == {(n, i) for i in range(start, stop)}, f"{link}: split mention")
    role = p["role"]
    first, end = 0, len(words)
    if mode == "token":
        require(role == "reference_location" and m["kind"] == "place"
                and len(words) == 5 and start == 4 and old == {(n, 3)}
                and words[4].endswith("{ki}") and words[3] != words[4]
                and any(another["ref"] != m["id"] and _tokens(ix, ix[another["ref"]]) == old
                        for another in e["participants"]), f"{link}: wrong location token")
        first = start
        reason = "The place follows the personal name on the same row. The former citation selected the person."
    elif mode == "replace":
        if role == "custodian":
            action = e["action"]
            require(action["type"] == "custody" and words == ["ki", m["literal"], "i3-gal2-la"]
                    and _tokens(ix, action) == {(n, j) for j in range(3)}
                    and old == _tokens(ix, e) and n not in {k for k, _ in old},
                    f"{link}: missing custody clause")
            reason = "The goods line is the entry anchor. The separate ki … i3-gal2-la clause names its custodian."
        else:
            require(role == "recipient" and start == 0 and words[0] == m["literal"]
                    and any(a["role"] == "intermediary" and _tokens(ix, a) == old
                            for a in e["participants"])
                    and old == {(n + 1, i) for i in range(2)}
                    and line_tokens(lines[n])[0] == "giri3", f"{link}: not a following intermediary")
            reason = "The former citation selects only the following intermediary. The recipient occupies the preceding provision line."
    elif mode == "span":
        require(role == "source" and start > 0 and words[start - 1] == "ki"
                and old == {(n + 1, i) for i in range(2)}
                and line_tokens(lines[n])[0] == "dumu"
                and line_tokens(lines[n])[1].endswith("-ta"), f"{link}: no split source clause")
        first = start - 1
        reason = "The ki source and the continuation with dumu and -ta are one clause. Retain the continuation and include its head."
    elif mode == "source":
        require(role == "source" and words[start - 1] == "ki" and stop == len(words)
                and words[-1].endswith("-ta"), f"{link}: no local source phrase")
        first = start - 1
        reason = "The cited quantity precedes a distinct seal caption. Only its final ki … -ta phrase supplies this source."
    else:
        require(mode == "retain" and n not in {k for k, _ in old}, f"{link}: changed evidence")
        if role in {"intermediary", "supervisor", "source"}:
            starts = {"intermediary": {"giri3"}, "supervisor": {"ugula", "nu-banda3"},
                      "source": {"ki", "ki#"}}
            require(words[0] in starts[role] or (role == "source" and len(words) == 1
                                                 and words[0].endswith("-ta")),
                    f"{link}: no role cue")
            reason = "The cited posting omits the written role clause. Preserve the posting and include the separately written attribution."
        elif role == "recipient":
            require(words[0] == m["literal"] and any(a["role"] == "destination"
                    and _tokens(ix, a) == old for a in e["places"]), f"{link}: missing travel context")
            reason = "The destination clause alone omits the named traveler. Preserve it together with the preceding traveler designation."
        else:
            require(role in {"associated_person", "beneficiary"} and
                    old <= set().union(*(_tokens(ix, a) for a in e.get("measurements") or [])),
                    f"{link}: not an amount-only citation")
            reason = "The measured posting anchors the allocation or association. Include the separate designation of its existing party."
    span = dict(line=n, token_start=first, token_end=end)
    require(first <= start < stop <= end, f"{link}: missing name")
    anchor = next((a["id"] for a in record["document"]["evidence"] if a["spans"] == [span]),
                  f"partyline_{n}_{first}_{end}")
    return dict(host=host, link=link, person=m["id"], role=role, line=n,
                occurrence=m["literal"], clause=" ".join(words), mode=mode,
                old=p["evidence"].copy(), span=span, anchor=anchor, reason=reason,
                binding=_binding(record, ix, e, p, m))


def repair(record, plan, original):
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    if plan and plan[0]["mode"] == "seal":
        require(len(plan) == 1 and plan[0] == seal_step(record, ix, lines, plan[0]["line"]),
                "changed seal decision")
        step = plan[0]
        changed = deepcopy(record)
        ix = local_index(changed)
        edits = []
        key = "marker_" + step["links"][0]
        require(key not in ix, "marker collision")
        for link in step["links"]:
            p = ix[link]
            prior = p.copy()
            del p["native_label"]
            p["role"] = "document_party"
            edits.append(dict(id=link, prior=prior, result=p.copy(), added=None,
                              line=step["line"], reason=step["reason"]))
        changes = documentary.attribute(changed, original)
        require(len(changes) == 1 and changes[0]["id"] == key
                and changes[0]["prior"] is None and not changes[0]["inherited"]
                and changes[0]["links"] == step["links"], "changed seal context")
        marker = changed["relations"][-1]
        require(marker["scope_refs"] == step["hosts"] and marker["subject_id"] == step["name"],
                "changed seal scope")
        edits.append(dict(id=key, prior=None, result=marker.copy(), added=None,
                          line=step["line"], reason=step["reason"]))
        record.update(changed)
        return edits
    require(plan and len(plan) == len({step["link"] for step in plan}), "empty or duplicate link")
    for step in plan:
        require(step == describe(record, ix, lines, step["host"], step["link"], step["mode"]),
                f"{step['link']}: changed clause or participant")
        require(step["anchor"] not in ix or ix[step["anchor"]].get("spans") == [step["span"]],
                f"{step['link']}: conflicting anchor ID")
    edits = []
    for step in plan:
        p = ix[step["link"]]
        prior = p.copy()
        ref = step["anchor"]
        created = None
        if ref not in ix:
            created = dict(id=ref, spans=[step["span"]])
            record["document"]["evidence"].append(created)
            ix[ref] = created
        if step["mode"] in ("replace", "token"):
            p["evidence"] = [ref]
        elif step["line"] < min(n for n, _ in _tokens(ix, prior)):
            p["evidence"] = [ref, *prior["evidence"]]
        else:
            p["evidence"] = [*prior["evidence"], ref]
        edits.append(dict(id=p["id"], prior=prior, result=p.copy(), added=created,
                          line=step["line"], reason=step["reason"]))
    return edits
