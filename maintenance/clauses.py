"""Replay reviewed maternal designations and reported speech attributions.

The caller binds each plan to its exact predecessor. These decisions add
native relations, leaving existing kinship, party roles and actions intact.
"""
from .storage import require
from .validator import _witness, local_index


def _check_clause(record, index, literals, step, rid, subject, scope):
    person = index[subject]
    label, anchor = step["label"], step["anchor"]
    evidence = step["evidence"]
    require(step["reason"].strip() and anchor in evidence
            and all(a in literals for a in evidence)
            and step["line"] in {s["line"] for s in index[anchor]["spans"]}
            and label in literals[anchor].split(), f"{rid}: missing native wording")
    require(person in record["mentions"] and person["literal"] == step["name"]
            and any(literals[a] == step["name"] for a in person["evidence"]),
            f"{rid}: changed person or name evidence")
    require(scope and len(scope) == len(set(scope))
            and all(index[k] in record["entries"] and
                    index[k]["part_id"] == person["part_id"] for k in scope)
            and any(p["ref"] == subject for k in scope
                    for p in index[k].get("participants") or []),
            f"{rid}: changed entry context")
    require(not any(k in index for k in (rid, "q_" + rid, "reason_" + rid))
            and not any(r.get("subject_id") == subject
                        and label in (r.get("native_label") or "").split()
                        for r in record["relations"]), f"{rid}: duplicate attribution")


def _mother(record, index, literals, step):
    key, label = step["parentage"], step["label"]
    edge = index[key]
    parent, child = step["mother"], step["child"]
    rid = "maternal_" + key
    _check_clause(record, index, literals, step, rid, parent, step["scope"])
    require(edge in record["relations"] and edge["type"] == "child_of"
            and edge["object_id"] == parent and edge["subject_id"] == child
            and edge["evidence"] == step["evidence"] and index[parent]["kind"] == "person",
            f"{key}: changed mother or child")
    require(child is None or index[child]["kind"] in {"person", "collective"},
            f"{key}: changed endpoint kind")
    require(label in {"ama", "ama-ni", "ama-na", "ama-e", "ama-ne-ne", "ama#"},
            f"{key}: expected a maternal designation")
    held = False
    for q in record["qualifications"]:
        for target in q["targets"]:
            field = target["field"]
            if target["record_id"] != key or field not in {"/subject_id", "/object_id"}:
                continue
            if q["support"] != "well_supported" or q.get("alternatives"):
                require(child is None and field == "/subject_id", f"{key}: held parentage")
                held = True
    require(child is not None or held, f"{key}: unqualified null child")
    marks = ["damaged"] if label == "ama#" else []
    return rid, parent, child, step["scope"], marks, dict(parentage=key)


def _speaker(record, index, literals, step):
    key, label = step["entry"], step["label"]
    speaker, recipient = step["speaker"], step["recipient"]
    rid = "speech_" + key
    _check_clause(record, index, literals, step, rid, speaker, [key])
    entry, person = index[key], index[speaker]
    require(person["kind"] in {"person", "unnamed_role_holder"}
            and all(a in step["evidence"] for a in person["evidence"] + entry["evidence"]),
            f"{key}: changed speaker or local evidence")
    links = [p for p in entry["participants"] if p["ref"] == speaker]
    require(len(links) == 1 and links[0]["id"] == step["link"] and links[0]["role"],
            f"{key}: changed party")
    if recipient:
        other = index[recipient]
        require(other in record["mentions"] and other["kind"] == "person"
                and other["part_id"] == entry["part_id"] and recipient != speaker
                and all(a in step["evidence"] for a in other["evidence"]),
                f"{key}: changed addressee")
    require("du11" in label and label == literals[step["anchor"]].split()[-1],
            f"{key}: missing speech predicate")
    marks = step["marks"]
    needed = {mark for sign, mark in (("[", "restored"), ("#", "damaged")) if sign in label}
    require(set(marks) == needed and len(marks) == len(needed),
            f"{key}: changed editorial dependence")
    for q in record["qualifications"]:
        if q["support"] == "well_supported" and not q.get("alternatives"):
            continue
        for target in q["targets"]:
            ref, field = target["record_id"], target["field"]
            require(ref != step["link"] and not (ref == key and field.startswith("/participants"))
                    and not (ref in (speaker, recipient) and field == "/kind"),
                    f"{key}: disputed party")
    return rid, speaker, recipient, [key], marks, dict(speaker=speaker, entry=key)


def _repair(record, plan, original, key, verify):
    index = local_index(record)
    literals, _ = _witness(record["document"], original)
    require(plan and len({step[key] for step in plan}) == len(plan),
            "missing or repeated attribution decision")
    # Reject the entire plan before writing any new relations.
    checked = [verify(record, index, literals, step) for step in plan]
    edits = []
    for step, (rid, subject, obj, scope, marks, detail) in zip(plan, checked, strict=True):
        label, evidence = step["label"], step["evidence"]
        rel = dict(id=rid, type="unclassified", subject_id=subject, native_label=label,
                   evidence=list(evidence), scope_refs=list(scope))
        targets = [dict(record_id=rid, field="/subject_id")]
        if obj is None:
            rel["value"] = dict(code="unclassified", native_term=label)
            if key == "parentage":
                targets.append(dict(record_id=rid, field="/value"))
        else:
            rel["object_id"] = obj
            targets.append(dict(record_id=rid, field="/object_id"))
        why = dict(id="reason_" + rid, text=step["reason"],
                   evidence_refs=list(evidence), premise_refs=[])
        q = dict(id="q_" + rid, support="well_supported", targets=targets,
                 impact=["meaning", "evidence_dependence"], reasoning_ref=why["id"])
        if marks:
            q["reading_marks"] = [dict(evidence_ref=step["anchor"], condition=c) for c in marks]
        record["relations"].append(rel)
        record["reasoning"].append(why)
        record["qualifications"].append(q)
        edits.append(dict(id=rid, prior=None, line=step["line"], reason=step["reason"], **detail))
    return edits


def mothers(record, plan, original):
    """Preserve the maternal wording without filling a held child endpoint."""
    return _repair(record, plan, original, "parentage", _mother)


def speakers(record, plan, original):
    """Bind the attested speaker and any supported addressee to the utterance."""
    return _repair(record, plan, original, "entry", _speaker)
