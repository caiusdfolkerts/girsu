"""Preserve directed representation and a distinct kiszib3 documentary capacity."""
from copy import deepcopy

from . import documentary
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, walk


def decisions():
    return decisions_for("agency_links", key="source")


def _pin(record, step):
    ix = local_index(record)
    # Independent reading assessments on other search keys may coexist.
    participants = {p["ref"] for e in record["entries"] for p in (e.get("participants") or [])}
    claims = [[q, ix[q["reasoning_ref"]]] for q in record["qualifications"]
              if any(t["field"] != "/search_form" or t["record_id"] in participants
                     for t in q["targets"])]
    return digest(encode([record["document"]["source_version"], record["entries"],
                          record["mentions"], record["relations"], claims,
                          {k: v for k, v in step.items() if k != "pin"}]))


def _target(key, field):
    return dict(record_id=key, field="/" + field)


def _application(b, ix, text, e, a, p, claim):
    q = ix[claim]
    reason = ix[q["reasoning_ref"]]
    cue, = p["evidence"]
    verb, = a["evidence"]
    require(e["action"]["type"] == "other" and e["action"]["state"] == "source_asserts_completed"
            and e["action"]["evidence"] == [verb] and len(e["participants"]) == 2
            and a["role"] == "document_party" and p["role"] == "beneficiary"
            and text[cue] == "mu " + ix[p["ref"]]["search_form"] + "-sze3"
            and text[verb] == "kiszib3 " + ix[a["ref"]]["literal"] + " ib2-ra"
            and ix[verb]["spans"][0]["line"] == ix[cue]["spans"][0]["line"] + 1
            and q["support"] == "well_supported" and "alternatives" not in q
            and "on behalf of" in reason["text"] and {cue, verb} <= set(reason["evidence_refs"])
            and not any(z["type"] == "on_behalf_of" for z in b.record["relations"]),
            "changed application or behalf clause")
    key = b.add("relations", dict(type="on_behalf_of", subject_id=None, object_id=p["ref"],
                scope_refs=[e["id"]], evidence=[cue, verb]), "rel")
    q["targets"].extend([_target(key, "type"), _target(key, "object_id")])
    b.qualify([_target(key, "subject_id")], "unresolved", ["meaning", "permitted_use"],
              "The mu clause names the party on whose account the seal was applied. "
              "The name following kiszib3 gives the documentary attribution. The clause leaves "
              "the person making the impression unspecified.", [cue, verb],
              null_reason="not_written")
    return key


def _agency(b, ix, text, row):
    eid, actor, principal, relation = row
    e, a, p = ix[eid], ix[actor], ix[principal]
    r = b.record
    party = p["ref"]
    require(e in r["entries"] and a in e["participants"] and p in e["participants"]
            and a["ref"] and party and a["ref"] != party
            and [z for z in e["participants"] if z["ref"] == party] == [p]
            and text[p["evidence"][0]].startswith("mu ")
            and (len(p["evidence"]) == 1
                 or len(p["evidence"]) == 2 and text[p["evidence"][1]].startswith("dumu ")),
            "changed account party")
    if isinstance(relation, dict):
        relation = _application(b, ix, text, e, a, p, relation["application"])
        actor = None
    elif relation:
        rel = ix[relation]
        require(rel in r["relations"] and rel["type"] == "on_behalf_of"
                and rel["subject_id"] == a["ref"] and rel["object_id"] == party
                and eid in rel["scope_refs"] and set(p["evidence"]) <= set(rel["evidence"])
                and set(a["evidence"]) & set(rel["evidence"])
                and p["role"] in {"unclassified", "document_party", "associated_person"},
                "independent party or different scope")
    else:
        q = ix["q1"]
        note = ix[q["reasoning_ref"]]
        refs = a["evidence"] + p["evidence"]
        refs.sort(key=lambda k: ix[k]["spans"][0]["line"])
        require(e["action"]["type"] == "receipt" and e["action"]["state"] == "source_asserts_completed"
                and a["role"] == "recipient" and text[a["evidence"][-1]] == "szu ba-ti"
                and p["role"] == "beneficiary" and text[p["evidence"][0]].endswith("-sze3")
                and sum(z["role"] == "recipient" for z in e["participants"]) == 1
                and any(z["role"] == "source" for z in e["participants"])
                and q["support"] == "well_supported" and "alternatives" not in q
                and "on behalf of" in note["text"] and set(refs) <= set(note["evidence_refs"])
                and not any(z["type"] == "on_behalf_of" for z in r["relations"]),
                "unassessed receipt direction")
        relation = b.add("relations", dict(type="on_behalf_of", subject_id=a["ref"],
                         object_id=party, scope_refs=[eid], evidence=refs), "rel")
        q["targets"].extend(_target(relation, k) for k in ("type", "subject_id", "object_id"))
    for q in r["qualifications"]:
        own = [t for t in q["targets"] if t["record_id"] == principal]
        wide = _target(eid, "participants") in q["targets"]
        if not (own or wide):
            continue
        require(q["support"] == "well_supported" and "alternatives" not in q
                and set(p["evidence"]) <= set(ix[q["reasoning_ref"]]["evidence_refs"]),
                "changed dependence on principal")
        for t in own:
            require(t["field"] in {"/role", "/ref"}, "other party assessment")
            q["targets"].remove(t)
        target = _target(relation, "object_id")
        if target not in q["targets"] and _target(relation, "scope_refs") not in q["targets"]:
            q["targets"].append(target)
    e["participants"].remove(p)
    return dict(id=principal, prior=p, relation=relation, actor=actor, entry=eid)


