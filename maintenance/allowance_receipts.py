"""Carry assessed receipt scope to the population counts and receiving parties."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("allowance_receipts", key="actor")


def _rows(record, actor):
    return [(e, p) for e in record["entries"] for p in e.get("participants") or []
            if p["role"] == "recipient" and p["ref"] == actor]


def binding(record, index, step):
    doc = record["document"]
    q = index[step["claim"]]
    actor = step["actor"]
    return digest(encode([doc["source_id"], doc["source_version"], doc["evidence"],
                          index[actor], _rows(record, actor), q, index[q["reasoning_ref"]],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, index, step, literals, lines):
    actor = index[step["actor"]]
    rows = _rows(record, actor["id"])
    q = index[step["claim"]]
    note = index[q["reasoning_ref"]]
    mode = step["mode"]
    require(rows and actor in record["mentions"] and actor["kind"] == "person"
            and mode in {"grain", "period", "calves", "standing", "oil"}
            and len(rows) == (2 if mode in {"grain", "standing"} else 1)
            and [p["id"] for e, p in rows] == step["links"]
            and len(set(e["id"] for e, p in rows)) == len(rows)
            and all(actor["part_id"] == e["part_id"] for e, p in rows),
            "changed allowance scope or recipient")
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and not {"alternatives", "null_reason"} & q.keys()
            and step["reason"].strip() and binding(record, index, step) == step["pin"],
            "changed receipt assessment or evidence")
    verb = "i3-dab5" if mode in {"oil", "standing"} else "szu ba-ti"
    line = step["line"]
    require(0 < line <= len(lines) and " ".join(line_tokens(lines[line - 1])).endswith(verb),
            "changed receipt clause")
    refs = [*note["evidence_refs"], *actor["evidence"]]
    targets = []
    counts = []
    for pos, (entry, link) in enumerate(rows):
        a = entry["action"]
        secondary = mode == "standing" and pos == 1
        expected = ("status", "stated") if secondary else ("receipt", "source_asserts_completed")
        require((a["type"], a["state"]) == expected
                and any(literals[k].endswith(verb) and index[k]["spans"][-1]["line"] == line
                        for k in a["evidence"])
                and entry["kind"] == ("subtotal" if mode == "oil" else "detail"),
                "changed verb, stage or posting")
        ms = entry["measurements"]
        layout = [(index[m["subject_ref"]]["type_id"], m["function"]) for m in ms]
        if secondary:
            require(layout == [("personnel", "amount")] * 2
                    and any(literals[k] == "gub-ba sze-ba ka-ga gi-na" for k in a["evidence"]),
                    "changed standing roster")
        elif mode == "calves":
            require(layout == [("unclassified", "amount"), ("barley", "rate"), ("barley", "amount")]
                    and index[ms[0]["subject_ref"]]["native_term_id"] == "atf:amar%20e2-tur3"
                    and ms[1]["adopted"] is None and ms[2]["adopted"]["components"] == {"gur": "65"}
                    and "additional livestock transfer" in note["text"], "changed calf basis")
        else:
            body = [("personnel", "amount"), ("oil" if mode == "oil" else "barley", "rate")]
            if mode == "period":
                body.append(("service", "duration"))
            require(layout == body and (ms[1]["adopted"] or {}).get("population_ref")
                    == ms[0]["subject_ref"] and ms[1]["adopted"]["denominator"]["components"]
                    == {"count": "1"}, "changed allowance population or rate")
        refs.extend(entry["evidence"] + a["evidence"] + link["evidence"])
        targets.append(dict(record_id=link["id"], field="/role"))
        if not secondary:
            stage = dict(record_id=a["id"], field="/state")
            if stage not in q["targets"]:
                targets.append(stage)
            if dict(record_id=a["id"], field="/type") not in q["targets"]:
                targets.append(dict(record_id=a["id"], field="/type"))
        for m in (ms if secondary else ms[:1]):
            require((m["adopted"] or {}).get("dimension") == "count"
                    and m["expression"]["rule"] == "entity_count", "changed counted population")
            counts.append(m["id"])
            refs.extend(m["evidence"])
            targets.append(dict(record_id=m["id"], field="/adopted"))
    require(counts == step["counts"] and len(set(counts)) == len(counts),
            "changed population selection")
    require(not any(t in targets and (prior["support"] != "well_supported" or
                    t["field"] != "/adopted") for prior in record["qualifications"]
                    for t in prior["targets"]), "existing or competing receipt limit")
    return targets, list(dict.fromkeys(refs)), note["id"]


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["actor"] for s in plan})
            and {s["actor"] for s in plan} == {p["ref"] for e in record["entries"]
                    for p in e.get("participants") or [] if p["role"] == "recipient"},
            "missing or repeated recipient")
    pending = [_check(record, index, step, literals, lines) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="allowance_receipt")
    result = []
    for step, (targets, refs, reason) in zip(plan, pending):
        claim = editor.qualify(targets, "well_supported", ["permitted_use"], step["reason"], refs,
                               premise_refs=[reason])
        result.append(dict(id=claim, actor=step["actor"], counts=step["counts"]))
    return result
