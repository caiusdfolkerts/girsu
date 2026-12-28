"""Limit receipt assertions to the subject of a single reviewed taking."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("receipt_layers", key="actor")


def _rows(record, actor):
    return [(e, p) for e in record["entries"] for p in e.get("participants") or []
            if p.get("ref") == actor and p["role"] == "recipient"]


def binding(record, index, step):
    doc = record["document"]
    q = index[step["claim"]]
    actor = step["actor"]
    return digest(encode([doc["source_id"], doc["source_version"], index[actor],
                          _rows(record, actor), q, index[q["reasoning_ref"]],
                          index.get(step.get("relation")), doc["evidence"],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, index, step, literals, lines):
    rows = _rows(record, step["actor"])
    q = index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    actor = index[step["actor"]]
    require(len(rows) >= 2 and [p["id"] for _, p in rows] == step["links"]
            and len(rows) == len({e["id"] for e, _ in rows})
            and actor in record["mentions"] and actor["kind"] == "person"
            and all(e["part_id"] == actor["part_id"] and p["evidence"] == rows[0][1]["evidence"]
                    for e, p in rows), "changed receipt links or passage")
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and not {"alternatives", "null_reason"} & q.keys()
            and binding(record, index, step) == step["pin"], "changed assessment or postings")
    ids = set(step["links"])
    require(not any(t["record_id"] in ids or t["record_id"] in {e["id"] for e, p in rows}
                    and t["field"] == "/participants"
                    for prior in record["qualifications"] for t in prior["targets"]),
            "existing recipient qualification")
    actions = [e["action"] for e, p in rows]
    types = [(a["type"], a["state"]) for a in actions]
    layout = [[(index[m["subject_ref"]]["type_id"], m["function"])
               for m in e["measurements"]] for e, p in rows]
    mode = step["mode"]
    received = ("receipt", "source_asserts_completed")
    require(mode in {"silver", "workforce", "roster"}
            and types == ([("reference", "stated"), received] if mode == "workforce"
                          else [received] * len(rows)), "changed receipt actions")
    verb = "i3-dab5" if mode == "roster" else "szu ba-ti"
    require(sum(" ".join(line_tokens(line)).endswith(verb) for line in lines) == 1
            and all(verb in [literals[x] for x in a["evidence"]]
                    for a in actions if a["type"] == "receipt"),
            "missing or repeated receipt clause")
    def target(obj, field):
        return dict(record_id=obj["id"], field="/" + field)

    targets = [target(p, "role") for e, p in rows]
    if mode == "silver":
        (grain, party), (silver, _) = rows
        relation = index[step["relation"]]
        require(layout == [[("barley", "amount")], [("silver", "amount")]]
                and actions[0]["evidence"] == actions[1]["evidence"]
                and relation in record["relations"] and relation["native_label"] == "sze-bi"
                and relation["subject_id"] == silver["id"]
                and relation["scope_refs"] == [grain["id"]]
                and literals[grain["evidence"][0]].startswith("sze-bi ")
                and "received silver, its grain counterpart" in reason["text"]
                and all(target(e["measurements"][0], "function") in q["targets"] for e, p in rows),
                "expected the assessed silver and its barley equivalent")
        targets += [target(actions[0], k) for k in ("type", "state")]
        targets += [target(grain["measurements"][0], "adopted/components")]
    else:
        allowance = [("personnel", "amount"), ("barley", "rate")]
        entries = [allowance] if mode == "workforce" else [
            [("personnel", None), ("barley", "amount")]] * 13 + [allowance] * 2
        require(layout == entries + [[("barley", "amount")]]
                and any(literals[x].startswith("sze-bi ") for x in rows[-1][0]["evidence"]),
                "changed workforce or written grain amount")
        if mode == "roster":
            require(all(target(a, "type") in q["targets"]
                        and a["evidence"] == actions[0]["evidence"] for a in actions)
                    and "common receipt scope" in reason["text"], "changed common receipt")
            targets += [target(a, "state") for a in actions]
    refs = [*reason["evidence_refs"], *actor["evidence"]]
    for e, p in rows:
        refs.extend([*e["evidence"], *p["evidence"], *e["action"]["evidence"]])
    return rows, targets, list(dict.fromkeys(refs)), reason["id"]


def repair(record, plan, original):
    require(len(plan) == 1, "expected one bounded receipt")
    step, = plan
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    rows, targets, refs, reason = _check(record, index, step, literals, lines)
    editor = RecordBuilder._for_edit(record, original, namespace="receipt_layers")
    impact = ["permitted_use"]
    if step["mode"] == "silver":
        grain, party = rows[0]
        grain["action"].update(type="reference", state="stated", evidence=grain["evidence"].copy())
        party["role"] = "associated_person"
        impact.append("meaning")
    claim = editor.qualify(targets, "well_supported", impact, step["reason"], refs,
                           premise_refs=[reason])
    return [dict(id=claim, mode=step["mode"], links=step["links"])]