def _document(b, ix, lines, step):
    line, ids, context = step["document"]
    links = [ix[k] for k in ids]
    m = ix[links[0]["ref"]]
    words = line_tokens(lines[line - 1])
    hosts = [e for e in b.record["entries"] if any(p in links for p in (e.get("participants") or []))]
    require(words[:2] == ["kiszib3", m["literal"]] and m["kind"] == "person"
            and m["search_form"] == m["literal"]
            and ix[m["evidence"][0]]["spans"] == [dict(line=line, token_start=1, token_end=2)]
            and len(hosts) == len(links), "changed documentary mention")
    for e, p in zip(hosts, links):
        require(p in e["participants"] and m["part_id"] == e["part_id"]
                and p["role"] == "unclassified" and p["ref"] == m["id"]
                and p["native_label"] in {"kiszib3", " ".join(words)}
                and b.literal(p["evidence"]) == " ".join(words)
                and (any(k == p["id"] and eid == e["id"] for eid, k, _, _ in step["agency"])
                     or (e["action"]["type"] == "reference" and ix[e["part_id"]]["kind"] == "envelope"
                         and e["action"]["evidence"] == p["evidence"]
                         and any(z["type"] == "repeated_representation" and e["id"] in z["members"]
                                 for z in b.record["relations"]))
                     or any(z["ref"] == m["id"] and z["role"] in {"recipient", "custodian"}
                            for z in e["participants"])), "changed documentary or economic role")
        p.pop("native_label")
        p["role"] = "document_party"
    marker, = documentary.attribute(b.record, b.original)
    require(marker["cue"] == [line, 0, "kiszib3"] and marker["links"] == ids
            and marker["prior"] is None, "changed native marker")
    if marker["inherited"]:
        require(marker["inherited"] == ["q14"] and ids == ["link6"]
                and ix["q14"]["support"] == "well_supported", "changed party assessment")
    else:
        refs = [k for e in hosts for k in e["action"]["evidence"]]
        refs.extend(k for e in hosts for p in e["participants"]
                    if p in links or p["role"] == "recipient"
                    or p.get("native_label", "").startswith("mu kiszib3 ") for k in p["evidence"])
        refs.extend(k for eid, _, party, _ in step["agency"] if ix[eid] in hosts
                    for k in ix[party]["evidence"])
        for eid, other, party, key in step["agency"]:
            if isinstance(key, dict) and ix[eid]["part_id"] == m["part_id"]:
                refs.extend(ix[party]["evidence"] + ix[other]["evidence"])
        refs = sorted(set(refs), key=lambda k: (ix[k]["spans"][0]["line"], k))
        b.qualify([_target(k, "role") for k in ids] + [_target(marker["id"], "scope_refs")],
                  "well_supported", ["meaning", "permitted_use"], context, refs)
    return marker


def repair(record, plan, original):
    step, = plan
    require(step["source"] == record["document"]["source_id"] and _pin(record, step) == step["pin"]
            and (step["agency"] or step["document"]), "changed agency decisions or source")
    working = deepcopy(record)
    b = RecordBuilder._for_edit(working, original, namespace="agency")
    text, lines = _witness(working["document"], original)
    ix = local_index(working)
    edits = [_agency(b, ix, text, row) for row in step["agency"]]
    removed = {edit["id"] for edit in edits}
    if step["document"]:
        edits.append(_document(b, ix, lines, step))
    for _, obj in walk(working):
        for v in obj.values():
            values = v if isinstance(v, list) else [v]
            require(not any(isinstance(k, str) and k in removed for k in values), "retired party reference")
    record.update(working)
    return edits
