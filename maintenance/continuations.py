"""Restore written commodity words in a posting or its next numbered line."""
import re
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("continuations", key="item")


def _number(line):
    m = re.match(r"^\s*(\d+)(['′]*)\.", line)
    return (int(m[1]), m[2]) if m else None


def _positions(index, refs):
    return {(sp["line"], pos) for ref in refs or () for sp in index[ref]["spans"]
            for pos in range(sp["token_start"], sp["token_end"])}


def _context(record, ix, owner, item, line):
    """A local caption, relation or explanation must already bear on this amount."""
    point = (line, 0)
    context = []
    if point in _positions(ix, owner["evidence"]):
        context.append(owner["id"])
    for rel in record["relations"]:
        if not (rel.get("subject_id") == owner["id"] or rel.get("object_id") == item["id"]
                or rel.get("scope_refs") == [owner["id"]]):
            continue
        if any(n == line for n, pos in _positions(ix, rel["evidence"])):
            context.append(rel["id"])
    for q in record["qualifications"]:
        if not any(t["record_id"] == item["id"] for t in q["targets"]):
            continue
        note = ix[q["reasoning_ref"]]
        if point in _positions(ix, note["evidence_refs"]):
            context.append(note["id"])
    return context


def _local(index, entry, measure, step, tokens, coords):
    """Distinguish a directly written noun from a standard, rate or subunit."""
    n, pos, word = step["line"], step["pos"], step["word"]
    require((n, pos) in _positions(index, entry["evidence"])
            and tokens[pos] == word, "missing local noun")
    end = max(j for _, j in coords)
    if word == "ku3-babbar":
        require(pos == len(tokens) - 1 and tokens.count(word) == 1
                and tokens[end + 1:pos] in ([], ["ma-na"], ["gin2"], ["sze"])
                and measure["adopted"]["dimension"] == "mass", "different silver expression")
    if word == "sze":
        require(measure["adopted"]["dimension"] == "capacity"
                and (tokens[end + 1:pos] == ["gur"]
                     or (pos == end + 1 and tokens[pos + 1:pos + 2] == ["gur"]))
                and tokens.index("sze") == pos, "different grain expression")
    if word == "ninda-bi":
        require(tokens.count(word) == 1 and (n, pos + 1) in coords
                and pos < min(j for _, j in coords)
                and measure["adopted"]["dimension"] == "capacity", "different bread expression")
    return [entry["id"]]


