"""Bind queried lexical signs to the adopted search spelling of the right occurrence."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, line_tokens, local_index


def decisions():
    return decisions_for("queried_names", key="mention")


def _pin(record, ix, step):
    keys = {step["mention"], *step.get("move", [])}
    objects = [ix[k] for k in sorted(keys)]
    claims = [q for q in record["qualifications"] if any(t["record_id"] in keys for t in q["targets"])]
    notes = [ix[q["reasoning_ref"]] for q in claims]
    refs = [ix[k] for o in objects + notes for k in o.get("evidence", o.get("evidence_refs", []))]
    return digest(encode([record["document"]["source_version"], objects, claims, notes, refs,
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, ix, text, lines, step):
    key, n = step["mention"], step["line"]
    m = ix[key]
    ref, = m["evidence"]
    span, = ix[ref]["spans"]
    target = dict(record_id=key, field="/search_form")
    require(step["pin"] == _pin(record, ix, step) and m in record["mentions"]
            and m["kind"] in {"person", "place"} and span["line"] == n
            and text[ref] == m["literal"] == step["literal"] and "?" in text[ref]
            and m["search_form"] == conservative_search_form(text[ref]) == step["spelling"]
            and n in step["lines"] and step["text"].strip()
            and all(line_tokens(lines[j - 1]) for j in step["lines"])
            and all(target not in q["targets"] for q in record["qualifications"]),
            "changed or assessed lexical reading")
    if "move" in step:
        child, relation, claim = step["move"]
        rel, q = ix[relation], ix[claim]
        note = ix[q["reasoning_ref"]]
        require(rel in record["relations"] and rel["type"] == "child_of"
                and rel["subject_id"] == child and rel["object_id"] == key
                and line_tokens(lines[n - 1]) == ["ki", ix[child]["literal"], "dumu", text[ref]]
                and span["token_start"] == 3 and q in record["qualifications"]
                and q["targets"] == [dict(record_id=child, field="/search_form")]
                and q["support"] == "well_supported" and "reading_marks" not in q
                and not ({"alternatives", "null_reason"} & q.keys())
                and not note["premise_refs"] and not note.get("supporting_evidence_refs")
                and sum(z["reasoning_ref"] == note["id"] for z in record["qualifications"]) == 1
                and not any(claim in y["premise_refs"] for y in record["reasoning"]),
                "changed parent assessment")
    return target, ref, span


def repair(record, plan, original):
    text, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len(plan) == len({s["mention"] for s in plan}), "missing or repeated occurrence")
    ready = [_check(record, ix, text, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="queried_name")
    edits = []
    for step, (target, ref, span) in zip(plan, ready, strict=True):
        refs = [ref] + [editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in step["lines"]]
        marks = []
        for offset, word in enumerate(text[ref].split()):
            for symbol, condition in (("#", "damaged"), ("?", "queried")):
                if symbol in word:
                    start = span["token_start"] + offset
                    token = ref if span["token_end"] == span["token_start"] + 1 else editor.anchor(
                        span["line"], start, start + 1)
                    marks.append(dict(condition=condition, evidence_ref=token))
                    refs.append(token)
        if "move" in step:
            qid = step["move"][2]
            q = ix[qid]
            note = ix[q["reasoning_ref"]]
            q.update(targets=[target], reading_marks=marks)
            note.update(text=step["text"], evidence_refs=list(dict.fromkeys(note["evidence_refs"] + refs)))
        else:
            qid = editor.qualify([target], "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                                 step["text"], list(dict.fromkeys(refs)), reading_marks=marks)
        edits.append(dict(mention=step["mention"], assessment=qid))
    return edits
