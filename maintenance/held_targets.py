"""Limit positive readings to surviving operands and classifications.

Each reviewed null already has its own local hold. Broader restrictions
on use, including those on unquantifiable amounts, are left in place.
"""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index, resolve_target


def decisions():
    return decisions_for("held_targets", key="claim")


def _pin(record, ix, step):
    key, line = step["claim"], step["line"]
    q = ix[key]
    note = ix[q["reasoning_ref"]]
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and set(q) == {"id", "support", "reasoning_ref", "targets", "impact"}
            and note in record["reasoning"] and not note["premise_refs"]
            and set(note) == {"id", "text", "premise_refs", "evidence_refs"},
            f"{key}: conditional or dependent reading")
    target = step["held"]
    require(target in q["targets"] and resolve_target(ix, target) is None,
            f"{key}: expected a withheld field")
    owner, path = ix[target["record_id"]], target["field"]
    related = [c for c in record["qualifications"] if target in c["targets"]]
    holds = [c for c in related if c["support"] != "well_supported"]
    require(holds and all(c["support"] == "unresolved" and c.get("null_reason")
                          for c in holds)
            and all("alternatives" not in c for c in related),
            f"{key}: missing local hold or conditional field")
    shared = [c for c in record["qualifications"] if c["reasoning_ref"] == note["id"]]
    raw = encode(record)
    require(not any({key, note["id"]}.intersection(z["premise_refs"]) for z in record["reasoning"])
            and raw.count(encode(key).strip()) == 1
            and raw.count(encode(note["id"]).strip()) == 1 + len(shared),
            f"{key}: referenced reading")
    refs = {ref for c in related for ref in ix[c["reasoning_ref"]]["evidence_refs"]}

    def lines(why):
        return {span["line"] for ref in why["evidence_refs"] for span in ix[ref]["spans"]}

    require(line in lines(note) and all(line in lines(ix[h["reasoning_ref"]]) for h in holds),
            f"{key}: detached local evidence")
    rest = [t for t in q["targets"] if t != target]
    new = step.get("status")
    if new:
        require(not rest and path == "/adopted" and owner["subject_ref"] == new
                and ix[new]["type_id"] == "personnel" and owner["function"] == "amount"
                and len(owner["expression"]["terms"]) == 1
                and owner["expression"]["terms"][0]["number"] is None
                and ix[new]["attributes"]["status"]["value"] == "atf:tab%3F"
                and {s["line"] for k in ix[new]["attributes"]["status"]["evidence"]
                     for s in ix[k]["spans"]} == {line},
                f"{key}: changed queried class")
        refs.update(ix[new]["attributes"]["status"]["evidence"])
        rest = [dict(record_id=new, field="/attributes/status/value")]
        require(not any(rest[0] in c["targets"] for c in record["qualifications"]),
                f"{key}: another class assessment")
    elif rest:
        require(len(rest) == 1 and resolve_target(ix, rest[0]) is not None, f"{key}: unclear scope")
        other = ix[rest[0]["record_id"]]
        field = rest[0]["field"]
        require((path == "/type_id" and field == "/adopted" and other["subject_ref"] == owner["id"])
                or (path == "/month_name" and field == "/year_formula" and owner == other)
                or (path == "/adopted" and field == "/number"
                    and other in owner["expression"]["terms"] and not other.get("deleted")
                    and any(z["number"] is None for z in owner["expression"]["terms"])),
                f"{key}: unrelated positive reading")
    else:
        require(path in {"/type_id", "/expression"} and
                (path != "/expression" or owner["adopted"] is None),
                f"{key}: cannot retire this reading")
    require((rest and len(shared) == 1 and step["text"].strip()) or
            (not rest and not step["text"] and
             (len(shared) == 1 or path == "/expression")), f"{key}: shared or missing explanation")
    binding = [record["document"]["source_version"], [ix[k] for k in sorted(refs)],
               owner, [ix[t["record_id"]] for t in rest], related, shared,
               [ix[c["reasoning_ref"]] for c in related],
               {k: v for k, v in step.items() if k != "pin"}]
    return digest(encode(binding)), rest, len(shared) == 1


def repair(record, plan, original):
    _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len({step["claim"] for step in plan}) == len(plan), "missing or repeated claim")
    events = []
    for step in plan:
        pin, rest, unique = _pin(record, ix, step)
        key = step["claim"]
        require(pin == step["pin"], f"{key}: changed assessment or source context")
        events.append(dict(id=key, targets=rest, retire_reason=not rest and unique))
    drops = {event["id"] for event in events if not event["targets"]}
    for event in events:
        if event["id"] in drops and not event["retire_reason"]:
            note = ix[event["id"]]["reasoning_ref"]
            require(any(c["reasoning_ref"] == note and c["id"] not in drops
                        for c in record["qualifications"]), "orphan shared explanation")
    for step, event in zip(plan, events, strict=True):
        q = ix[event["id"]]
        reason = ix[q["reasoning_ref"]]
        if event["targets"]:
            q["targets"] = event["targets"]
            reason["text"] = step["text"]
        else:
            record["qualifications"].remove(q)
            if event["retire_reason"]:
                record["reasoning"].remove(reason)
    return events
