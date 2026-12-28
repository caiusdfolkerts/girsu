"""Reassess exact personal boundaries, retaining every original witness and role."""
from .storage import decisions_for, require
from .case_endings import _publish
from .validator import _witness, conservative_search_form, local_index, line_tokens


def decisions():
    return decisions_for("party_keys", key=0)


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    pending, updates = [], []
    require(plan and len(plan) == len({row[0] for row in plan}), "missing or repeated occurrence")
    for key, old, new, literal, anchor, context, refs, prior, basis in plan:
        m = index[key]
        target = dict(record_id=key, field="/search_form")
        claims = [q for q in record["qualifications"] if target in q["targets"]]
        suffix = old[len(new):]
        span, = index[anchor]["spans"]
        line = span["line"]
        context = {int(number): text for number, text in context.items()}
        require(m in record["mentions"] and m["kind"] == "person"
                and m["search_form"] == old
                and (old == conservative_search_form(literal) or
                     (record["document"]["source_id"] == "P203122" and key == "m3"
                      and old == "na-mu-ka" and literal == old + "-sze3"))
                and m["literal"] == evidence[anchor] == literal and m["evidence"] == [anchor]
                and old != "tul2-ta" and new and old == new + suffix
                and suffix in ("-ta", "-ra", "-sze3", "-ke4", "-ka-ke4", "-ka", "-ka-ra", "-e", "-me")
                and [q["id"] for q in claims] == ([prior] if prior else [])
                and all(q["support"] == "well_supported" and "alternatives" not in q for q in claims)
                and basis.strip() and refs[0] == anchor and set(refs) <= evidence.keys(),
                f"{key}: changed occurrence or assessment")
        require(line in context and len(context) > 1 and all(
            0 < number <= len(lines) and " ".join(line_tokens(lines[number - 1])) == text
            for number, text in context.items()), f"{key}: changed clause")
        require(all(any(s["line"] in context for s in index[ref]["spans"]) for ref in refs)
                and set(context) <= {s["line"] for ref in refs for s in index[ref]["spans"]},
                f"{key}: missing premise")
        text = f"{basis} The lexical key is {new}. The written {suffix} remains in the literal."
        if prior:
            reason = index[claims[0]["reasoning_ref"]]
            if record["document"]["source_id"] == "P110615" and key == "m3":
                require(prior == "q1" and reason["text"].startswith(
                    "The parent of Ur-Baba is written Ur-e2-sze3 with no separately indicated case ending or comparable shorter name. Preserve the full written name. "),
                    "changed purchase assessment")
                text += " " + reason["text"].split("Preserve the full written name. ", 1)[1]
            else:
                text = reason["text"] + " " + text
            updates.append((m, reason, old, new, refs, prior, text))
        else:
            claim, reason = "q_case_" + key, "reason_case_" + key
            require(claim not in index and reason not in index, f"{key}: reused claim ID")
            pending.append((key, old, new, refs, claim, reason, text))
    changes = _publish(record, index, pending)
    for m, reason, old, new, refs, prior, text in updates:
        m["search_form"] = new
        reason["text"] = text
        reason["evidence_refs"] = list(dict.fromkeys(reason["evidence_refs"] + refs))
        changes.append(dict(id=m["id"], prior=old, new=new, assessment=prior, basis=text))
    return changes
