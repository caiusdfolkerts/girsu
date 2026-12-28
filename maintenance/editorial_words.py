"""Preserve original editorial evidence without treating whole notices as item names."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("editorial_words", key="item")


def binding(record, index, step):
    doc = record["document"]
    entry = index[step["entry"]]
    keys = {step["item"], *(m["id"] for m in entry.get("measurements") or [])}
    claims = [q for q in record["qualifications"] if any(t["record_id"] in keys for t in q["targets"])]
    return digest(encode([doc["source_id"], doc["source_version"], entry,
                          [index[k] for k in step["evidence"]], claims,
                          [index[q["reasoning_ref"]] for q in claims],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _duration(item, measures, claims, step, literal):
    key, refs = item["id"], item["designation"]
    require(item["type_id"] == "service" and step["reason"].strip() and not claims
            and all(literal[k].startswith("# calculation: ") for k in refs)
            and measures and {k for m in measures for k in m["evidence"]} == set(refs),
            f"{key}: changed editorial duration context")
    hold = step["hold"]
    for m in measures:
        term, = m["expression"]["terms"]
        require(m["function"] == "duration" and m["adopted"] is None
                and term["unit"] == "month" and term["number"] is None
                and term["evidence"] == m["evidence"]
                and hold["support"] == "ambiguous" and hold["null_reason"] == "not_written"
                and hold["alternatives"]["options"]
                and dict(record_id=m["id"], field="/adopted") in hold["targets"]
                and dict(record_id=term["id"], field="/number") in hold["targets"],
                f"{key}: missing candidate duration")
    evidence = [literal[k] for k in step["evidence"]]
    if step["result"] == "service":
        require(len(measures) == 3 and "a2 hun-ga2" in evidence and evidence.count("erin2-me") == 2,
                f"{key}: missing hire and workforce captions")
    else:
        require(step["result"] == "unclassified" and len(measures) == 1
                and "usz2" in evidence[0] and evidence[1].startswith("iti ")
                and "sze-bi" in evidence[2], f"{key}: changed allowance context")


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    pending = []
    require(plan and len({step["item"] for step in plan}) == len(plan), "missing or repeated designation")
    for step in plan:
        key, entry = step["item"], ix[step["entry"]]
        item = ix[key]
        refs = item["designation"]
        require(binding(record, ix, step) == step["pin"] and entry in record["entries"]
                and item in entry["items"] and not item.get("attributes") and refs
                and item["native_term_id"] == native_term_id(refs, literal)
                and refs == step["anchors"] and set(refs) <= set(step["evidence"]),
                f"{key}: changed editorial selection")
        measures = [m for e in record["entries"] for m in e.get("measurements") or []
                    if m["subject_ref"] == key]
        claims = [q for q in record["qualifications"] if any(t["record_id"] == key for t in q["targets"])]
        require(all(m in entry.get("measurements", []) for m in measures), f"{key}: shared subject")
        span = None
        if "claim" in step:
            _duration(item, measures, claims, dict(step, hold=ix[step["claim"]]), literal)
        elif item["type_id"] == "oil":
            ref, = refs
            position, = ix[ref]["spans"]
            n = position["line"]
            m, = measures
            require(step["result"] == "oil" and literal[ref] == "i3)" and m["adopted"] is None
                    and line_tokens(lines[n - 1]) == ["$", "(Bor.", "1(disz)", "sila3", "i3)"]
                    and position == dict(line=n, token_start=4, token_end=5),
                    f"{key}: changed parenthetical reading")
            span = (n, 4, 5, 0, 2)
        else:
            ref, = refs
            claim, = claims
            notice = literal[ref]
            broken = {"$ rest broken", "$ beginning broken", "$ (legend broken)", "$ illegible"}
            require(not measures and item["type_id"] == step["result"]
                    and claim["targets"] == [dict(record_id=key, field="/type_id")]
                    and ref in ix[claim["reasoning_ref"]]["evidence_refs"]
                    and ((notice in broken and item["type_id"] is None and claim["support"] == "unresolved")
                         or (notice == "$ (barley, mostly illegible)" and item["type_id"] == "barley"
                             and claim["support"] == "well_supported")),
                    f"{key}: changed condition notice")
        pending.append((item, step, span))

    editor = RecordBuilder._for_edit(record, original, namespace="editorial")
    changes = []
    for item, step, span in pending:
        selected, native, claim = None, None, None
        if span:
            ref = editor.anchor(*span)
            selected, native = [ref], native_term_id([ref], {ref: "i3"})
        if "claim" in step:
            claim = editor.qualify([dict(record_id=item["id"], field="/type_id")],
                                   "well_supported", ["meaning", "evidence_dependence"],
                                   step["reason"], step["evidence"])
        changes.append(dict(id=item["id"], prior=item["designation"], result=selected,
                            prior_type=item["type_id"], result_type=step["result"], assessment=claim))
        item.update(designation=selected, native_term_id=native, type_id=step["result"])
    return changes
