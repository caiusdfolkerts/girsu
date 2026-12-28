"""Preserve local ku3 on measured silver, keeping full account names in their own clauses."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("silver_words", key="item")


def _points(index, refs):
    return {(sp["line"], pos) for ref in refs or () for sp in index[ref]["spans"]
            for pos in range(sp["token_start"], sp["token_end"])}


def _signature(measure):
    """Allow a separately reviewed la2 anchor without changing the amount or its terms."""
    expr = measure["expression"]
    terms = [{k: v for k, v in term.items() if k != "evidence"} for term in expr["terms"]]
    return digest(encode([measure["adopted"], expr["id"], expr["rule"], terms]))


def repair(record, plan, original):
    doc = record["document"]
    ix = local_index(record)
    words, lines = _witness(doc, original)
    selected, occupied = [], set()
    for entry in record["entries"]:
        for item in entry.get("items") or ():
            occupied.update(_points(ix, item["designation"]))
        for measure in entry.get("measurements") or ():
            for term in (measure.get("expression") or {}).get("terms", ()):
                occupied.update(_points(ix, term["evidence"]))
                occupied.update(_points(ix, term.get("unit_evidence")))
    require(plan and len(plan) == len({x["item"] for x in plan}), "missing or repeated silver decision")
    for step in plan:
        key, mid, eid = step["item"], step["measure"], step["entry"]
        item, measure, entry = ix[key], ix[mid], ix[eid]
        n, pos, caption = step["line"], step["pos"], step["caption"]
        require(0 < n <= len(lines) and lines[n - 1] == step["clause"],
                f"{key}: changed numbered line")
        row = line_tokens(lines[n - 1])
        require(row[pos] == "ku3" and row.count("ku3") == 1
                and row[pos + 1:] in ([], ["a2", "gul-la", "erin2-na"], ["sze", "ur5-ra", "e3-a"])
                and (pos == len(row) - 1 or not step["prior"])
                and (n, pos) not in occupied and caption in entry["evidence"]
                and caption in measure["evidence"] and (n, pos) in _points(ix, [caption]),
                f"{key}: missing local ku3")
        old = step["prior"]
        require(item == dict(id=key, type_id="silver", designation=old,
                             native_term_id="atf:ku3-babbar" if old else None)
                and item in entry["items"] and entry in record["entries"]
                and measure in entry["measurements"] and measure["subject_ref"] == key
                and measure["function"] == "amount" and measure["adopted"]["dimension"] == "mass"
                and [m["id"] for e in record["entries"] for m in e.get("measurements") or ()
                     if m["subject_ref"] == key] == [mid], f"{key}: changed silver posting")
        if old:
            require(len(old) == 1 and words[old[0]] == "ku3-babbar"
                    and ix[old[0]]["spans"] == step["prior_spans"]
                    and all(line != n for line, _ in _points(ix, old)),
                    f"{key}: changed full designation")
        expr = measure["expression"]
        coords = set().union(*(_points(ix, t["evidence"]) for t in expr["terms"]))
        end = max(j for _, j in coords)
        require({line for line, _ in coords} == {n}
                and row[end + 1:pos] in ([], ["ma-na"], ["gin2"], ["sze"], ["sze", "la2-ia3"])
                and _signature(measure) == step["signature"], f"{key}: changed mass expression")
        focus = {eid, key, mid, expr["id"]} | {t["id"] for t in expr["terms"]}
        require(not any(focus.intersection(rel.get("members") or ())
                        for rel in record["relations"] if rel["type"] == "repeated_representation"),
                f"{key}: repeated representation")
        assessments = []
        for q in record["qualifications"]:
            targets = [t for t in q["targets"] if t["record_id"] in focus]
            if not targets:
                continue
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    f"{key}: held posting")
            if dict(record_id=key, field="/type_id") in targets:
                assessments.append(q["id"])
        require(assessments == step["assessments"] and (old or assessments), f"{key}: changed assessment")
        if step.get("note"):
            note = ix[step["note"]]
            require(len(assessments) == 1 and ix[assessments[0]]["reasoning_ref"] == note["id"]
                    and digest(encode(note)) == step["note_hash"] and step["text"].strip(),
                    f"{key}: changed explanation")
        span = [dict(line=n, token_start=pos, token_end=pos + 1)]
        require(not any(ev["spans"] == span for ev in doc["evidence"])
                and "silver_word_" + key not in ix and step["reason"].strip(),
                f"{key}: unexpected anchor")
        occupied.add((n, pos))
        selected.append((item, step, span))

    changes = []
    for item, step, span in selected:
        key = item["id"]
        ref = "silver_word_" + key
        doc["evidence"].append(dict(id=ref, spans=span))
        words[ref] = "ku3"
        item.update(designation=[ref], native_term_id=native_term_id([ref], words))
        changes.append(dict(id=key, prior=step["prior"], result=[ref], reason=step["reason"]))
        if step.get("note"):
            note = ix[step["note"]]
            prior = dict(note)
            note["evidence_refs"] = list(dict.fromkeys(note["evidence_refs"] + step["prior"] + [ref]))
            note["text"] = step["text"]
            changes.append(dict(id=note["id"], prior=prior, result=dict(note), reason=step["reason"]))
    return changes
