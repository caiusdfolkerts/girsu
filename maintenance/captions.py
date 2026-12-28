"""Restrict a caption to the claims licensed by its local wording and assessment."""

from .author import RecordBuilder
from .storage import require
from .validator import _witness, local_index


def scopes(record, plan, original):
    """Retain possible entry lists in evidence without asserting all links by default."""
    index = local_index(record)
    entries = {e["id"] for e in record["entries"]}
    changes = []
    for step in plan:
        key, members = step["relation"], step["members"]
        relation, q = index[key], index[step["q"]]
        reason = index[q["reasoning_ref"]]
        target = dict(record_id=key, field="/scope_refs")
        split = step.get("split")
        require(members and relation["scope_refs"] == members and entries.issuperset(members)
                and any(span["line"] == step["line"] for ref in relation["evidence"] for span in index[ref]["spans"])
                and q["targets"] == [target] and q["support"] == ("ambiguous" if split else "unresolved")
                and "alternatives" not in q and "null_reason" not in q
                and step["text"].strip() and set(reason["evidence_refs"]) <= set(step["refs"])
                and sum(c["reasoning_ref"] == reason["id"] for c in record["qualifications"]) == 1,
                f"{key}: changed caption or unresolved scope")
        if split is None:
            readings = [("possible", members)]
        else:
            positions = [index[index[m]["evidence"][0]]["spans"][0]["line"] for m in members]
            require(0 < split < len(members) and max(positions[:split]) < step["line"] < min(positions[split:]),
                    f"{key}: missing directional candidate")
            readings = [("preceding", members[:split]), ("following", members[split:])]
        options = [dict(id=f"{label}_{key}", assignments=[dict(target=target.copy(), value=list(group))])
                   for label, group in readings]
        q["alternatives"] = dict(exhaustive=False, options=options)
        if "permitted_use" not in q["impact"]:
            q["impact"].append("permitted_use")
        reason.update(text=step["text"], evidence_refs=step["refs"])
        changes.append(dict(id=key, assessment=q["id"], line=step["line"],
                            options=[option["id"] for option in options]))
    return changes


def cores(record, plan, original):
    """Retain the secure part of an assessed caption, preserving competing extents."""
    index = local_index(record)
    entries = {e["id"]: e for e in record["entries"]}
    changes = []
    for step in plan:
        key, prior = step["relation"], step["prior"]
        rel, q = index[key], index[step["q"]]
        target = dict(record_id=key, field="/scope_refs")
        subject = entries[step["subject"]]
        anchor = {s["line"] for ref in subject["evidence"] for s in index[ref]["spans"]}
        require(rel in record["relations"] and rel["type"] == "unclassified"
                and rel["subject_id"] == subject["id"] and rel["scope_refs"] == prior
                and step["line"] in anchor
                and any(s["line"] == step["line"] for ref in rel["evidence"] for s in index[ref]["spans"]),
                f"{key}: changed caption context")
        options = q["alternatives"]["options"]
        require(q["support"] == step["support"] in {"ambiguous", "unresolved"} and target in q["targets"] and options
                and not q["alternatives"]["exhaustive"]
                and [o["id"] for o in options] == step["options"]
                and all(len(o["assignments"]) == 1 and o["assignments"][0]["target"] == target
                        for o in options), f"{key}: changed or coupled alternatives")
        readings = [o["assignments"][0]["value"] for o in options]
        require(all(v and all(e in entries and entries[e]["part_id"] == subject["part_id"]
                              for e in v) for v in [prior, *readings]),
                f"{key}: missing or cross-witness scope")
        extra = step.get("option")
        if extra:
            # The prior was a separate proposed reading, never just the union of two frames.
            require(prior not in readings and extra not in index and q["targets"] == [target]
                    and set(prior) != set().union(*readings),
                    f"{key}: repeated or composite reading")
        else:
            require(any(set(prior) == set(v) for v in readings), f"{key}: losing a possible reading")
        common = [e for e in prior if all(e in v for v in readings)] or [subject["id"]]
        # A nonexhaustive list cannot establish that an adjacent posting is secure.
        # P235778 explicitly withholds even the nearest three goats at the break.
        if record["document"]["source_id"] == "P235778" and key == "rel1":
            require(common == ["entry4"] and subject["id"] == "entry53"
                    and "Only the hide or carcass clause" in index[q["reasoning_ref"]]["text"],
                    f"{key}: changed mortality caption")
            common = [subject["id"]]
        require(common == step["keep"] and common != prior, f"{key}: missing secure scope")
        if extra:
            options.append(dict(id=extra, assignments=[dict(target=target, value=prior)]))
        if "text" in step:
            why = index[q["reasoning_ref"]]
            require(step["text"].strip() and sum(z["reasoning_ref"] == why["id"]
                    for z in record["qualifications"]) == 1, f"{key}: shared or empty explanation")
            why["text"] = step["text"]
        rel["scope_refs"] = common
        changes.append(dict(id=key, assessment=q["id"], line=step["line"],
                            prior=prior, result=common, option=extra))
    return changes


def custody(record, plan, original):
    """Identify the named taker in an assessed field account, preserving field scope."""
    index = local_index(record)
    editor = RecordBuilder._for_edit(record, original)
    evidence, _ = _witness(record["document"], original)
    held = {t["record_id"] for q in record["qualifications"]
            if q["support"] != "well_supported" or "alternatives" in q for t in q["targets"]}
    changes = []
    for step in plan:
        entry, link = index[step["entry"]], index[step["link"]]
        name = index[link["ref"]]
        clause, verb, prior = step["clause"], step["verb"], step["prior"]
        action = prior["id"] if prior else "custody_" + link["id"]
        require(entry.get("action") == prior and not entry.get("measurements")
                and entry["participants"] == [link] and link["role"] == "associated_person"
                and name["kind"] == "person" and name["literal"]
                and not held.intersection((entry["id"], link["id"], action))
                and (prior == dict(id=action, evidence=[verb], type="other",
                                   native_label="i3-dab5", state="stated") if prior else action not in index),
                f"{action}: changed or disputed participant or act")
        require(evidence[clause].startswith(name["literal"] + " ") and evidence[clause].endswith(" i3-dab5")
                and (verb == clause or evidence[verb] == "i3-dab5")
                and all(index[k]["spans"][0]["line"] == step["line"] for k in (clause, verb))
                and {clause, verb} <= set(step["refs"]) and step["text"].strip(),
                f"{action}: missing named custody clause")
        link.update(role="custodian", evidence=list(dict.fromkeys([*link["evidence"], clause])))
        entry["action"] = dict(id=action, evidence=[verb], type="custody", state="source_asserts_completed")
        targets = [dict(record_id=link["id"], field="/role"),
                   dict(record_id=action, field="/type"), dict(record_id=action, field="/state")]
        claim = editor.qualify(targets, "well_supported", ["meaning", "permitted_use"],
                               step["text"], step["refs"])
        changes.append(dict(id=entry["id"], action=action, participant=link["id"],
                            line=step["line"], assessment=claim))
    return changes
