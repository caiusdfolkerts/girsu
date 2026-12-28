"""Index explicit geographic endpoints and separate places from personal associations."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("place_channels", key="source")


def binding(r, step):
    ix = local_index(r)
    keys = {k for e, p, m, *_ in step["rows"] for k in (e, p, m)}
    keys.update(step["basis"])
    claims = [q for q in r["qualifications"] if q["id"] in keys
              or any(t["record_id"] in keys for t in q["targets"])]
    keys.update(q["reasoning_ref"] for q in claims)
    keys.update(k for obj in list(keys) for k in ix[obj].get("evidence", []))
    return digest(encode([r["document"]["source_version"], [ix[k] for k in sorted(keys)],
                          claims, {k: v for k, v in step.items() if k != "pin"}]))


def _check(r, ix, lines, text, step, row):
    entry, link, place, line, role = row
    e, p, m = ix[entry], ix[link], ix[place]
    prior = p["role"]
    require(e in r["entries"] and p in e["participants"] and p["ref"] == place
            and m in r["mentions"] and m["kind"] == "place" and m["part_id"] == e["part_id"]
            and not any(z["ref"] in {place, None} for z in e.get("places", []))
            and prior in {"associated_person", "unclassified", "source"}
            and role in {"origin", "destination", "reference_location"}, "changed place context")
    moving = prior == "associated_person" or (prior == "unclassified" and role != "reference_location")
    for q in r["qualifications"]:
        for target in q["targets"]:
            key, field = target["record_id"], target["field"]
            if key == entry and field.startswith("/places"):
                raise ValueError("existing place assessment")
            if (key == link or key == entry and field.startswith("/participants")
                    or key == place and field == "/kind"):
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and (not moving or key == place), "protected participant or locality")
    anchor, = m["evidence"]
    span, = ix[anchor]["spans"]
    words = line_tokens(lines[line - 1])
    start, end = span["token_start"], span["token_end"]
    clause = " ".join(words[start:end])
    require(line > 0 and span["line"] == line and text[anchor] == m["literal"]
            and clause in {m["literal"], m["literal"] + "-ta"}
            and any(s["line"] == line and s["token_start"] <= start and s["token_end"] >= end
                    and "character_start" not in s for k in p["evidence"] for s in ix[k]["spans"]),
            "place and clause disagree")
    refs = list(dict.fromkeys([*m["evidence"], *p["evidence"], *e["evidence"]]))
    if prior == "source":
        require(role == "origin" and clause.endswith("-ta") and end == len(words)
                and m["search_form"], "unsupported provenance")
    elif prior == "associated_person":
        require(m["search_form"] and role == ("origin" if clause.endswith("-ta")
                else "reference_location") and "-sze3" not in clause, "unsupported association")
    elif moving:
        require(p["native_label"] == clause == m["literal"] and words == clause.split()
                and {z["role"] for z in e["participants"]} >= {"recipient", "intermediary"},
                "independent native label or missing parties")
        if role == "destination":
            recipient, = [z for z in e["participants"] if z["role"] == "recipient"]
            refs.extend(recipient["evidence"])
            require(clause.endswith("{ki}-sze3") and e["action"]["type"] == "receipt"
                    and any("written destination" in ix[ix[k]["reasoning_ref"]]["text"]
                            for k in step["basis"]), "missing goal assessment")
        else:
            intermediary, = [z for z in e["participants"] if z["role"] == "intermediary"]
            require(clause.endswith("-ta") and line_tokens(lines[line])[0] == "giri3"
                    and any(s["line"] == line + 1 and s["token_start"] == 0
                            for k in intermediary["evidence"] for s in ix[k]["spans"])
                    and e["action"]["type"] == "reference", "missing roster context")
            refs.extend(intermediary["evidence"])
    else:
        require(p["native_label"] and any(
            t["record_id"] in {entry, link, place} for k in step["basis"] for t in ix[k]["targets"]),
            "missing geographic assessment")
    return e, p, role, moving, refs


def repair(record, plan, original):
    step, = plan
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    rows = step["rows"]
    require(step["source"] == record["document"]["source_id"] and rows
            and len(rows) == len({row[0] for row in rows}) == len({row[1] for row in rows})
            and binding(record, step) == step["pin"], "changed place decision")
    claims = [ix[key] for key in step["basis"]]
    require(all(q in record["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q for q in claims), "uncertain locality premise")
    checked = [_check(record, ix, lines, text, step, row) for row in rows]
    b = RecordBuilder._for_edit(record, original, namespace="geography")
    edits, evidence, targets = [], [], []
    for e, p, role, moving, refs in checked:
        if moving:
            e["participants"].remove(p)
            if not e["participants"]:
                del e["participants"]
            link = {k: p[k] for k in ("id", "ref", "evidence")}
            link["role"] = role
        else:
            link = b.link(p["ref"], role, p["evidence"])
        e.setdefault("places", []).append(link)
        evidence.extend(refs)
        targets.extend(dict(record_id=link["id"], field=f) for f in ("/ref", "/role"))
        edits.append(dict(id=e["id"], prior=p, moved=moving, result=link))
    claim = b.qualify(targets, "well_supported", ["meaning", "permitted_use"], step["text"],
                      list(dict.fromkeys(evidence)),
                      premise_refs=list(dict.fromkeys(q["reasoning_ref"] for q in claims)))
    return [dict(z, assessment=claim) for z in edits]
