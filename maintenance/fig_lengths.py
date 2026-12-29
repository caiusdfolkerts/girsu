"""Preserve the counted designation and native length without forcing timber."""
from .accounts import expression_components
from .author import RecordBuilder
from .registry import comparison_witnesses as _sources
from .storage import decisions_for, digest, encode, require
from .validator import _witness, extract_evidence, line_tokens, local_index, source_lines


def decisions():
    return decisions_for("fig_lengths", key="item")


def binding(record, index, step):
    doc = record["document"]
    q = index[step["claim"]]
    return digest(encode([doc["source_id"], doc["source_version"], q, index[q["reasoning_ref"]],
                          [index[k] for k in (step["item"], step["count"], step["length"])],
                          [index[k] for k in step["context"]], [index[k] for k in step["notes"]],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    index = local_index(record)
    require(len(plan) == 1, "expected one reviewed fig designation")
    step = plan[0]
    key = step["item"]
    item, count, size = (index[step[k]] for k in ("item", "count", "length"))
    q = index[step["claim"]]
    note = index[q["reasoning_ref"]]
    target = dict(record_id=key, field="/type_id")
    require(step["pin"] == binding(record, index, step) and q["support"] == "well_supported"
            and target in q["targets"] and not {"alternatives", "null_reason"} & q.keys()
            and all(target not in z["targets"] for z in record["qualifications"] if z != q)
            and all(not index[k]["premise_refs"] and not index[k].get("supporting_evidence_refs")
                    and sum(z["reasoning_ref"] == k for z in record["qualifications"]) == 1
                    for k in [note["id"], *step["notes"]]),
            f"{key}: changed or competing material assessment")
    require(item["type_id"] == "wooden_object" and not item.get("attributes") and item["native_term_id"] == "atf:%7Bgesz%7Dpesz3"
            and len(item["designation"]) == 1 and literal[item["designation"][0]] == "{gesz}pesz3"
            and any(item in e.get("items", []) and count in e.get("measurements", [])
                    and size in e.get("measurements", []) for e in record["entries"]),
            f"{key}: expected one counted designation with a separate size")
    n = step["line"]
    words = line_tokens(lines[n - 1])
    require(n >= 1 and words == step["words"] and words[-3:-1] in
            (["{gesz}pesz3", "6(disz)"], ["{gesz}pesz3", "3(disz)"])
            and words[-1] == "kusz3" and any(literal[k] == " ".join(words)
            for k in note["evidence_refs"]) and step["context"]
            and set(note["evidence_refs"]) <= set(step["context"]),
            f"{key}: changed count or cubit expression")
    require(size.get("geometric_axis") == "length" and size["adopted"]
            and size["expression"]["rule"] == "native_vector"
            and count["expression"]["rule"] == "entity_count"
            and all(len(m["expression"]["terms"]) == 1
                    and [literal[k] for k in m["expression"]["terms"][0]["evidence"]] == [sign]
                    for m, sign in ((count, " ".join(words[:-3])), (size, words[-2])))
            and size["adopted"]["components"] == {"atf:kusz3": words[-2][0]}
            and count["adopted"] and set(count["adopted"]["components"]) == {"count"}
            and all(m["subject_ref"] == key and m["function"] == "amount" and "derivation" not in m
                    and m["adopted"]["dimension"] == axis
                    and expression_components(m["expression"]) == m["adopted"]["components"]
                    for m, axis in ((count, "count"), (size, "length"))),
            f"{key}: the independent native values must survive")
    sid, version, spans, comparison = step["parallel"]
    raw = _sources()[sid, version["sha256"]]
    require(sid != record["document"]["source_id"] and not record.get("supporting_sources")
            and digest(raw) == version["sha256"] and len(raw) == version["bytes"]
            and version["encoding"] == "utf-8"
            and extract_evidence(dict(spans=spans), source_lines(raw)) == comparison
            and " ".join(words[-3:]) in comparison and "gesztin had2" in comparison,
            f"{key}: missing comparison in the dried-fruit panel")
    remaining = [t for t in q["targets"] if t != target]
    require(all(t["record_id"] in {size["id"], count["id"]} and t["field"] == "/adopted"
                for t in remaining) and step["quantity"].strip() and step["material"].strip()
            and all(k != note["id"] and text.strip() for k, text in step["notes"].items()),
            f"{key}: unrelated claim")
    editor = RecordBuilder._for_edit(record, original, namespace="fig")
    anchor = editor.supporting_anchor(sid, version, spans, original=raw)
    options = [dict(id=editor.new_id("choice_fig_" + kind),
                    assignments=[dict(target=dict(target), value=kind)])
               for kind in ("unclassified", "wooden_object")]
    alternative = dict(exhaustive=False, options=options)
    impact = ["meaning", "permitted_use"]
    item["type_id"] = None
    if remaining:
        q["targets"] = remaining
        note["text"] = step["quantity"]
        held = editor.qualify([target], "ambiguous", impact, step["material"], step["context"],
                              null_reason="unresolved", supporting_evidence_refs=[anchor],
                              alternatives=alternative)
        quantitative = q["id"]
    else:
        quantitative = editor.qualify([dict(record_id=size["id"], field="/adopted")],
                                      "well_supported", impact, step["quantity"], note["evidence_refs"])
        held = q["id"]
        q.update(support="ambiguous", null_reason="unresolved", alternatives=alternative)
        note.update(text=step["material"], evidence_refs=step["context"],
                    supporting_evidence_refs=[anchor])
    for k, text in step["notes"].items():
        index[k]["text"] = text
    return [dict(item=key, previous="wooden_object", hold=held, quantity=quantitative,
                 comparison=anchor, notes=list(step["notes"]))]