def repair(record, plan, original):
    doc = record["document"]
    ix = local_index(record)
    words, lines = _witness(doc, original)
    selected, notes = [], {}
    occupied = set()
    for entry in record["entries"]:
        for item in entry.get("items") or ():
            occupied.update(_positions(ix, item["designation"]))
        for measure in entry.get("measurements") or ():
            for term in (measure.get("expression") or {}).get("terms", ()):
                occupied.update(_positions(ix, term["evidence"]))
    require(plan and len(plan) == len({x["item"] for x in plan}), "missing or repeated continuation")
    for step in plan:
        key, mid, eid = step["item"], step["measure"], step["entry"]
        item, measure, entry = ix[key], ix[mid], ix[eid]
        n, clause, caption = step["line"], step["clause"], step["caption"]
        require(0 < n <= len(lines) and lines[n - 1] == clause and _number(clause),
                f"{key}: changed numbered line")
        word, pos = step["word"], step["pos"]
        kind = {"sze": "barley", "ku3-babbar": "silver", "ninda-bi": "bread"}[word]
        line = n
        if caption:
            require(n < len(lines) and lines[n] == caption, f"{key}: changed caption")
            left, right = _number(clause), _number(caption)
            tokens = line_tokens(caption)
            require(right == (left[0] + 1, left[1]) and word == "sze" and pos == 0
                    and tokens[0] == "sze" and tokens.count("sze") == 1
                    and "sze" not in line_tokens(clause), f"{key}: different grain caption")
            line += 1
        require((line, pos) not in occupied, f"{key}: occupied noun")
        subjects = [m for e in record["entries"] for m in e.get("measurements") or ()
                    if m["subject_ref"] == key]
        require(entry in record["entries"] and item in entry["items"]
                and item["type_id"] == kind and item["designation"] is item["native_term_id"] is None
                and digest(encode(item)) == step["item_binding"]
                and not any((line, pos) in _positions(ix, a["evidence"])
                            for a in item.get("attributes", {}).values())
                and measure in entry["measurements"] and measure["subject_ref"] == key
                and measure["function"] == "amount"
                and digest(encode(subjects)) == step["subjects"]
                and (subjects == [measure] or (word == "ninda-bi" and len(subjects) == 5
                     and all(m == measure or m["function"] == "rate" or m.get("derivation")
                             for m in subjects))), f"{key}: changed amount or subject")
        expression = measure["expression"]
        coords = set().union(*(_positions(ix, t["evidence"]) for t in expression["terms"]))
        require({line for line, pos in coords} == {n}
                and digest(encode([entry["kind"], entry["part_id"], measure])) == step["binding"],
                f"{key}: changed numerical posting")
        focus = {eid, key, mid, expression["id"]} | {t["id"] for t in expression["terms"]}
        require(not any(focus.intersection(rel.get("members") or ())
                        for rel in record["relations"] if rel["type"] == "repeated_representation"),
                f"{key}: repeated representation")
        context = (_context(record, ix, entry, item, line) if caption else
                   _local(ix, entry, measure, step, line_tokens(clause), coords))
        require(context and context == step["context"] and step["reason"].strip(),
                f"{key}: changed local context")
        assessments = []
        for q in record["qualifications"]:
            targets = [t for t in q["targets"] if t["record_id"] in focus]
            if not targets:
                continue
            if q["support"] != "well_supported" or "alternatives" in q:
                require(all(t == dict(record_id=mid, field="/adopted/dimension") for t in targets)
                        and q["support"] == "unresolved" and "alternatives" not in q,
                        f"{key}: held posting")
            if dict(record_id=key, field="/type_id") in targets:
                note = ix[q["reasoning_ref"]]
                assessments.append(q["id"])
                require(step["notes"][note["id"]] == digest(encode([q, note])),
                        f"{key}: changed classification")
                notes.setdefault(note["id"], []).append(step)
        require(assessments and len(assessments) == len(step["notes"]),
                f"{key}: missing item assessment")
        for q in record["qualifications"]:
            require(not any(a["target"]["record_id"] in focus
                            for opt in (q.get("alternatives") or {}).get("options", ())
                            for a in opt.get("assignments") or ()), f"{key}: disputed passage")
        span = [dict(line=line, token_start=pos, token_end=pos + 1)]
        existing = [ev["id"] for ev in doc["evidence"] if ev["spans"] == span]
        require(existing == step["existing"] and len(existing) <= 1
                and "word_" + key not in ix, f"{key}: unexpected anchor")
        occupied.add((line, pos))
        selected.append((item, step, span))

    changes = []
    for item, step, span in selected:
        key = item["id"]
        ref = step["existing"][0] if step["existing"] else "word_" + key
        if not step["existing"]:
            doc["evidence"].append(dict(id=ref, spans=span))
            words[ref] = step["word"]
        item.update(designation=[ref], native_term_id=native_term_id([ref], words))
        changes.append(dict(id=key, prior=None, result=[ref], reason=step["reason"], added=not step["existing"]))
    for rid, steps in notes.items():
        note = ix[rid]
        prior = dict(note)
        note["evidence_refs"] = list(dict.fromkeys(note["evidence_refs"] +
                                                  [ix[step["item"]]["designation"][0] for step in steps]))
        if steps[0]["word"] == "ninda-bi":
            require(len(steps) == 1, f"{rid}: shared bread note")
            note["text"] = steps[0]["reason"]
        else:
            note["text"] += " " + " ".join(
                (f"At physical lines {step['line']}–{step['line'] + 1}, "
                 f"the next numbered line writes sze for this posting. " if step["caption"] else
                 f"Physical line {step['line']} writes {step['word']} for this posting. ")
                + step["reason"] for step in steps)
        changes.append(dict(id=rid, prior=prior, result=dict(note), reason="Cite the local grain noun."))
    return changes
