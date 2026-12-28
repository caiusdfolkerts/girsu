"""Withhold interrupted parcel assignments while preserving the local captions."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("field_losses", key="loss")


def _lines(ix, obj):
    return {p["line"] for k in obj["evidence"] for p in ix[k]["spans"]}


def _check(record, step, ix, lines, prior):
    n = step["loss"]
    require(prior == step["prior"] and step["links"]
            and step["pin"] == digest(encode({k: v for k, v in step.items() if k != "pin"}))
            and lines[n - 1].strip() in {"$ rest broken", "$ beginning broken"}
            and all(line_tokens(lines[i - 1]) for i in step["lines"]), "changed field decision")
    rows = list(dict.fromkeys(x[0] for x in step["links"]))
    group, relation = step["group"], step["relation"]
    require(bool(group) != bool(relation), "expected farmer or field caption")
    protected = {relation, group}
    for owner, part, key, ref in step["links"]:
        e, link, who = ix[owner], ix[key], ix[ref]
        require(e in record["entries"] and e.get("measurements")
                and part in ("places", "participants") and link in e[part] and link["ref"] == ref
                and who in record["mentions"] and who["part_id"] == e["part_id"]
                and link["role"] in ({"associated_person"} if part == "participants"
                                     else {"location", "reference_location"})
                and max(_lines(ix, e)) < n < min(_lines(ix, who))
                and _lines(ix, who) == _lines(ix, link)
                and (_lines(ix, e) | _lines(ix, who)) <= set(step["lines"]),
                "changed cross-column attribution")
        protected.add(key)
    require(not any(t["record_id"] in protected and t["field"] in ("/ref", "/role", "/scope_refs")
                    for q in record["qualifications"] for t in q["targets"]),
            "competing field assessment")
    if group:
        caption = ix[group]
        person, = caption["participants"]
        require(caption["kind"] == "group" and person["role"] == "associated_person"
                and all(ref == person["ref"] for _, _, _, ref in step["links"])
                and caption["evidence"] == [a for k in rows for a in ix[k]["evidence"]] + person["evidence"]
                and any(z["type"] == "title" and z["subject_id"] == person["ref"]
                        and z["value"]["code"] == "farmer" for z in record["relations"]),
                "different farmer caption")
    else:
        z = ix[relation]
        require(z in record["relations"] and z["type"] == "unclassified"
                and z["native_label"].startswith(("a-sza3 ", "GAN2-gu4"))
                and z["scope_refs"][:len(rows)] == rows and min(_lines(ix, z)) > n
                and all(min(_lines(ix, ix[k])) > n for k in z["scope_refs"][len(rows):])
                and ("object_id" not in z or z["object_id"] is None),
                "changed field limits")
    return rows


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    prior = digest(encode(record))
    ix = local_index(record)
    keys = [k for step in plan for _, _, k, _ in step["links"]]
    require(plan and len(set(keys)) == len(keys), "repeated assignment")
    panels = [_check(record, step, ix, lines, prior) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="field_loss")
    events = []
    for step, rows in zip(plan, panels):
        targets, assignments = [], []
        for _, _, key, ref in step["links"]:
            target = dict(record_id=key, field="/ref")
            targets.append(target)
            assignments.append(dict(target=target, value=ref))
            ix[key]["ref"] = None
        if step["group"]:
            group = ix[step["group"]]
            group["evidence"] = list(group["participants"][0]["evidence"])
        else:
            relation = ix[step["relation"]]
            remaining = relation.pop("scope_refs")[len(rows):]
            if remaining:
                relation["scope_refs"] = remaining
        refs = [editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in step["lines"]]
        option = dict(id=editor.new_id("option"), assignments=assignments)
        claim = editor.qualify(targets, "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
                               step["text"], refs, null_reason="unresolved",
                               alternatives=dict(exhaustive=False, options=[option]))
        events.append(dict(id=step["group"] or step["relation"], assessment=claim))
    return events
