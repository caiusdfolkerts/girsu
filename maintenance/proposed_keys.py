"""Separate proposed search spellings from the claims sharing their evidence.

The reviewed fields form a partition. Hold a spelling with another value
only where the same reading governs both. A participant can remain securely
attached to the written occurrence without a full lexical identification.
"""

from copy import deepcopy

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, resolve_target


def decisions():
    return decisions_for("proposed_keys", key="id", group="reviews")


def binding(record, panel):
    ix = local_index(record)
    qs = [ix[k] for k in panel["prior"]]
    notes = [ix[q["reasoning_ref"]] for q in qs]
    watch = {t["record_id"] for q in qs for t in q["targets"]}.union(panel["context"])
    refs = {ref for step in panel["reviews"] for ref in step["evidence"]}
    refs.update(ref for y in notes for ref in y["evidence_refs"])
    refs.update(ref for k in watch for ref in ix[k].get("evidence", []))
    doc = record["document"]
    objects = {k: ix[k] for k in sorted(watch | refs)}
    return digest(encode([doc["source_id"], doc["source_version"], qs, notes, objects, panel]))


def _check(record, ix, panel):
    require(set(panel["prior"]) <= {q["id"] for q in record["qualifications"]},
            "missing original reading assessment")
    qs = [ix[k] for k in panel["prior"]]
    notes = [ix[q["reasoning_ref"]] for q in qs]
    ids = {x["id"] for x in qs + notes}
    steps = panel["reviews"]
    targets = [t for q in qs for t in q["targets"]]
    revised = [t for step in steps for t in step["targets"]]
    require(len(ids) == len(qs + notes) and all(t in targets for t in revised)
            and all(revised.count(t) == 1 and resolve_target(ix, t) is not None for t in targets)
            and any(t["field"] == "/search_form" for t in targets)
            and all(not {"alternatives", "null_reason", "branch_evidence"} & q.keys() for q in qs)
            and all(not y["premise_refs"] and not y.get("supporting_evidence_refs") for y in notes)
            and not any(ids.intersection(y["premise_refs"]) for y in record["reasoning"])
            and not any(q["reasoning_ref"] in ids or any(t in targets for t in q["targets"])
                        for q in record["qualifications"] if q not in qs)
            and not any(a["target"] in targets for q in record["qualifications"]
                        for o in q.get("alternatives", {}).get("options", []) for a in o["assignments"])
            and {e for y in notes for e in y["evidence_refs"]} <= {e for s in steps for e in s["evidence"]}
            and {q["id"] for q in qs if q.get("reading_marks")} <= {s["id"] for s in steps},
            "changed spelling scope, dependency or competing assessment")
    return ids


def _candidate(ix, fields, refs, literal):
    bundle = []
    for t in fields:
        obj, field = ix[t["record_id"]], t["field"]
        value = resolve_target(ix, t)
        require(value and set(obj["evidence"]) <= set(refs), "unbound proposed value")
        if field == "/search_form":
            require(obj["literal"] == "\n".join(literal[e] for e in obj["evidence"]),
                    "changed source spelling")
        elif field == "/members":
            require(obj["type"] == "local_coreference" and len(value) == 2, "changed name pair")
        else:
            require(value in {"/role": {"destination", "source"}, "/kind": {"person"},
                              "/category": {"ritual_or_festival"}}.get(field, ()),
                    "unexpected dependent claim")
        bundle.append(dict(target=t.copy(), value=value))
    require(any(t["field"] == "/search_form" for t in fields), "missing proposed spelling")
    return bundle


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    panel = {k: v for k, v in plan.items() if k != "pin"}
    require(plan["pin"] == binding(record, panel), "changed reading, evidence or decision")
    ids = _check(record, ix, panel)
    work = deepcopy(record)
    editor = RecordBuilder._for_edit(work, original, namespace="reading")
    replacements = {"qualifications": [], "reasoning": []}
    assignments = []
    reserved = set(ix) - ids
    for step in panel["reviews"]:
        key, fields = step["id"], step["targets"]
        old = ix[key] if key in panel["prior"] else {}
        reason = old.get("reasoning_ref", "reason_" + key)
        refs = list(step["evidence"])
        require(fields and step["reason"].strip() and all(literal[e] for e in refs)
                and {key, reason}.isdisjoint(reserved), "invalid reading assessment")
        for n in step.get("lines", []):
            ref = editor.anchor(n, 0, len(line_tokens(lines[n - 1])))
            if ref not in refs:
                refs.append(ref)
        reserved.update([key, reason])
        q = dict(id=key, reasoning_ref=reason, targets=deepcopy(fields),
                 support=step["support"], impact=list(step["impact"]))
        if "reading_marks" in old:
            q["reading_marks"] = deepcopy(old["reading_marks"])
        if step["hold"]:
            option = "candidate_" + key
            require(option not in reserved and q["support"] in {"ambiguous", "unresolved"},
                    "invalid candidate assessment")
            reserved.add(option)
            bundle = _candidate(ix, fields, refs, literal)
            assignments.extend(bundle)
            q.update(null_reason="unresolved",
                     alternatives=dict(exhaustive=False, options=[dict(id=option, assignments=bundle)]))
        replacements["qualifications"].append(q)
        replacements["reasoning"].append(dict(id=reason, evidence_refs=refs,
                                               premise_refs=[], text=step["reason"]))
    # Keep existing positions. Append only the new local assessments.
    for section, rows in replacements.items():
        updated = {row["id"]: row for row in rows}
        retained = []
        for row in work[section]:
            if row["id"] in updated:
                retained.append(updated.pop(row["id"]))
            elif row["id"] not in ids:
                retained.append(row)
        work[section] = retained + list(updated.values())
    revised = local_index(work)
    for a in assignments:
        target = a["target"]
        revised[target["record_id"]][target["field"][1:]] = None
    record.update(work)
    return [dict(id=step["id"], targets=step["targets"], held=step["hold"])
            for step in panel["reviews"]]
